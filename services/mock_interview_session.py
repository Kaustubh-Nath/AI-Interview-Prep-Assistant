"""Orchestrate one adaptive interview using a monotonic, injectable clock."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from hashlib import sha256
import json
from time import monotonic

from core.exceptions import InterviewError
from core.llm_client import GroqClient
from core.text import redact_contacts
from models.intelligence import CandidateContext, JobContext
from models.mock_interview import Decision, InterviewState, InterviewTurn, MockConfig, Reason, Status
from models.practice import MAX_ANSWER_CHARS, PracticeConfig
from services.answer_evaluator import evaluate_mock_answer
from services.interview_policy import Policy, select_question
from services.practice_session import practice_context
from services.question_generator import generate_practice_questions
from services.skill_normalizer import normalize_skills

ClientFactory = Callable[[], AbstractContextManager[GroqClient]]
Clock = Callable[[], float]
PAUSABLE = {Status.AWAITING, Status.SELECTING, Status.ERROR}
_TRANSITIONS = {
    Status.INITIALIZING: {Status.GENERATING},
    Status.GENERATING: {Status.AWAITING, Status.ERROR},
    Status.AWAITING: {Status.EVALUATING, Status.SELECTING, Status.PAUSED},
    Status.EVALUATING: {Status.SELECTING, Status.ERROR},
    Status.SELECTING: {Status.GENERATING, Status.PAUSED},
    Status.ERROR: {Status.GENERATING, Status.EVALUATING, Status.PAUSED},
    Status.PAUSED: PAUSABLE,
    Status.COMPLETED: set(),
}


def transition(state: InterviewState, status: Status) -> None:
    if status not in _TRANSITIONS[state.status] and not (
        status == Status.COMPLETED and state.status != Status.COMPLETED
    ):
        raise ValueError("Invalid interview transition")
    state.status = status


def context_for(config: MockConfig, profile: CandidateContext | None, job: JobContext | None) -> dict:
    return practice_context(
        PracticeConfig(
            target_role=config.target_role, experience_level=config.experience_level,
            preferred_topic=config.preferred_topics[0] if config.preferred_topics else config.preferred_topic,
            use_profile=config.use_profile, use_job=config.use_job,
        ), profile, job,
    )


def _fingerprint(context: dict) -> str:
    return sha256(json.dumps(context, sort_keys=True).encode()).hexdigest()


def context_matches(state: InterviewState, context: dict) -> bool:
    return state.context_fingerprint == _fingerprint(context)


def initialize(config: MockConfig, context: dict, now: float) -> InterviewState:
    topics = config.preferred_topics or ([config.preferred_topic] if config.preferred_topic else [])
    if not topics:
        job = context.get("job_requirements", {})
        profile = context.get("candidate", {})
        topics = [*job.get("required_skills", []), *profile.get("preferred_topics", []),
                  *profile.get("technical_skills", [])]
    normalized = normalize_skills(redact_contacts(topic) for topic in topics)
    return InterviewState(
        config=config, context_fingerprint=_fingerprint(context),
        topics=[item.canonical for item in normalized.values()][:8] or ["Role fundamentals"],
        started_at=now, active_since=now,
    )


def elapsed(state: InterviewState, now: float) -> float:
    running = max(0.0, now - state.active_since) if state.active_since is not None else 0
    return state.accumulated_seconds + running


def end(state: InterviewState, reason: Reason, now: float) -> None:
    if state.status == Status.COMPLETED:
        return
    decision = select_question(state)
    state.decisions.append(Decision(
        action="complete", topic=decision.topic, category=decision.category,
        difficulty=state.difficulty, reason=reason.value,
    ))
    transition(state, Status.COMPLETED)
    state.accumulated_seconds = elapsed(state, now)
    state.active_since = None
    state.completion_reason = reason
    state.pending = state.plan = state.error = state.resume_status = None


def check_time(state: InterviewState, now: float) -> bool:
    limit = state.config.duration_minutes
    if state.status != Status.COMPLETED and limit is not None and elapsed(state, now) >= limit * 60:
        end(state, Reason.TIME, now)
    return state.status == Status.COMPLETED


def pause(state: InterviewState, now: float) -> None:
    if not check_time(state, now):
        previous = state.status
        transition(state, Status.PAUSED)
        state.resume_status = previous
        state.accumulated_seconds = elapsed(state, now)
        state.active_since = None


def resume(state: InterviewState, now: float) -> None:
    if state.status != Status.PAUSED or state.resume_status is None:
        raise ValueError("Only a paused interview can resume")
    transition(state, state.resume_status)
    state.resume_status = None
    state.active_since = now


def recover_interruption(state: InterviewState) -> None:
    if state.status == Status.EVALUATING and state.current and state.current.evaluation is not None:
        transition(state, Status.SELECTING)
        state.pending = None
    elif state.status in {Status.GENERATING, Status.EVALUATING}:
        _failure(state, "The last request was interrupted. Retry the failed operation.")


def _failure(state: InterviewState, message: str) -> None:
    transition(state, Status.ERROR)
    state.error = message


def generate_next(
    state: InterviewState, context: dict, client_factory: ClientFactory,
    clock: Clock = monotonic, policy: Policy = Policy(),
) -> None:
    if check_time(state, clock()):
        return
    if (state.status not in {Status.INITIALIZING, Status.SELECTING, Status.ERROR}
            or state.pending not in {None, "question"}):
        raise ValueError("Interview is not ready for another question")
    if not context_matches(state, context):
        raise ValueError("Interview personalization changed")
    if state.remaining <= 0:
        end(state, Reason.QUESTIONS, clock())
        return
    if state.plan is None:
        state.plan = select_question(state, policy)
        state.decisions.append(state.plan)
    decision = state.plan
    config = PracticeConfig(
        target_role=state.config.target_role, experience_level=state.config.experience_level,
        target_company=state.config.target_company, category=decision.category,
        difficulty=decision.difficulty, preferred_topic=decision.topic, question_count=1,
    )
    previous = state.current
    strategy = decision.model_dump(exclude={"reason"})
    if decision.action in {"reduce", "foundational", "follow_up"} and previous:
        strategy["previous_question"] = previous.question.question
        if previous.evaluation:
            strategy["missing_concepts"] = [
                redact_contacts(item)[:240] for item in previous.evaluation.missing_concepts[:3]
            ]
    transition(state, Status.GENERATING)
    state.pending = "question"
    state.error = None
    try:
        with client_factory() as client:
            question = generate_practice_questions(
                client, config, context, excluded=tuple(turn.question.question for turn in state.turns),
                strategy=strategy,
            )[0]
    except InterviewError as error:
        if not check_time(state, clock()):
            _failure(state, str(error))
        return
    if check_time(state, clock()):
        return
    state.turns.append(InterviewTurn(question=question.model_copy(update={"topic": decision.topic})))
    state.follow_up_count = state.follow_up_count + 1 if decision.action == "follow_up" else 0
    state.pending = state.plan = None
    transition(state, Status.AWAITING)


def _evaluate(state: InterviewState, context: dict, client_factory: ClientFactory, clock: Clock) -> None:
    turn = state.current
    if turn is None or turn.answer is None or turn.evaluation is not None:
        raise ValueError("No pending answer to evaluate")
    transition(state, Status.EVALUATING)
    state.pending = "evaluation"
    state.error = None
    try:
        with client_factory() as client:
            turn.evaluation = evaluate_mock_answer(client, turn.question, turn.answer)
            turn.evaluation_failed = False
    except InterviewError as error:
        turn.evaluation_failed = True
        if not check_time(state, clock()):
            _failure(state, str(error))
        return
    if check_time(state, clock()):
        return
    state.pending = None
    transition(state, Status.SELECTING)
    _after_turn(state, context, client_factory, clock)


def _after_turn(state: InterviewState, context: dict, client_factory: ClientFactory, clock: Clock) -> None:
    if state.remaining == 0:
        end(state, Reason.QUESTIONS, clock())
    elif state.config.mode == "Simulation":
        generate_next(state, context, client_factory, clock)


def submit(
    state: InterviewState, question_id: str, answer: str, context: dict,
    client_factory: ClientFactory, clock: Clock = monotonic,
) -> bool:
    if check_time(state, clock()):
        return False
    turn = state.current
    if (state.status != Status.AWAITING or turn is None or turn.question.id != question_id
            or turn.answer is not None or not context_matches(state, context)
            or len(answer) > MAX_ANSWER_CHARS or not redact_contacts(answer)):
        return False
    turn.answer = answer.strip()
    _evaluate(state, context, client_factory, clock)
    return True


def skip(state: InterviewState, context: dict, client_factory: ClientFactory, clock: Clock = monotonic) -> None:
    if check_time(state, clock()):
        return
    if state.status != Status.AWAITING or state.current is None or not context_matches(state, context):
        raise ValueError("There is no current question to skip")
    state.current.skipped = True
    transition(state, Status.SELECTING)
    generate_next(state, context, client_factory, clock)


def retry(state: InterviewState, context: dict, client_factory: ClientFactory, clock: Clock = monotonic) -> None:
    if check_time(state, clock()):
        return
    if state.status != Status.ERROR or not context_matches(state, context):
        raise ValueError("No compatible request to retry")
    if state.pending == "evaluation":
        _evaluate(state, context, client_factory, clock)
    elif state.pending == "question":
        generate_next(state, context, client_factory, clock)
    else:
        raise ValueError("No operation to retry")


def transcript(state: InterviewState) -> dict:
    """Return a user-facing export of completed work without internal context."""
    if state.status != Status.COMPLETED:
        raise ValueError("Complete the interview before exporting")
    evaluations = [turn.evaluation.score for turn in state.turns if turn.evaluation is not None]
    return {
        "configuration": state.config.model_dump(mode="json"),
        "completion_reason": state.completion_reason,
        "active_seconds": round(state.accumulated_seconds, 2),
        "questions_asked": len(state.turns), "answers_evaluated": len(evaluations),
        "questions_skipped": sum(turn.skipped for turn in state.turns),
        "average_score": sum(evaluations) / len(evaluations) if evaluations else None,
        "topics_asked": list(dict.fromkeys(turn.question.topic for turn in state.turns)),
        "topics_evaluated": list(dict.fromkeys(turn.question.topic for turn in state.turns if turn.evaluation)),
        "topic_coverage": state.topic_coverage,
        "difficulty_progression": [turn.question.difficulty for turn in state.turns],
        "turns": [turn.model_dump(mode="json", exclude={"question": {"id"}}) for turn in state.turns],
        "strategy": [decision.model_dump(mode="json") for decision in state.decisions],
    }
