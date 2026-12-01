import json
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from core.exceptions import InputError, ProviderError, ResponseError
from models.intelligence import CandidateContext, JobContext
from models.practice import PracticeConfig, PracticeEvaluation, PracticeQuestion
from services.answer_evaluator import evaluate_practice_answer
from services.practice_session import PracticeSession, practice_context
from services.question_generator import generate_practice_questions, question_key
from test_intelligence_analysis import claim, job_payload


def config(**changes):
    return PracticeConfig.model_validate({"target_role": "Engineer", "experience_level": "Junior"} | changes)


def draft(text, category="Technical", difficulty="Beginner"):
    return {
        "question": text, "category": category, "topic": "Interfaces", "difficulty": difficulty,
        "expected_concepts": ["Constraints"], "reference_answer": f"Reference for {text}",
        "evaluation_criteria": ["Explain alternatives"], "relevance": "Practices role skills.",
    }


def feedback(**changes):
    return {
        "score": 8, "strengths": ["Good example."], "weaknesses": ["Explain the tradeoff."],
        "missing_concepts": [], "factual_corrections": [], "clarity_and_relevance": "Clear.",
        "recommendations": ["Name a constraint."], "improved_answer": "A hypothetical example.",
    } | changes


def dimension_feedback(score=8, category="Technical", **changes):
    from config.rubrics import RUBRICS

    complete = feedback(demonstrated_concepts=[])
    complete.pop("score")
    return complete | {"dimensions": {
        key: {"score": score, "explanation": "Synthetic assessment."} for key in RUBRICS[category]
    }} | changes


@pytest.mark.parametrize("invalid", [
    {"target_role": "   "}, {"experience_level": "Expert"}, {"question_count": 0},
    {"question_count": 9}, {"question_count": "5"}, {"difficulty": "Hard"}, {"category": "Unknown"},
])
def test_configuration_rejects_invalid_values(invalid):
    with pytest.raises(ValidationError):
        config(**invalid)


@pytest.mark.parametrize("category", ["Technical", "Behavioral"])
def test_generation_without_optional_context_and_stable_unique_ids(category):
    client = Mock()
    payload = [draft(f"Explain decision {i}?", category=category) for i in range(5)]
    client.complete.return_value = json.dumps({"questions": payload})
    cfg = config(category=category)
    result = generate_practice_questions(client, cfg, practice_context(cfg, None, None))
    assert len(result) == 5
    assert len({question.id for question in result}) == 5
    assert [question.category for question in result] == [category] * 5
    prompt = json.loads(client.complete.call_args.args[0].split("Input data JSON:\n")[1])
    assert prompt["confirmed_context"] == {}
    assert prompt["question_count"] == 5


def test_personalization_is_opt_in_and_uses_only_safe_confirmed_context():
    profile = CandidateContext.model_validate({
        "target_role": "Engineer", "experience_level": "Junior",
        "technical_skills": [{"label": "Python"}], "interpersonal_skills": [{"label": "Communication"}],
        "skills_not_held": ["SQL"], "preferred_interview_topics": ["Caching"],
        "employment": [{"label": "Engineer", "organization": "PRIVATE_EMPLOYER"}],
        "projects": [{"label": "Portal private@example.test", "technologies": ["Postgres"]}],
        "target_company": "PRIVATE_UNUSED_COMPANY",
    })
    job = JobContext.model_validate(job_payload(
        required_skills=[claim("SQL", "SQL required in PRIVATE_JOB_QUOTE", kind="technical"),
                         claim("Git", kind="technical")],
        responsibilities=[claim("Maintain services")],
    ))
    assert practice_context(config(), profile, job) == {}
    job_only = practice_context(config(use_job=True), profile, job)
    assert "candidate" not in job_only and "confirmed_skill_gaps" not in job_only
    active = config(use_profile=True, use_job=True)
    context = practice_context(active, profile, job)
    client = Mock()
    client.complete.return_value = json.dumps({"questions": [draft("Explain Python?")]})
    generate_practice_questions(client, active, context, count=1)
    prompt = client.complete.call_args.args[0]
    for public in ("Python", "Communication", "Caching", "PostgreSQL", "Maintain services"):
        assert public in prompt
    for private in ("private@example.test", "PRIVATE_EMPLOYER", "PRIVATE_UNUSED_COMPANY", "PRIVATE_JOB_QUOTE"):
        assert private not in prompt
    assert context["confirmed_skill_gaps"] == ["SQL"]
    assert context["skills_to_check"] == ["Git"]


@pytest.mark.parametrize("invalid", [
    {"questions": []},
    {"questions": [draft("One?")]},
    {"questions": [draft("Q1?"), draft("Q2?", difficulty="Advanced")]},
    {"questions": [draft("Q1?"), draft("Q2?", category="HR")]},
    {"questions": [draft("Explain ＡＰＩ design?"), draft("explain API-design!")]},
    {"questions": [draft("Prior question!"), draft("Fresh question?")]},
    {"questions": [draft("One?"), draft("Two?") | {"expected_concepts": []}]},
])
def test_invalid_generation_is_retried_once(invalid):
    client = Mock()
    client.complete.side_effect = [
        json.dumps(invalid),
        json.dumps({"questions": [draft("Valid one?"), draft("Valid two?")]}),
    ]
    got = generate_practice_questions(
        client, config(category="Technical", question_count=2), {}, excluded=("Prior question?",),
    )
    assert [question.question for question in got] == ["Valid one?", "Valid two?"]
    assert client.complete.call_count == 2


def test_persistent_duplicates_stop_and_transport_failures_are_not_reissued():
    client = Mock()
    client.complete.return_value = json.dumps({"questions": [draft("Same?"), draft("same!")]})
    with pytest.raises(ResponseError, match="duplicate"):
        generate_practice_questions(client, config(question_count=2), {})
    assert client.complete.call_count == 2
    client.reset_mock()
    client.complete.side_effect = ProviderError("Offline")
    with pytest.raises(ProviderError, match="Offline"):
        generate_practice_questions(client, config(), {})
    client.complete.assert_called_once()
    assert question_key("How does C++ work?") != question_key("How does C# work?")


def test_evaluation_uses_rubric_and_accepts_alternatives_with_bounded_recovery(caplog):
    client = Mock()
    question = PracticeQuestion(id="one", **draft("What is your example?", category="Behavioral"))
    client.complete.side_effect = [json.dumps(dimension_feedback(score=99, category="Behavioral")),
                                  json.dumps(dimension_feedback(category="Behavioral"))]
    result = evaluate_practice_answer(client, question, "I chose a different approach. private@example.test")
    assert result.score == 8
    assert client.complete.call_count == 2
    prompt = client.complete.call_args.args[0]
    data = json.loads(prompt.split("Input data JSON:\n")[1])
    assert data["question"]["evaluation_criteria"] == ["Explain alternatives"]
    assert "valid alternative" in prompt and "Situation, Task, Action and Result" in prompt
    assert "private@example.test" not in prompt + caplog.text
    assert "I chose" not in caplog.text


def test_answer_failure_and_empty_input_are_controlled():
    client = Mock()
    question = PracticeQuestion(id="one", **draft("What?"))
    with pytest.raises(InputError, match="Enter an answer"):
        evaluate_practice_answer(client, question, " ")
    client.complete.assert_not_called()
    client.complete.return_value = "{}"
    with pytest.raises(ResponseError, match="answer is saved"):
        evaluate_practice_answer(client, question, "My answer.")
    assert client.complete.call_count == 2


def test_session_navigation_and_regeneration_keep_drafts_and_evaluations():
    rows = [PracticeQuestion(id=str(i), **draft(f"Question {i}?")) for i in range(3)]
    session = PracticeSession.start(config(question_count=3), {}, rows)
    session.move(-1)
    assert session.current == 0
    session.turns[0].answer = "A submitted answer"
    session.turns[0].evaluation = PracticeEvaluation.model_validate(feedback())
    session.move(1)
    session.turns[1].answer = "Keep this draft."
    session.skip()
    assert session.current == 2 and session.turns[1].skipped
    assert session.replaceable(single=False) == [2]
    replacement = PracticeQuestion(id="new", **draft("Replacement?"))
    with pytest.raises(ValueError):
        session.replace([0], [replacement])
    session.replace([2], [replacement])
    assert session.turns[0].evaluation.score == 8
    assert session.turns[1].answer == "Keep this draft."
    assert "Question 2?" in session.exclusion_questions()
