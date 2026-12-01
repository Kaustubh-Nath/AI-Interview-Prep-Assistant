"""Deterministic aggregation and comparability checks."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import mean, median

import numpy as np

from models.analytics import AnalyticsSession
from services.skill_normalizer import label_key, skill_key

METRIC_DEFINITIONS = {
    "overall_score": "Arithmetic mean of valid question scores; new question scores use rubric weights.",
    "assessment_coverage": "Evaluated questions divided by questions presented, multiplied by 100.",
    "completion_rate": "Evaluated plus skipped questions divided by questions presented, multiplied by 100.",
    "variability": "Population standard deviation of valid question scores, on the 0–10 scale.",
    "skill": "Each question contributes to its one associated topic/skill. A score is not comprehensive mastery.",
    "progression": "Question presentation order within the session. Missing scores remain gaps.",
}
LIMITATIONS = [
    "Practice assessments are not hiring predictions or calibrated measures of ability.",
    "Small samples and differences in question selection can change results.",
    "Legacy overall scores have no inferred dimension scores.",
]


@dataclass(frozen=True)
class ReadinessPolicy:
    minimum_evaluations: int = 5
    minimum_coverage: float = 60
    bands: tuple[float, float, float] = (40, 60, 80)


def statistics(scores: list[float]) -> dict:
    return {
        "evaluations": len(scores), "mean": mean(scores) if scores else None,
        "median": median(scores) if scores else None,
        "minimum": min(scores) if scores else None, "maximum": max(scores) if scores else None,
        "variability": float(np.std(scores)) if scores else None,
    }


def breakdown(rows, field: str) -> list[dict]:
    labels = {}
    groups = defaultdict(list)
    for row in rows:
        label = row.question.topic if field in {"skill", "topic"} else getattr(row.question, field)
        key = skill_key(label) if field == "skill" else label_key(label)
        labels.setdefault(key, label)
        groups.setdefault(key, [])
        if row.evaluation is not None:
            groups[key].append(row.evaluation.score)
    return [{"label": labels[key], **statistics(scores)} for key, scores in groups.items()]


def dimension_breakdown(rows) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        assessment = row.evaluation.assessment if row.evaluation else None
        if assessment:
            for name, dimension in assessment.dimensions.items():
                groups[assessment.category, assessment.rubric_version, name].append(dimension.score)
    return [
        {"category": category, "rubric_version": version, "dimension": name, **statistics(scores)}
        for (category, version, name), scores in groups.items()
    ]


def performance(session: AnalyticsSession) -> dict:
    rows = session.questions
    scores = [row.evaluation.score for row in rows if row.evaluation is not None]
    skipped = sum(row.status == "Skipped" for row in rows)
    return {
        **statistics(scores),
        "overall_score": mean(scores) if scores else None,
        "questions_presented": len(rows), "questions_skipped": skipped,
        "assessment_coverage": 100 * len(scores) / len(rows) if rows else None,
        "completion_rate": 100 * (len(scores) + skipped) / len(rows) if rows else None,
        "active_seconds": session.active_seconds,
    }


def readiness(metrics: dict, policy: ReadinessPolicy = ReadinessPolicy()) -> str:
    if (metrics["overall_score"] is None or metrics["evaluations"] < policy.minimum_evaluations
            or (metrics["assessment_coverage"] or 0) < policy.minimum_coverage):
        return "Preliminary · insufficient assessment evidence"
    percent = metrics["overall_score"] * 10
    labels = ("Foundational preparation needed", "Developing", "Progressing", "Strong performance in assessed topics")
    return labels[sum(percent >= start for start in policy.bands)]


def _mix(session: AnalyticsSession) -> dict | None:
    records = [row for row in session.questions if row.evaluation is not None]
    if not records or any(row.evaluation.assessment is None for row in records):
        return None
    counts = Counter(
        (row.question.category, row.question.difficulty, row.evaluation.assessment.rubric_version)
        for row in records
    )
    return {key: value / len(records) for key, value in counts.items()}


def compare_sessions(first: AnalyticsSession, second: AnalyticsSession) -> dict:
    one, two = performance(first), performance(second)
    comparable = (
        first.id != second.id and first.session_type == second.session_type
        and label_key(first.role) == label_key(second.role) and first.category == second.category
        and first.configuration.difficulty == second.configuration.difficulty
        and getattr(first.configuration, "mode", None) == getattr(second.configuration, "mode", None)
        and _mix(first) is not None and _mix(first) == _mix(second)
        and all(item["evaluations"] >= 5 and item["assessment_coverage"] >= 60 for item in (one, two))
    )
    if not comparable:
        return {"difference": None, "topics": [],
                "warning": "Comparison requires matching role, mode, category, difficulty and rubric mix, plus five evaluations and 60% coverage per session."}
    def eligible_topics(session):
        return {skill_key(item["label"]): item for item in breakdown(session.questions, "topic")
                if item["evaluations"] >= 2}
    before, after = eligible_topics(first), eligible_topics(second)
    topics = []
    for key in before.keys() & after.keys():
        rows_one = [row for row in first.questions if skill_key(row.question.topic) == key]
        rows_two = [row for row in second.questions if skill_key(row.question.topic) == key]
        if _mix(first.model_copy(update={"questions": rows_one})) == _mix(second.model_copy(update={"questions": rows_two})):
            topics.append({"topic": before[key]["label"], "earlier": before[key]["mean"], "later": after[key]["mean"],
                           "earlier_n": before[key]["evaluations"], "later_n": after[key]["evaluations"]})
    return {"difference": two["overall_score"] - one["overall_score"],
            "topics": sorted(topics, key=lambda item: item["topic"]),
            "warning": "Descriptive differences only; question content and other conditions may vary."}
