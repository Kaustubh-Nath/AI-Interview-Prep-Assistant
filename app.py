from html import escape
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from config.settings import Settings, load_settings
from core.exceptions import InterviewError
from core.llm_client import GroqClient
from models.schemas import QuestionGenerationResponse
from database.engine import StorageError
from ui.account import binding, prepare_account, render_account_settings
from ui.analytics_state import capture_completed_sessions
from ui.interview_history import render_interview_history
from services.answer_evaluator import evaluate_answer
from services.question_generator import generate_questions
from ui.candidate_intelligence import preserve_candidate_inputs, render_candidate_intelligence
from ui.mock_interview import preserve_mock_inputs, render_mock_interview
from ui.performance_analytics import render_performance_analytics
from ui.practice_studio import preserve_practice_inputs, render_practice_studio


def app_settings() -> Settings:
    """Read optional Streamlit secrets only when an interview action runs."""
    try:
        secrets = st.secrets.to_dict()
    except StreamlitSecretNotFoundError:
        secrets = {}
    return load_settings(secrets)


generated: QuestionGenerationResponse | None = None


st.set_page_config(
    page_title="AI Interview Prep Assistant",
    page_icon="🤖",
    layout="wide"
)

with Path(__file__).with_name("style.css").open(encoding="utf-8") as css:
    st.markdown(
        f"<style>{css.read()}</style>",
        unsafe_allow_html=True
    )

try:
    account_secrets = st.secrets.to_dict()
except StreamlitSecretNotFoundError:
    account_secrets = {}
prepare_account(account_secrets)

preserve_candidate_inputs()
preserve_practice_inputs()
preserve_mock_inputs()
capture_completed_sessions()
workspaces = ["Interview Practice", "Candidate Intelligence", "Mock Interview", "Performance Analytics"]
if binding():
    workspaces.extend(["Interview History", "Account Settings"])
workspace = st.sidebar.radio("Workspace", workspaces)
if workspace in {"Interview History", "Account Settings"}:
    try:
        if workspace == "Interview History":
            render_interview_history(binding())
        else:
            render_account_settings(binding())
    except StorageError as error:
        st.error(str(error))
    st.stop()
if workspace == "Candidate Intelligence":
    try:
        render_candidate_intelligence(app_settings)
    except StorageError as error:
        st.error(str(error))
    st.stop()
if workspace == "Performance Analytics":
    try:
        render_performance_analytics()
    except StorageError as error:
        st.error(str(error))
    st.stop()
if workspace == "Mock Interview":
    render_mock_interview(app_settings)
    st.stop()

st.markdown("""
<div class="hero">

<h1>AI Interview Prep Assistant</h1>

<p class="subtitle">
AI-powered mock interviews for your dream job.
</p>

<p>
Generate personalised interview questions, practise your answers, and receive detailed AI feedback tailored to your chosen role and experience level.
</p>

<div class="hero-features">
<span>✓ Personalized Questions</span>
<span>✓ Instant AI Feedback</span>
<span>✓ Technical & HR Interviews</span>
</div>

<p class="hero-note">
Use Practice Studio for a guided session or Generate Questions for a quick question set.
</p>

</div>
""", unsafe_allow_html=True)


# st.sidebar.caption(" Built by Kaustubh Nath")

# Sidebar
st.sidebar.title("Quick question settings")

st.sidebar.markdown(
    "These settings apply to the Generate Questions tab."
)




roles = [
    "Software Engineer",
    "Data Analyst",
    "Data Scientist",
    "AI/ML Engineer",
    "Frontend Developer",
    "Backend Developer",
    "Cybersecurity Analyst",
    "Other"
]

selected_role = st.sidebar.selectbox(" Job Role", roles)

if selected_role == "Other":
    role = st.sidebar.text_input("Enter Job Role")
else:
    role = selected_role




experience = st.sidebar.selectbox(
    " Experience",
    ["Fresher", "0-2 Years", "3-5 Years", "5+ Years"]
)

interview_type = st.sidebar.selectbox(
    " Interview Type",
    ["Technical", "HR", "Mixed"]
)

difficulty = st.sidebar.selectbox(
    " Difficulty",
    ["Easy", "Medium", "Hard"]
)

generate = st.sidebar.button(" Start Interview")

studio, tab1, tab2 = st.tabs(["Practice Studio", "Generate Questions", "Evaluate Answer"])

with studio:
    render_practice_studio(app_settings)

with tab1:
    st.subheader("Interview Questions")

    if generate:
        with st.spinner("Generating Interview Questions..."):
            try:
                with GroqClient(app_settings()) as client:
                    generated = generate_questions(client, role, experience, interview_type, difficulty)
            except InterviewError as error:
                st.error(str(error))

    if generated is not None:
        questions = generated.root
        st.progress(100)
        st.success(f" {len(questions)} Interview Questions Generated Successfully")

        # Dashboard metrics
        st.markdown(
            "<h2 style='margin-top:0.4rem;'> Interview Summary</h2>",
            unsafe_allow_html=True,
        )

        col1, col2, col3, col4 = st.columns([1, 1.5, 1, 1])

        with col1:
            st.markdown(f"""
            <div class="summary-card">
                <div class="summary-title">Questions</div>
                <div class="summary-number">{len(questions)}</div>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            st.markdown(f"""
            <div class="summary-card">
                <div class="summary-title">Role</div>
                <div class="summary-text">{escape(role)}</div>
            </div>
            """, unsafe_allow_html=True)

        with col3:
            st.markdown(f"""
            <div class="summary-card">
                <div class="summary-title">Difficulty</div>
                <div class="summary-text">{difficulty}</div>
            </div>
            """, unsafe_allow_html=True)

        with col4:
            st.markdown(f"""
            <div class="summary-card">
                <div class="summary-title">Experience</div>
                <div class="summary-text">{experience}</div>
            </div>
            """, unsafe_allow_html=True)

        st.write("")
        st.write("")

        # Display questions
        for i, q in enumerate(questions, start=1):

            with st.expander(f" Question {i}"):

                st.markdown(f"###  Interview Question {i}")

                st.markdown(
                    f"""
                > **{q.question}**
                """
                )

                why_tab, answer_tab, tip_tab = st.tabs([
                    " Why",
                    " Ideal Answer",
                    " Tip"
                ])

                with why_tab:
                    with st.container(border=True):
                        st.markdown(q.why)

                with answer_tab:
                    with st.container(border=True):
                        st.markdown(q.ideal_answer)

                with tip_tab:
                    with st.container(border=True):
                        st.markdown(f"""
                        <div class="tip-card">
                            <strong> Tip</strong><br>
                            {escape(q.tip)}
                        </div>
                        """, unsafe_allow_html=True)

        st.download_button(
            label="📥 Download Questions",
            data=generated.model_dump_json(indent=4),
            file_name=f"{role.replace(' ', '_')}_{difficulty}_Interview_Questions.json",
            mime="application/json",
            on_click="ignore",
        )


with tab2:
    st.subheader("Answer Evaluation")
    question = st.text_area(
        "Interview Question",
        placeholder="Paste the interview question here..."
    )

    answer = st.text_area(
        "Your Answer",
        placeholder="Type your answer here..."
    )

    evaluate = st.button("Evaluate Answer")

    feedback = None
    if evaluate:
        with st.spinner("Evaluating your answer..."):
            try:
                with GroqClient(app_settings()) as client:
                    feedback = evaluate_answer(client, question, answer)
            except InterviewError as error:
                st.error(str(error))

    if feedback is not None:
        st.markdown("""
        <div class="evaluation-header">
            <h2> Interview Evaluation</h2>
            <p>
                Receive detailed AI-powered feedback on your response,
                including communication, confidence, strengths, weaknesses,
                and an improved answer.
            </p>
        </div>
        """, unsafe_allow_html=True)


        st.markdown(
            f"""
        <div class="score-card">
            <div class="score-title">
                 Overall Score
            </div>

        <div class="score-value">
                {feedback.score}/10
            </div>
        </div>
        """,
            unsafe_allow_html=True,
        )


        with st.container(border=True):
         st.subheader("💬 Communication")
         st.write(feedback.communication)
         st.write("")

        with st.container(border=True):
         st.subheader(" Confidence")
         st.write(feedback.confidence)
         st.write("")

        with st.container(border=True):
         st.subheader(" Strengths")
         st.success(feedback.strengths)
         st.write("")

        with st.container(border=True):
         st.subheader(" Areas for Improvement")
         st.warning(feedback.weaknesses)
         st.write("")

        with st.container(border=True):
         st.subheader(" Improved Answer")
         st.info(feedback.improved_answer)
         st.write("")

st.markdown("""
---
<div style="text-align:center; color:#8B949E; font-size:14px;">
Built by Kaustubh Nath using Streamlit • Groq
</div>
""", unsafe_allow_html=True)
