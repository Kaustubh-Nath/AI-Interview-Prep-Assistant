"""Capture finalized work once and keep it independent of the active workspace."""

from datetime import datetime, timezone

import streamlit as st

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
    """Snapshot a record once, including after the history has been cleared."""
    if session.id in seen:
        return False
    history[session.id] = session.model_copy(deep=True)
    seen.add(session.id)
    return True


def capture_completed_sessions() -> None:
    mock = st.session_state.get("mi_state")
    practice = st.session_state.get("ps_session")
    history = st.session_state.setdefault("analytics_history", {})
    seen = st.session_state.setdefault("analytics_seen", set())
    now = datetime.now(timezone.utc)
    if mock is not None and mock.status == Status.COMPLETED and mock.id not in seen:
        cfg = mock.config
        archive_session(history, seen, AnalyticsSession(
            id=mock.id, session_type="Mock Interview", role=cfg.target_role, category=cfg.category,
            configuration=cfg, recorded_at=now, completion_reason=mock.completion_reason.value,
            completion_status="Completed", configured_questions=cfg.question_count,
            active_seconds=mock.accumulated_seconds,
            questions=[_row(i, turn) for i, turn in enumerate(mock.turns, 1)],
        ))
    if practice is not None and getattr(practice, "finalized", False) and practice.id not in seen:
        cfg = practice.configuration
        archive_session(history, seen, AnalyticsSession(
            id=practice.id, session_type="Practice Studio", role=cfg.target_role, category=cfg.category,
            configuration=cfg, recorded_at=now, completion_reason=practice.completion_reason,
            completion_status="Finalized", configured_questions=cfg.question_count,
            questions=[_row(i, turn) for i, turn in enumerate(practice.presented_turns.values(), 1)],
        ))


def clear_history() -> None:
    st.session_state["analytics_history"] = {}
