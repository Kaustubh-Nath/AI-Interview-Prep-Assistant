"""Owner-scoped history, roadmap progress, and local reports."""

import json

import pandas as pd
import streamlit as st

from analytics.metrics import performance
from models.practice import CATEGORIES, DIFFICULTIES
from services.report_generator import performance_pdf, score_string
from ui.account import Binding
from ui.analytics_state import clear_history

_STATUSES = ("Not started", "In progress", "Completed")


def _roadmap(active: Binding, record_id: str) -> None:
    st.subheader("Saved learning roadmap")
    rows = active.call(active.store.roadmap, record_id)
    if not rows and st.button("Save learning roadmap"):
        active.call(active.store.save_roadmap, record_id, job_id=st.session_state.get("ci_saved_job_id"))
        st.rerun()
    for item in rows:
        with st.expander(f'{item["priority"]} · {item["topic"]}'):
            for field in ("evidence", "objective", "activity", "criterion"):
                st.text(f"{field.title()}: {item[field]}")
            selected = st.selectbox("Progress", _STATUSES, index=_STATUSES.index(item["status"]),
                                    key=f'roadmap_{item["id"]}_{item["revision"]}')
            if st.button("Save progress", key=f'roadmap_save_{item["id"]}'):
                active.call(active.store.update_roadmap_item, record_id, item["id"], selected, item["revision"])
                st.rerun()


def render_interview_history(active: Binding) -> None:
    st.header("Interview History")
    cols = st.columns(4)
    search = cols[0].text_input("Search by role", max_chars=240)
    kind = cols[1].selectbox("Session type", (None, "Mock Interview", "Practice Studio"),
                             format_func=lambda key: key or "All types")
    category = cols[2].selectbox("Category", (None, *CATEGORIES), format_func=lambda key: key or "All categories")
    difficulty = cols[3].selectbox("Starting difficulty", (None, *DIFFICULTIES),
                                    format_func=lambda key: key or "All difficulties")
    newest = st.selectbox("Sort sessions", ("Newest first", "Oldest first")) == "Newest first"
    page = st.number_input("History page", min_value=1, max_value=10_000, value=1)
    rows, total = active.call(active.store.interviews, search=search, session_type=kind,
                              category=category, difficulty=difficulty, newest=newest, offset=(page - 1) * 20)
    st.caption(f"{total} matching saved sessions · 20 per page")
    if not rows:
        st.info("No saved sessions on this page.")
        return
    records = []
    for record in rows:
        metrics = performance(record)
        records.append({
            "Date (UTC)": record.recorded_at.strftime("%Y-%m-%d %H:%M:%S"), "Session": record.session_type,
            "Role": record.role, "Category": record.category, "Difficulty": record.configuration.difficulty,
            "Status": record.completion_status, "Score": score_string(metrics["overall_score"]),
            "Coverage": score_string(metrics["assessment_coverage"], "%"), "Evaluated": metrics["evaluations"],
        })
    st.dataframe(pd.DataFrame(records), hide_index=True)
    by_id = {record.id: record for record in rows}
    record_id = st.selectbox(
        "Saved interview", tuple(by_id),
        format_func=lambda key: f"{by_id[key].role} · {by_id[key].recorded_at:%Y-%m-%d %H:%M:%S} UTC · {by_id[key].session_type}",
    )
    confirmed = st.checkbox("Confirm deleting this saved interview", key=f"history_delete_{record_id}")
    if st.button("Delete saved interview", disabled=not confirmed):
        active.call(active.store.delete_interview, record_id)
        st.session_state.setdefault("analytics_seen", set()).add(record_id)
        st.rerun()
    preferences = st.session_state.get("account_preferences")
    include = False
    if not preferences or preferences.report_privacy != "Summary only":
        include = st.checkbox("Include submitted answers in this report", key=f"history_answers_{record_id}")
    st.caption("Feedback can contain answer excerpts. Inspect reports before sharing.")
    report = active.call(active.store.export_interview, record_id, include_answers=include)
    st.dataframe(pd.DataFrame([{key: row[key] for key in ("number", "category", "topic", "status", "score")}
                               for row in report["questions"]]), hide_index=True)
    st.download_button("Download historical PDF", performance_pdf(report), "interview-history.pdf", "application/pdf",
                       on_click="ignore")
    st.download_button("Download historical JSON", json.dumps(report, ensure_ascii=False, allow_nan=False),
                       "interview-history.json", "application/json", on_click="ignore")
    _roadmap(active, record_id)
    clear = st.checkbox("Confirm clearing all saved interview history")
    if st.button("Clear saved interview history", disabled=not clear):
        clear_history()
        if error := st.session_state.pop("analytics_clear_error", None):
            st.error(error)
        else:
            st.rerun()
