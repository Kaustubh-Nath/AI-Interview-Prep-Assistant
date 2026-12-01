"""Local, session-only performance dashboard and privacy-aware downloads."""

import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analytics.metrics import compare_sessions, performance
from ui.account import binding
from ui.analytics_state import clear_history
from services.report_generator import analytics_export, performance_pdf, score_string


def _progression(rows):
    plot = go.Figure(go.Scatter(
        x=[row["number"] for row in rows], y=[row["score"] for row in rows],
        mode="lines+markers", connectgaps=False,
    ))
    plot.update_layout(title="Question score progression", yaxis={"title": "Score / 10", "range": [0, 10]},
                       xaxis={"title": "Question presented", "dtick": 1})
    st.plotly_chart(plot, width="stretch")


def _breakdowns(report):
    field = st.selectbox("Performance breakdown", ["topic", "skill", "category", "difficulty"])
    scored = [item for item in report["breakdowns"][field] if item["evaluations"]]
    if scored:
        frame = pd.DataFrame(scored)
        st.plotly_chart(px.bar(
            frame, x="mean", y="label", orientation="h", hover_data=["evaluations"],
            range_x=[0, 10], labels={"mean": "Mean score / 10", "label": field.title()},
        ), width="stretch")
    rows = report["dimensions"]
    if rows:
        category = st.selectbox("Rubric category", list(dict.fromkeys(row["category"] for row in rows)))
        dimensions = pd.DataFrame([row for row in rows if row["category"] == category])
        st.dataframe(dimensions, hide_index=True)
        if st.checkbox("Show rubric dimension chart"):
            st.plotly_chart(px.bar(
                dimensions, x="mean", y="dimension", color="rubric_version", barmode="group",
                orientation="h", range_x=[0, 10], hover_data=["evaluations"],
                labels={"mean": "Mean score / 10", "dimension": "Dimension"},
            ), width="stretch")
    scores = [row["score"] for row in report["questions"] if row["score"] is not None]
    if len(scores) >= 5 and st.checkbox("Show score distribution"):
        st.plotly_chart(px.histogram(x=scores, range_x=[0, 10], nbins=10, labels={"x": "Score / 10"}))


def _details(session):
    rows = session.questions
    cols = st.columns(4)
    choices = {}
    for col, name in zip(cols, ("category", "topic", "difficulty", "status"), strict=True):
        values = [row.status if name == "status" else getattr(row.question, name) for row in rows]
        choices[name] = col.multiselect(name.title(), sorted(set(values)), key=f"an_filter_{name}_{session.id}")
    data = []
    for row in rows:
        item = {"number": row.number, "category": row.question.category, "topic": row.question.topic,
                "difficulty": row.question.difficulty, "status": row.status}
        if any(selected and item[key] not in selected for key, selected in choices.items()):
            continue
        evaluation = row.evaluation
        data.append(item | {"score": evaluation.score if evaluation else None,
                            "feedback": evaluation.clarity_and_relevance if evaluation else ""})
    if data:
        st.dataframe(pd.DataFrame(data), hide_index=True)
    else:
        st.info("No questions match the current filters.")


def _comparison(sessions, label):
    ids = list(sessions)
    if len(ids) < 2:
        st.info("Complete or finalize two sessions to compare them.")
        return
    earlier = st.selectbox("Earlier session", ids[:-1], format_func=label)
    later = st.selectbox("Later session", ids[ids.index(earlier) + 1:], format_func=label)
    first, second = sessions[earlier], sessions[later]
    rows = []
    for session in (first, second):
        result = performance(session)
        rows.append({"Session": label(session.id), "Score": score_string(result["overall_score"]),
                     "Coverage": score_string(result["assessment_coverage"], "%"),
                     "Evaluations": result["evaluations"], "Category": session.category,
                     "Starting difficulty": session.configuration.difficulty})
    st.table(pd.DataFrame(rows))
    comparison = compare_sessions(first, second)
    st.caption(comparison["warning"])
    if comparison["difference"] is not None:
        st.text(f'Descriptive score difference: {comparison["difference"]:+.2f}/10')
        if comparison["topics"]:
            st.dataframe(pd.DataFrame(comparison["topics"]), hide_index=True)


def render_performance_analytics() -> None:
    st.header("Performance Analytics")
    active = binding()
    if error := st.session_state.pop("analytics_clear_error", None):
        st.error(error)
    if active:
        page = st.number_input("Saved analytics page", min_value=1, max_value=10_000, value=1)
        rows, total = active.call(active.store.interviews, offset=(page - 1) * 20)
        st.caption(f"{total} saved interviews · 20 per page")
        sessions = {record.id: record for record in reversed(rows)}
    else:
        sessions = st.session_state.get("analytics_history", {})
    if not sessions:
        st.info("Complete a Mock Interview or finalize a Practice Studio session to see analytics here.")
        return

    def label(session_id):
        session = sessions[session_id]
        return f"{session.session_type} · {session.role} · {session.recorded_at:%Y-%m-%d %H:%M:%S} UTC"

    selected = st.selectbox("Session", list(sessions), index=len(sessions) - 1, format_func=label)
    session = sessions[selected]
    profile, job = st.session_state.get("ci_profile"), st.session_state.get("ci_job")
    report = analytics_export(session, profile, job)
    metrics = report["metrics"]
    overview, details, insights, compare, export = st.tabs([
        "Overview", "Detailed evaluation", "Insights and roadmap", "Compare sessions", "Export",
    ])
    with overview:
        a, b, c, d = st.columns(4)
        a.metric("Overall performance", score_string(metrics["overall_score"]))
        b.metric("Assessment coverage", score_string(metrics["assessment_coverage"], "%"))
        c.metric("Evaluated questions", metrics["evaluations"])
        d.metric("Skipped questions", metrics["questions_skipped"])
        duration = metrics["active_seconds"]
        st.text(f"Active duration: {duration:.0f} seconds" if duration is not None else "Active duration: unavailable")
        if metrics["overall_score"] is not None:
            st.text(f'Performance percentage: {metrics["overall_score"] * 10:.1f}%')
        st.text("Completion rate: " + score_string(metrics["completion_rate"], "%"))
        st.text(report["preparation_indicator"])
        st.caption("Preparation indicator only. It does not estimate hiring or interview success.")
        if metrics["evaluations"]:
            if metrics["questions_presented"] > 1:
                _progression(report["questions"])
            st.table(pd.DataFrame([{key: score_string(metrics[key]) for key in
                                   ("mean", "median", "minimum", "maximum", "variability")} |
                                  {"completion_rate": score_string(metrics["completion_rate"], "%")}]))
            _breakdowns(report)
    with details:
        _details(session)
    with insights:
        st.caption("Findings with small samples are preliminary. Each question contributes to one topic or skill.")
        if report["findings"]:
            st.dataframe(pd.DataFrame(report["findings"]), hide_index=True)
        else:
            st.info("No assessment findings are available.")
        for item in report["learning_roadmap"]:
            with st.expander(f'{item["priority"]} · {item["topic"]}'):
                for key in ("reason", "evidence", "objective", "activity", "criterion"):
                    st.text(f"{key.title()}: {item[key]}")
        if active and report["learning_roadmap"] and st.button("Save this learning roadmap"):
            created = active.call(active.store.save_roadmap, session.id, job_id=st.session_state.get("ci_saved_job_id"))
            st.info("Learning roadmap saved." if created else "A roadmap is already saved. Update progress in Interview History.")
        for item in report["limitations"]:
            st.caption(item)
    with compare:
        _comparison(sessions, label)
        if len(sessions) >= 2 and st.checkbox("Show comparable trend on this page"):
            ordered = list(sessions.values())
            if all(compare_sessions(ordered[0], item)["difference"] is not None for item in ordered[1:]):
                st.plotly_chart(go.Figure(go.Scatter(
                    x=[item.recorded_at for item in ordered],
                    y=[performance(item)["overall_score"] for item in ordered], mode="lines+markers",
                )).update_layout(yaxis={"range": [0, 10], "title": "Score / 10"}), width="stretch")
            else:
                st.caption("A trend requires comparable sessions with sufficient assessments on this page.")
    with export:
        preferences = st.session_state.get("account_preferences")
        include = False
        if not preferences or preferences.report_privacy != "Summary only":
            include = st.checkbox("Include submitted answers and detailed feedback in exports", key=f"an_include_answers_{session.id}")
        if include:
            st.warning("The appendix may contain private information. Review the download before sharing.")
        export_report = analytics_export(session, profile, job, include_answers=True) if include else report
        st.download_button("Download analytics JSON", json.dumps(export_report, ensure_ascii=False, allow_nan=False),
                           "performance_analytics.json", "application/json", on_click="ignore")
        st.download_button("Download performance PDF", performance_pdf(export_report),
                           "performance_report.pdf", "application/pdf", on_click="ignore")
    confirm = st.checkbox("Confirm clearing analytics history", key="an_confirm_clear")
    st.button("Clear analytics history", disabled=not confirm, on_click=clear_history)
