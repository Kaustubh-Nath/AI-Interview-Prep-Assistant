"""Guided interview practice with explicit, session-scoped API actions."""

from collections.abc import Callable
import json

import streamlit as st
from pydantic import ValidationError

from config.settings import Settings
from core.exceptions import InterviewError
from core.llm_client import GroqClient
from models.intelligence import CandidateContext, EXPERIENCE_LEVELS
from models.practice import CATEGORIES, DIFFICULTIES, MAX_ANSWER_CHARS, MAX_QUESTIONS, PracticeConfig, PracticeEvaluation
from services.answer_evaluator import evaluate_practice_answer
from services.practice_session import PracticeSession, PracticeTurn, practice_context
from services.question_generator import generate_practice_questions

_CONFIG_KEYS = (
    "ps_role", "ps_level", "ps_company", "ps_category", "ps_difficulty",
    "ps_topic", "ps_count", "ps_use_profile", "ps_use_job",
)


def preserve_practice_inputs() -> None:
    """Keep configuration widgets when the user switches workspaces."""
    for key in _CONFIG_KEYS:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]


def _clear() -> None:
    for key in list(st.session_state):
        if key.startswith("ps_"):
            del st.session_state[key]


def _profile_defaults(profile: CandidateContext | None) -> None:
    preferences = st.session_state.get("account_preferences")
    values = {
        "ps_role": profile.target_role if profile else (preferences.target_role if preferences and preferences.target_role else "Software Engineer"),
        "ps_level": profile.experience_level if profile else (preferences.experience_level if preferences else "Fresher"),
        "ps_company": (profile.target_company or "") if profile else "",
        "ps_topic": profile.preferred_interview_topics[0] if profile and profile.preferred_interview_topics else "",
    }
    if preferences:
        values.update(ps_category=preferences.category, ps_difficulty=preferences.difficulty,
                      ps_count=min(MAX_QUESTIONS, preferences.question_count))
    previous = st.session_state.get("ps_defaults", {})
    if values != previous:
        for key, value in values.items():
            if key not in st.session_state or st.session_state[key] == previous.get(key):
                st.session_state[key] = value
        st.session_state["ps_defaults"] = values


def _configuration(active: PracticeSession | None, settings: Callable[[], Settings]) -> None:
    profile = st.session_state.get("ci_profile")
    job = st.session_state.get("ci_job")
    _profile_defaults(profile)

    role_col, level_col, company_col = st.columns(3)
    role = role_col.text_input("Target job role", key="ps_role", max_chars=240)
    experience = level_col.selectbox("Experience level", EXPERIENCE_LEVELS, key="ps_level")
    company = company_col.text_input("Target company (optional)", key="ps_company", max_chars=240)
    cat_col, diff_col, topic_col, count_col = st.columns([1, 1, 2, 1])
    category = cat_col.selectbox("Interview category", CATEGORIES, index=CATEGORIES.index("Mixed"), key="ps_category")
    difficulty = diff_col.selectbox("Difficulty", DIFFICULTIES, key="ps_difficulty")
    topic = topic_col.text_input("Preferred topic or skill (optional)", key="ps_topic", max_chars=240)
    count = count_col.number_input("Number of questions", min_value=1, max_value=MAX_QUESTIONS, value=5, step=1, key="ps_count")
    use_profile = st.checkbox("Include confirmed skills, projects, roles and preferred topics", disabled=profile is None, key="ps_use_profile")
    use_job = st.checkbox("Include analyzed job requirements", disabled=job is None, key="ps_use_job")
    st.caption(
        "Generation sends these settings and any selected context to Groq. Evaluation sends your submitted answer "
        "and question rubric. Remove private details. Company tailoring produces practice questions."
    )
    config = None
    try:
        config = PracticeConfig(
            target_role=role, experience_level=experience, target_company=company.strip() or None,
            category=category, difficulty=difficulty, preferred_topic=topic.strip() or None,
            question_count=count, use_profile=bool(use_profile and profile), use_job=bool(use_job and job),
        )
    except ValidationError:
        pass
    if active:
        if config != active.configuration or (config and not active.matches_context(practice_context(config, profile, job))):
            st.info("Your settings or selected context changed. Start a new session to apply the changes.")
        st.caption("Starting a new session replaces this session after the new questions are ready.")
    if st.button("Start new practice session" if active else "Start practice session", type="primary"):
        if config is None:
            st.error("Enter a target job role and choose a valid configuration.")
            return
        context = practice_context(config, profile, job)
        try:
            with st.spinner("Generating practice questions…"), GroqClient(settings()) as client:
                questions = generate_practice_questions(client, config, context)
        except InterviewError as error:
            st.error(str(error))
        else:
            _clear_answer_widgets()
            st.session_state["ps_session"] = PracticeSession.start(config, context, questions)
            st.rerun()


def _clear_answer_widgets() -> None:
    for key in list(st.session_state):
        if key.startswith("ps_answer_"):
            del st.session_state[key]


def _show_feedback(feedback: PracticeEvaluation) -> None:
    st.subheader(f"Practice feedback · {feedback.score:.2f}/10")
    st.caption("Use this score to guide your preparation. It does not predict hiring outcomes.")
    for label, items in (
        ("Strengths", feedback.strengths), ("Weaknesses", feedback.weaknesses),
        ("Missing concepts", feedback.missing_concepts), ("Factual corrections", feedback.factual_corrections),
        ("Improvement recommendations", feedback.recommendations),
    ):
        if items:
            st.markdown(f"**{label}**")
            for item in items:
                st.text(item)
    st.markdown("**Clarity and relevance**")
    st.text(feedback.clarity_and_relevance)
    st.markdown("**Improved sample answer**")
    st.text(feedback.improved_answer)


def _evaluate(turn: PracticeTurn, settings: Callable[[], Settings]) -> None:
    if not turn.answer.strip():
        st.error("Enter an answer before requesting feedback.")
        return
    if turn.evaluation is not None and turn.answer == turn.evaluated_answer:
        return
    try:
        with st.spinner("Evaluating your answer…"), GroqClient(settings()) as client:
            feedback = evaluate_practice_answer(client, turn.question, turn.answer)
    except InterviewError as error:
        turn.evaluation_failed = True
        st.error(str(error))
    else:
        turn.evaluation_failed = False
        turn.evaluation = feedback
        turn.evaluated_answer = turn.answer
        turn.revealed = True
        turn.skipped = False


def _regenerate(
    session: PracticeSession, single: bool, context: dict[str, object], settings: Callable[[], Settings],
) -> None:
    positions = session.replaceable(single=single)
    if not positions:
        st.info("There are no unanswered questions to replace.")
        return
    try:
        with st.spinner("Generating replacement questions…"), GroqClient(settings()) as client:
            questions = generate_practice_questions(
                client, session.configuration, context,
                count=len(positions), excluded=tuple(session.exclusion_questions()),
            )
    except InterviewError as error:
        st.error(str(error))
    else:
        for index in positions:
            st.session_state.pop(f"ps_answer_{session.turns[index].question.id}", None)
        session.replace(positions, questions)
        st.rerun()


def _practice(session: PracticeSession, settings: Callable[[], Settings]) -> None:
    turn = session.turns[session.current]
    question = turn.question
    if not session.finalized:
        session.presented_turns.setdefault(question.id, turn)
    configuration = session.configuration
    st.caption(f"Active session · {configuration.target_role} · {configuration.experience_level}")
    st.subheader(f"Question {session.current + 1} of {len(session.turns)}")
    meter = st.empty()
    st.caption(f"{question.category} · {question.difficulty} · {question.topic}")
    st.text(question.question)
    if turn.skipped:
        st.caption("Skipped. You can still answer this question.")
    key = f"ps_answer_{question.id}"
    if key not in st.session_state:
        st.session_state[key] = turn.answer
    turn.answer = st.text_area("Your practice answer", key=key, max_chars=MAX_ANSWER_CHARS, disabled=session.finalized)

    evaluate_col, reveal_col = st.columns(2)
    if evaluate_col.button("Evaluate practice answer", disabled=session.finalized):
        _evaluate(turn, settings)
    if reveal_col.button("Reveal reference answer", disabled=turn.revealed):
        turn.revealed = True
    if turn.revealed:
        st.markdown("**Reference answer**")
        st.text(question.reference_answer)
    if turn.evaluation:
        if turn.answer != turn.evaluated_answer:
            st.caption("The feedback below is for your previous submitted answer.")
        _show_feedback(turn.evaluation)

    done = sum(item.evaluation is not None or item.skipped for item in session.turns)
    meter.progress(done / len(session.turns), text=f"{done} of {len(session.turns)} evaluated or skipped")

    prev_col, skip_col, next_col = st.columns(3)
    if prev_col.button("Previous question", disabled=session.current == 0):
        session.move(-1)
        st.rerun()
    if skip_col.button("Skip question", disabled=session.finalized):
        session.skip()
        st.rerun()
    if next_col.button("Next question", disabled=session.current == len(session.turns) - 1):
        session.move(1)
        st.rerun()

    context = practice_context(configuration, st.session_state.get("ci_profile"), st.session_state.get("ci_job"))
    consent_current = ((not configuration.use_profile or st.session_state.ps_use_profile)
                       and (not configuration.use_job or st.session_state.ps_use_job))
    may_regenerate = not session.finalized and consent_current and session.matches_context(context)
    if not may_regenerate and not session.finalized:
        st.caption("Start a new session to regenerate with your current context choices.")
    one_col, set_col = st.columns(2)
    if one_col.button("Regenerate this question", disabled=not may_regenerate or not turn.can_replace):
        _regenerate(session, True, context, settings)
    if set_col.button("Regenerate unanswered set", disabled=not may_regenerate or not session.replaceable(single=False)):
        _regenerate(session, False, context, settings)

    st.download_button(
        "Download practice questions",
        data=_download(session),
        file_name="practice_questions.json", mime="application/json", on_click="ignore",
    )
    if session.finalized:
        st.caption("This session is available in Performance Analytics.")
    elif all(item.evaluation is not None or item.skipped for item in session.turns):
        session.finalize("All questions evaluated or skipped")
        st.rerun()
    elif st.button("Finalize for analytics"):
        session.finalize("User finalized practice")
        st.rerun()
    st.button("Clear practice session", on_click=_clear)


def _download(session: PracticeSession) -> str:
    return json.dumps([
        turn.question.model_dump(exclude={"reference_answer", "expected_concepts", "evaluation_criteria"})
        for turn in session.turns
    ], ensure_ascii=False, indent=2)


def render_practice_studio(settings: Callable[[], Settings]) -> None:
    st.header("Practice Studio")
    session = st.session_state.get("ps_session")
    _configuration(session, settings)
    if session is not None:
        _practice(session, settings)
