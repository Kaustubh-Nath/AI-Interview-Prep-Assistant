"""Build detached, completed-session snapshots without a UI dependency."""

from datetime import datetime, timezone

from models.analytics import AnalyticsQuestion, AnalyticsSession
from models.mock_interview import Status


def _row(number, turn) -> AnalyticsQuestion:
    evaluation = turn.evaluation
    answer = (getattr(turn, "evaluated_answer", None) if evaluation else None) or turn.answer or None
    if evaluation is not None:
        status = "Evaluated"
    elif turn.skipped:
        status = "Skipped"
    elif getattr(turn, "evaluation_failed", False):
        status = "Failed"
    else:
        status = "Unevaluated" if answer else "Unanswered"
    return AnalyticsQuestion(number=number, question=turn.question, status=status, answer=answer, evaluation=evaluation)


def archive_session(history: dict, seen: set, session: AnalyticsSession) -> bool:
    if session.id in seen:
        return False
    history[session.id] = session.model_copy(deep=True)
    seen.add(session.id)
    return True


def completed_snapshots(mock, practice):
    now = datetime.now(timezone.utc)
    if mock is not None and mock.status == Status.COMPLETED:
        cfg = mock.config
        yield AnalyticsSession(
            id=mock.id, session_type="Mock Interview", role=cfg.target_role, category=cfg.category,
            configuration=cfg, recorded_at=now, started_at=mock.created_at,
            strategy=[decision.model_dump(mode="json") for decision in mock.decisions],
            context_fingerprint=mock.context_fingerprint,
            completion_reason=mock.completion_reason.value, completion_status="Completed",
            configured_questions=cfg.question_count, active_seconds=mock.accumulated_seconds,
            questions=[_row(i, turn) for i, turn in enumerate(mock.turns, 1)],
        )
    if practice is not None and practice.finalized:
        cfg = practice.configuration
        yield AnalyticsSession(
            id=practice.id, session_type="Practice Studio", role=cfg.target_role, category=cfg.category,
            configuration=cfg, recorded_at=now, started_at=practice.created_at,
            context_fingerprint=practice.context_fingerprint.hex(), completion_reason=practice.completion_reason,
            completion_status="Finalized", configured_questions=cfg.question_count,
            questions=[_row(i, turn) for i, turn in enumerate(practice.presented_turns.values(), 1)],
        )
