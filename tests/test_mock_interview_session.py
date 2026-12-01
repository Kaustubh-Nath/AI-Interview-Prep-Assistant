import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from core.exceptions import ProviderError
from models.intelligence import CandidateContext, JobContext
from models.mock_interview import InterviewTurn, MockConfig, MockEvaluation, Reason, Status
from models.practice import PracticeQuestion
from services.interview_policy import select_question
from services.mock_interview_session import (
    check_time, context_for, elapsed, end, generate_next, initialize, pause, recover_interruption,
    resume, retry, skip, submit, transcript, transition,
)
from test_intelligence_analysis import claim, job_payload
from test_practice_session import dimension_feedback, draft, feedback


def settings(**changes):
    return MockConfig.model_validate({"target_role": "Engineer", "experience_level": "Junior",
                                      "question_count": 3} | changes)


def question(text, category="Technical", difficulty="Beginner", topic="SQL"):
    return PracticeQuestion(id=text, **(draft(text, category, difficulty) | {"topic": topic}))


def outcome(score, missing=None):
    return MockEvaluation.model_validate(feedback(
        score=score, demonstrated_concepts=["Constraints"], missing_concepts=missing or [],
    ))


@pytest.mark.parametrize("changes", [
    {"question_count": 2}, {"question_count": 16}, {"duration_minutes": 12},
    {"mode": "Unknown"}, {"preferred_topics": ["x"] * 9}, {"target_role": "  "},
])
def test_configuration_validation(changes):
    with pytest.raises(ValidationError):
        settings(**changes)


@pytest.mark.parametrize(("score", "difficulty", "expected", "next_difficulty"), [
    (0, "Beginner", "foundational", "Beginner"),
    (3, "Intermediate", "reduce", "Beginner"),
    (4, "Intermediate", "follow_up", "Intermediate"),
    (6, "Intermediate", "follow_up", "Intermediate"),
    (7, "Intermediate", "maintain", "Intermediate"),
    (8, "Intermediate", "maintain", "Intermediate"),
    (9, "Intermediate", "increase", "Advanced"),
    (10, "Advanced", "maintain", "Advanced"),
])
def test_thresholds_and_difficulty_bounds(score, difficulty, expected, next_difficulty):
    state = initialize(settings(category="Technical", preferred_topics=["SQL"]), {}, 0)
    state.turns.append(InterviewTurn(
        question=question("Explain SQL", difficulty=difficulty),
        evaluation=outcome(score, ["Indexes"]),
    ))
    decision = select_question(state)
    assert (decision.action, decision.difficulty) == (expected, next_difficulty)


def test_mixed_coverage_follow_up_limit_and_skip():
    state = initialize(settings(preferred_topics=["SQL", "SAP FICO"]), {}, 0)
    state.turns.append(InterviewTurn(question=question("SQL?"), evaluation=outcome(6, ["Indexes"])))
    state.follow_up_count = 2
    decision = select_question(state)
    assert decision.action == "change_topic" and decision.category == "Behavioral"
    assert decision.topic == "SAP FICO"
    state.turns.append(InterviewTurn(question=question("SAP?", "Behavioral", topic="SAP FICO"), skipped=True))
    assert select_question(state).action == "change_topic"


def test_initialization_invalid_transition_pause_and_time():
    state = initialize(settings(duration_minutes=5), {}, 10)
    assert state.remaining == 3 and state.status == Status.INITIALIZING
    with pytest.raises(ValueError):
        transition(state, Status.EVALUATING)
    transition(state, Status.GENERATING)
    transition(state, Status.AWAITING)
    pause(state, 40)
    assert elapsed(state, 900) == 30
    resume(state, 900)
    assert not check_time(state, 1169)
    assert check_time(state, 1170)
    assert state.completion_reason == Reason.TIME


def test_coaching_budget_idempotence_and_export():
    state = initialize(settings(category="Technical", preferred_topics=["SQL"]), {}, 0)
    client = Mock()
    def respond(prompt):
        if "Evaluate this answer" in prompt:
            return json.dumps(dimension_feedback(score=8, demonstrated_concepts=["Transactions"]))
        return json.dumps({"questions": [draft(f"Distinct question {client.complete.call_count}?")]})
    client.complete.side_effect = respond
    factory = lambda: nullcontext(client)
    for i in range(3):
        generate_next(state, {}, factory, lambda: i)
        turn = state.current
        assert submit(state, turn.question.id, "Answer test@example.test", {}, factory, lambda: i)
        assert not submit(state, turn.question.id, "Again", {}, factory, lambda: i)
    assert state.completion_reason == Reason.QUESTIONS
    export = transcript(state)
    assert export["answers_evaluated"] == 3 and export["average_score"] == 8
    assert "context_fingerprint" not in export and "id" not in export["turns"][0]["question"]
    assert client.complete.call_count == 6
    assert all("test@example.test" not in call.args[0] for call in client.complete.call_args_list)


def test_recovery_retries_failed_evaluation_only_and_preserves_answer():
    state = initialize(settings(category="Technical"), {}, 0)
    client = Mock()
    client.complete.side_effect = [
        json.dumps({"questions": [draft("First?")]}), ProviderError("Unavailable"),
        json.dumps(dimension_feedback(demonstrated_concepts=["Constraints"])),
    ]
    factory = lambda: nullcontext(client)
    generate_next(state, {}, factory, lambda: 1)
    assert submit(state, state.current.question.id, "My answer", {}, factory, lambda: 2)
    assert state.status == Status.ERROR and state.pending == "evaluation"
    assert state.current.answer == "My answer"
    retry(state, {}, factory, lambda: 3)
    assert state.status == Status.SELECTING and state.current.evaluation.score == 8
    assert len(state.decisions) == 1


@pytest.mark.parametrize("during", ["generation", "evaluation"])
def test_expiry_during_provider_request(during):
    state = initialize(settings(category="Technical", duration_minutes=5), {}, 0)
    clock = SimpleNamespace(now=1)
    client = Mock()
    def answer(prompt):
        if during == "generation" or "Evaluate this answer" in prompt:
            clock.now = 301
        if "Evaluate this answer" in prompt:
            return json.dumps(dimension_feedback(demonstrated_concepts=["Constraints"]))
        return json.dumps({"questions": [draft("First?")]})
    client.complete.side_effect = answer
    factory = lambda: nullcontext(client)
    generate_next(state, {}, factory, lambda: clock.now)
    if during == "evaluation":
        submit(state, state.current.question.id, "Answer", {}, factory, lambda: clock.now)
        assert state.current.evaluation is not None
    else:
        assert not state.turns
    assert state.completion_reason == Reason.TIME


def test_duplicate_generation_recovery_and_interruption():
    state = initialize(settings(category="Technical"), {}, 0)
    client = Mock()
    client.complete.side_effect = [
        json.dumps({"questions": [draft("Same?")]}),
        json.dumps({"questions": [draft("same!")]}),
        json.dumps({"questions": [draft("ＳＡＭＥ")]}),
        json.dumps({"questions": [draft("Different?")]}),
    ]
    factory = lambda: nullcontext(client)
    generate_next(state, {}, factory, lambda: 1)
    skip(state, {}, factory, lambda: 2)
    assert state.status == Status.ERROR and state.pending == "question"
    assert state.current.skipped
    retry(state, {}, factory, lambda: 3)
    assert [turn.question.question for turn in state.turns] == ["Same?", "Different?"]
    transition(state, Status.EVALUATING)
    state.pending = "evaluation"
    recover_interruption(state)
    assert state.status == Status.ERROR
    end(state, Reason.USER, 4)
    assert transcript(state)["average_score"] is None


def test_custom_topic_and_opt_in_context_privacy():
    profile = CandidateContext.model_validate({
        "target_role": "Analyst", "experience_level": "Junior",
        "technical_skills": [{"label": f"Skill {i}"} for i in range(8)] + [{"label": "SAP FICO"}],
        "employment": [{"label": "Analyst", "organization": "PRIVATE EMPLOYER"}],
    })
    job = JobContext.model_validate(job_payload(required_skills=[
        claim("SAP FICO", "SAP FICO is required. PRIVATE RAW QUOTE", kind="technical"),
    ]))
    config = settings(preferred_topics=["SAP FICO"], use_profile=True, use_job=True)
    context = context_for(config, profile, job)
    assert context["candidate"]["technical_skills"][0] == "SAP FICO"
    assert context_for(settings(), profile, job) == {}
    state = initialize(config, context, 0)
    client = Mock()
    client.complete.return_value = json.dumps({"questions": [draft("How would you use SAP FICO?")]})
    generate_next(state, context, lambda: nullcontext(client), lambda: 1)
    prompt = client.complete.call_args.args[0]
    assert "SAP FICO" in prompt
    assert "PRIVATE EMPLOYER" not in prompt and "PRIVATE RAW QUOTE" not in prompt
    assert state.current.question.topic == "SAP FICO"
    with pytest.raises(ValueError, match="ready|changed"):
        generate_next(state, {}, lambda: nullcontext(client), lambda: 2)


def test_foundational_repeat_rotates_mixed_coverage():
    state = initialize(settings(preferred_topics=["SQL", "SAP FICO"]), {}, 0)
    state.turns.append(InterviewTurn(question=question("First?"), evaluation=outcome(2)))
    state.decisions.append(select_question(state))
    state.turns.append(InterviewTurn(question=question("Foundation?"), evaluation=outcome(1)))
    selected = select_question(state)
    assert (selected.action, selected.category, selected.topic) == ("change_topic", "Behavioral", "SAP FICO")
    assert state.topic_coverage["SQL"] == {"asked": 2, "evaluated": 2, "skipped": 0}


def test_interrupted_after_saving_feedback_does_not_retry_evaluation():
    state = initialize(settings(), {}, 0)
    transition(state, Status.GENERATING)
    transition(state, Status.AWAITING)
    state.turns.append(InterviewTurn(question=question("First?"), answer="Kept", evaluation=outcome(7)))
    transition(state, Status.EVALUATING)
    state.pending = "evaluation"
    recover_interruption(state)
    assert state.status == Status.SELECTING and state.pending is None
    assert state.current.evaluation.score == 7
