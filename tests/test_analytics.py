from datetime import datetime, timezone
import json
import re

import pytest

from analytics.insights import findings, roadmap
from analytics.metrics import breakdown, compare_sessions, dimension_breakdown, performance, readiness
from config.rubrics import RUBRICS
from models.analytics import AnalyticsQuestion, AnalyticsSession
from models.assessment import Assessment
from models.intelligence import CandidateContext, JobContext
from models.practice import PracticeConfig, PracticeEvaluation, PracticeQuestion
from services.analytics_history import archive_session
from services.report_generator import analytics_export, performance_pdf
from test_intelligence_analysis import claim, job_payload
from test_practice_session import draft, feedback


def row(number, score=None, *, topic="Interfaces", category="Technical",
        difficulty="Beginner", status="Unanswered", legacy=False, answer=None, **changes):
    question = PracticeQuestion(id=f"q{number}", **(draft(f"Question {number}", category, difficulty) | {"topic": topic}))
    evaluation = None
    if score is not None:
        assessment = None if legacy else Assessment(
            evaluation_id=f"evaluation-{number}", question_id=question.id,
            category=category, difficulty=difficulty, topic=topic, weights=RUBRICS[category],
            dimensions={name: {"score": score, "explanation": "Synthetic evidence."}
                        for name in RUBRICS[category]},
        )
        evaluation = PracticeEvaluation.model_validate(feedback(score=score, **changes) | {"assessment": assessment})
        status = "Evaluated"
    return AnalyticsQuestion(number=number, question=question, status=status, evaluation=evaluation, answer=answer)


def session(rows=(), *, identifier="one", recorded_at=None):
    return AnalyticsSession(
        id=identifier, session_type="Practice Studio", role="Engineer", category="Mixed",
        configuration=PracticeConfig(target_role="Engineer", experience_level="Junior"),
        recorded_at=recorded_at or datetime(2026, 12, 1, tzinfo=timezone.utc),
        completion_reason="Finalized test session", completion_status="Finalized", configured_questions=5,
        questions=list(rows),
    )


def test_empty_and_single_metrics_and_missing_are_not_zero():
    assert performance(session())["overall_score"] is None
    assert performance(session())["assessment_coverage"] is None
    single = performance(session([row(1, 8)]))
    assert single["overall_score"] == 8 and single["variability"] == 0
    partial = performance(session([row(1, 8), row(2, status="Skipped"), row(3, status="Failed", answer="Draft")]))
    assert partial["overall_score"] == 8 and partial["evaluations"] == 1
    assert partial["assessment_coverage"] == pytest.approx(100 / 3)
    assert partial["completion_rate"] == pytest.approx(200 / 3)
    two_scores = performance(session([row(1, 6.5), row(2, 8)]))
    assert two_scores["overall_score"] == 7.25 and two_scores["variability"] == 0.75


def test_grouping_aliases_and_rubric_dimensions_without_fabricating_legacy():
    rows = [row(1, 7, topic="JS"), row(2, 9, topic="JavaScript", legacy=True),
            row(3, 6, category="Behavioral", difficulty="Advanced")]
    assert len(breakdown(rows, "topic")) == 3
    skills = breakdown(rows, "skill")
    assert skills[0]["mean"] == 8 and skills[0]["evaluations"] == 2
    assert sum(group["evaluations"] for group in skills) == 3
    assert len(breakdown(rows, "category")) == len(breakdown(rows, "difficulty")) == 2
    dimensions = dimension_breakdown(rows)
    assert len(dimensions) == 10 and all(item["evaluations"] == 1 for item in dimensions)


@pytest.mark.parametrize(("score", "band"), [(3.99, "Foundational"), (4, "Developing"),
                                            (6, "Progressing"), (8, "Strong")])
def test_readiness_scores_and_eligibility(score, band):
    assert band in readiness({"overall_score": score, "evaluations": 5, "assessment_coverage": 60})
    assert "Preliminary" in readiness({"overall_score": score, "evaluations": 4, "assessment_coverage": 100})
    assert "Preliminary" in readiness({"overall_score": score, "evaluations": 5, "assessment_coverage": 59})


def test_comparison_requires_matched_rubrics_and_difficulty():
    one = session([row(i, 6) for i in range(1, 6)])
    two = session([row(i, 7) for i in range(1, 6)], identifier="two")
    result = compare_sessions(one, two)
    assert result["difference"] == 1
    assert result["topics"][0]["earlier_n"] == 5
    incompatible = session([row(i, 7, difficulty="Advanced") for i in range(1, 6)], identifier="three")
    assert compare_sessions(one, incompatible)["difference"] is None
    legacy = session([row(i, 7, legacy=True) for i in range(1, 6)], identifier="four")
    assert compare_sessions(one, legacy)["difference"] is None


def test_repeated_findings_roadmap_and_preliminary_are_separate():
    item = session([row(1, 4, topic="SQL", missing_concepts=["Indexes"]),
                    row(2, 5, topic="SQL", missing_concepts=["Indexes"]),
                    row(3, 9, topic="Python", demonstrated_concepts=["Clear example"])])
    profile = CandidateContext.model_validate({
        "target_role": "Engineer", "experience_level": "Junior",
        "technical_skills": [{"label": "Git"}], "skills_not_held": ["Redis"],
    })
    job = JobContext.model_validate(job_payload(required_skills=[claim("Redis", kind="technical")]))
    results = findings(item, profile, job)
    repeated = next(x for x in results if x["observation"] == "Indexes")
    assert repeated["evaluations"] == 2 and not repeated["preliminary"]
    assert any(x["topic"] == "Python" and x["preliminary"] for x in results)
    assert any(x["topic"] == "Git" and x["kind"] == "Unassessed" for x in results)
    assert any(x["topic"] == "Redis" and x["kind"] == "Confirmed gap" and x["job_required"] for x in results)
    plan = roadmap(item, results)
    assert {"SQL", "Redis"} <= {x["topic"] for x in plan if x["priority"] == "High"}
    assert all(x["objective"] and x["activity"] and x["criterion"] for x in plan)
    assert "Indexes" in next(x for x in plan if x["topic"] == "SQL")["objective"]


def test_archive_deduplicates_even_after_clearing_and_copies_data():
    original = session([row(1, 8)])
    history, seen = {}, set()
    assert archive_session(history, seen, original)
    original.questions.clear()
    assert len(history["one"].questions) == 1
    assert not archive_session(history, seen, original)
    history.clear()
    assert not archive_session(history, seen, original)


def test_report_exports_privacy_serialization_and_long_appendix():
    raw = "PRIVATE ANSWER <b>literal markup</b> " + "LongToken" * 800
    sample = session([row(1, 8, answer=raw), row(2, status="Skipped")])
    summary = analytics_export(sample)
    assert "PRIVATE ANSWER" not in json.dumps(summary, allow_nan=False)
    assert "answer" not in summary["questions"][0]
    assert summary["questions"][1]["score"] is None
    full = analytics_export(sample, include_answers=True)
    assert full["questions"][0]["answer"] == raw
    assert "evaluation_id" not in json.dumps(full)
    plain_pdf, detailed_pdf = performance_pdf(summary), performance_pdf(full)
    assert plain_pdf.startswith(b"%PDF") and detailed_pdf.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page\b", detailed_pdf)) > len(re.findall(rb"/Type\s*/Page\b", plain_pdf))
