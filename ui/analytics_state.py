"""Connect completed workflow snapshots to guest history or authenticated storage."""

import streamlit as st

from database.engine import StorageError
from services.analytics_history import archive_session, completed_snapshots
from ui.account import binding


def capture_completed_sessions() -> None:
    state = st.session_state
    active = binding()
    seen = state.setdefault("analytics_seen", set())
    for session in completed_snapshots(state.get("mi_state"), state.get("ps_session")):
        if session.id in seen:
            continue
        if active:
            state.setdefault("account_pending_interviews", {}).setdefault(session.id, session.model_copy(deep=True))
        else:
            archive_session(state.setdefault("analytics_history", {}), seen, session)
    state.setdefault("analytics_history", {})
    if active:
        pending = state.get("account_pending_interviews", {})
        for record_id, session in list(pending.items()):
            try:
                active.call(active.store.save_interview, session)
            except StorageError:
                st.warning("A completed session is still in this browser session. Saving will retry on the next interaction.")
                break
            seen.add(record_id)
            pending.pop(record_id)


def clear_history() -> None:
    active = binding()
    if active:
        try:
            active.call(active.store.clear_interviews)
        except StorageError as error:
            st.session_state["analytics_clear_error"] = str(error)
            return
        pending = st.session_state.pop("account_pending_interviews", {})
        st.session_state.setdefault("analytics_seen", set()).update(pending)
    st.session_state["analytics_history"] = {}
