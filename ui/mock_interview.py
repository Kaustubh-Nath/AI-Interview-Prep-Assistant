"""Conversational presentation for the local mock interview state machine."""

from collections.abc import Callable
import json
import re
from time import monotonic

import streamlit as st
from pydantic import ValidationError

from config.settings import Settings
from core.llm_client import GroqClient
from models.intelligence import CandidateContext, EXPERIENCE_LEVELS, JobContext
from models.mock_interview import DURATIONS, MODES, InterviewState, InterviewTurn, MockConfig, Reason, Status
from models.practice import CATEGORIES, DIFFICULTIES, MAX_ANSWER_CHARS
from services.mock_interview_session import (
    PAUSABLE, ClientFactory, check_time, context_for, context_matches, elapsed, end, generate_next,
    initialize, pause, recover_interruption, resume, retry, skip, submit, transcript,
)

_SETTINGS_KEYS = (
    "mi_role", "mi_level", "mi_company", "mi_category", "mi_difficulty", "mi_topics",
    "mi_count", "mi_duration", "mi_mode", "mi_profile", "mi_job",
)


def preserve_mock_inputs() -> None:
    for key in list(st.session_state):
        if key in _SETTINGS_KEYS or key.startswith("mi_answer_"):
            st.session_state[key] = st.session_state[key]


def _defaults(profile: CandidateContext | None) -> None:
    preferences = st.session_state.get("account_preferences")
    values = {
        "mi_role": profile.target_role if profile else (preferences.target_role if preferences and preferences.target_role else "Software Engineer"),
        "mi_level": profile.experience_level if profile else (preferences.experience_level if preferences else "Fresher"),
        "mi_company": (profile.target_company or "") if profile else "",
        "mi_topics": "\n".join(profile.preferred_interview_topics[:8]) if profile else "",
    }
    if preferences:
        values.update(mi_category=preferences.category, mi_difficulty=preferences.difficulty,
                      mi_count=preferences.question_count, mi_mode=preferences.mode)
    previous = st.session_state.get("mi_defaults", {})
    for key, value in values.items():
        if key not in st.session_state or st.session_state[key] == previous.get(key):
            st.session_state[key] = value
    st.session_state["mi_defaults"] = values


def _clear_drafts() -> None:
    for key in list(st.session_state):
        if key.startswith("mi_answer_"):
            del st.session_state[key]


def _discard() -> None:
    for key in list(st.session_state):
        if key.startswith("mi_"):
            del st.session_state[key]


def _configuration(
    state: InterviewState | None, client_factory: ClientFactory,
    profile: CandidateContext | None, job: JobContext | None,
) -> None:
    _defaults(profile)
    with st.expander("Interview settings", expanded=state is None):
        st.caption("Coaching shows feedback after each evaluated answer. Simulation keeps all scores, reference answers and feedback hidden until the interview ends.")
        left, middle, right = st.columns(3)
        role = left.text_input("Target job role", key="mi_role", max_chars=240)
        level = middle.selectbox("Experience level", EXPERIENCE_LEVELS, key="mi_level")
        company = right.text_input("Target company (optional)", key="mi_company", max_chars=240)
        category = left.selectbox("Interview category", CATEGORIES, index=CATEGORIES.index("Mixed"), key="mi_category")
        difficulty = middle.selectbox("Starting difficulty", DIFFICULTIES, key="mi_difficulty")
        mode = right.selectbox("Interview mode", MODES, key="mi_mode")
        count = left.number_input("Question limit", min_value=3, max_value=15, value=10, step=1, key="mi_count")
        duration = middle.selectbox(
            "Optional duration", DURATIONS, format_func=lambda value: "Untimed" if value is None else f"{value} minutes",
            key="mi_duration",
        )
        topics = st.text_area(
            "Preferred topics (optional)", key="mi_topics", max_chars=2_000,
            help="Up to eight topics, separated by commas or newlines. Custom skills are welcome.",
        )
        use_profile = st.checkbox("Include confirmed candidate context", key="mi_profile", disabled=profile is None)
        use_job = st.checkbox("Include analyzed job requirements", key="mi_job", disabled=job is None)
        st.caption(
            "Starting sends settings and any opted-in context to Groq. Submitting sends your answer and "
            "question rubric. Remove private details first. Company tailoring creates practice questions."
        )
        confirm = state is None or st.checkbox("Confirm replacing the current interview", key=f"mi_replace_{state.id}")
        if not st.button("Start mock interview" if state is None else "Start new mock interview",
                         type="primary", disabled=not confirm):
            return
        try:
            config = MockConfig(
                target_role=role, experience_level=level, target_company=company.strip() or None,
                category=category, difficulty=difficulty, mode=mode, question_count=count, duration_minutes=duration,
                preferred_topics=[value.strip() for value in re.split(r"[,\n]", topics) if value.strip()],
                use_profile=bool(use_profile and profile), use_job=bool(use_job and job),
            )
        except ValidationError:
            st.error("Enter a role and use up to eight nonempty topics of 240 characters each.")
            return
        context = context_for(config, profile, job)
        replacement = initialize(config, context, monotonic())
        # Preserve the old interview until a valid replacement question is available.
        if state is None:
            st.session_state["mi_state"] = replacement
        with st.spinner("Generating the first question…"):
            generate_next(replacement, context, client_factory)
        if state is not None and replacement.status != Status.AWAITING:
            st.error(replacement.error or "The new interview did not start in time. Your current interview is available.")
            return
        _clear_drafts()
        st.session_state["mi_state"] = replacement
        st.rerun()


def _feedback(turn: InterviewTurn) -> None:
    evaluation = turn.evaluation
    if evaluation is None:
        return
    st.markdown(f"**Practice feedback · {evaluation.score:.2f}/10**")
    for name, items in (
        ("Demonstrated concepts", evaluation.demonstrated_concepts),
        ("Strengths", evaluation.strengths), ("Weaknesses", evaluation.weaknesses),
        ("Missing concepts", evaluation.missing_concepts), ("Factual corrections", evaluation.factual_corrections),
        ("Improvement recommendations", evaluation.recommendations),
    ):
        if items:
            st.markdown(f"**{name}**")
            for item in items:
                st.text(item)
    st.text(evaluation.clarity_and_relevance)
    st.markdown("**Reference answer**")
    st.text(turn.question.reference_answer)
    st.markdown("**Improved sample answer**")
    st.text(evaluation.improved_answer)


def _conversation(state: InterviewState) -> None:
    for number, turn in enumerate(state.turns, start=1):
        with st.chat_message("assistant"):
            st.caption(f"Question {number} · {turn.question.category} · {turn.question.topic}")
            st.text(turn.question.question)
        if turn.answer is not None:
            with st.chat_message("user"):
                st.text(turn.answer)
        elif turn.skipped:
            st.caption("Skipped")
        if state.config.mode == "Coaching":
            _feedback(turn)


def _summary(state: InterviewState) -> None:
    report = transcript(state)
    st.subheader("Interview summary")
    st.caption("Practice scores are feedback for preparation. They do not predict hiring outcomes.")
    st.text(f"{state.config.target_role} · {state.config.experience_level} · {state.config.mode}")
    st.text(f"{state.config.category} · Started at {state.config.difficulty} · Limit {state.config.question_count} questions")
    st.text(f"Duration limit: {state.config.duration_minutes or 'Untimed'}"
            + (" minutes" if state.config.duration_minutes else ""))
    if state.config.target_company:
        st.text(f"Company: {state.config.target_company}")
    if state.config.preferred_topics:
        st.text("Preferred topics: " + ", ".join(state.config.preferred_topics))
    asked, evaluated, skipped = st.columns(3)
    asked.metric("Questions asked", report["questions_asked"])
    evaluated.metric("Answers evaluated", report["answers_evaluated"])
    skipped.metric("Questions skipped", report["questions_skipped"])
    st.text(f"{state.completion_reason.value} · {state.accumulated_seconds:.0f} active seconds")
    avg = report["average_score"]
    st.text(f"Average practice score: {avg:.1f}/10" if avg is not None else "Average practice score: unavailable")
    st.text("Topics asked: " + (", ".join(report["topics_asked"]) or "None"))
    st.text("Topics evaluated: " + (", ".join(report["topics_evaluated"]) or "None"))
    st.text("Difficulty progression: " + (" → ".join(report["difficulty_progression"]) or "None"))
    for i, turn in enumerate(state.turns, 1):
        status = "Evaluated" if turn.evaluation else "Skipped" if turn.skipped else "Unevaluated"
        with st.expander(f"Question {i} · {status}"):
            st.text(turn.question.question)
            if turn.answer is not None:
                st.text(turn.answer)
            _feedback(turn)
    with st.expander("Strategy history"):
        for decision in state.decisions:
            st.text(f"{decision.action.replace('_', ' ').title()} · {decision.topic} · {decision.reason}")
    st.caption("The JSON transcript may contain your submitted answers. Review it before sharing.")
    st.download_button("Download interview transcript", json.dumps(report, ensure_ascii=False, indent=2),
                       file_name="mock_interview.json", mime="application/json", on_click="ignore")
    confirm = st.checkbox("Confirm discarding the completed interview", key="mi_discard")
    st.button("Discard interview", disabled=not confirm, on_click=_discard)


def _active(
    state: InterviewState, client_factory: ClientFactory,
    profile: CandidateContext | None, job: JobContext | None,
) -> None:
    context = context_for(state.config, profile, job)
    compatible = context_matches(state, context) and (
        not state.config.use_profile or st.session_state.get("mi_profile")
    ) and (not state.config.use_job or st.session_state.get("mi_job"))
    st.caption(f"{state.config.mode} · {state.status.value} · {elapsed(state, monotonic()):.0f} active seconds")
    st.progress(len(state.turns) / state.config.question_count,
                text=f"{len(state.turns)} of {state.config.question_count} question slots used")
    if state.config.mode == "Coaching":
        st.caption(f"Current difficulty: {state.difficulty}")
    if not compatible:
        st.info("Selected context changed or was withdrawn. Start a new interview to continue with current context.")
    _conversation(state)
    if state.status == Status.ERROR:
        st.error(state.error or "The interview request failed.")
        if st.button("Retry failed operation", disabled=not compatible):
            with st.spinner("Retrying…"):
                retry(state, context, client_factory)
            st.rerun()
    elif state.status == Status.SELECTING:
        if st.button("Continue interview", disabled=not compatible):
            with st.spinner("Generating the next question…"):
                generate_next(state, context, client_factory)
            st.rerun()
    elif state.status == Status.AWAITING and state.current:
        question = state.current.question
        answer = st.text_area("Your mock interview answer", key=f"mi_answer_{question.id}", max_chars=MAX_ANSWER_CHARS)
        if st.button("Submit answer", disabled=not compatible):
            with st.spinner("Evaluating your answer…"):
                accepted = submit(state, question.id, answer, context, client_factory)
            if accepted or state.status == Status.COMPLETED:
                st.rerun()
            st.error("Enter a substantive answer before submitting.")
        if st.button("Skip question", disabled=not compatible):
            with st.spinner("Moving to the next question…"):
                skip(state, context, client_factory)
            st.rerun()
    left, right, refresh = st.columns(3)
    if state.status == Status.PAUSED:
        if left.button("Resume interview"):
            resume(state, monotonic())
            st.rerun()
    elif state.status in PAUSABLE and left.button("Pause interview"):
        pause(state, monotonic())
        st.rerun()
    if right.button("End interview"):
        end(state, Reason.USER, monotonic())
        st.rerun()
    refresh.button("Refresh elapsed time")


def render_mock_interview(settings: Callable[[], Settings]) -> None:
    st.header("Mock Interview")
    st.caption("The timer is checked on app interactions and when requests return.")
    profile, job = st.session_state.get("ci_profile"), st.session_state.get("ci_job")
    state = st.session_state.get("mi_state")
    if state is not None and not check_time(state, monotonic()):
        recover_interruption(state)
    def client_factory() -> GroqClient:
        return GroqClient(settings())

    _configuration(state, client_factory, profile, job)
    if state is None:
        return
    if check_time(state, monotonic()):
        _summary(state)
    else:
        _active(state, client_factory, profile, job)
