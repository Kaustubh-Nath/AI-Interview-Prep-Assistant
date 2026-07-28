import streamlit as st
from gemini_helper import generate_response
from prompts import interview_prompt, evaluate_prompt
import json
questions = []

st.set_page_config(
    page_title="AI Interview Prep Assistant",
    page_icon="🤖",
    layout="wide"
)

with open("style.css") as css:
    st.markdown(
        f"<style>{css.read()}</style>",
        unsafe_allow_html=True
    )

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
Select your interview settings in the sidebar and click
<strong>🚀 Start Interview</strong> to begin.
</p>

</div>
""", unsafe_allow_html=True)


st.sidebar.caption("🚀 Built by Kaustubh Nath")

# Sidebar
st.sidebar.title("⚙️ Interview Settings")

st.sidebar.markdown(
    "Generate personalized interview questions and receive AI-powered feedback."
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

selected_role = st.sidebar.selectbox("💼 Job Role", roles)

if selected_role == "Other":
    role = st.sidebar.text_input("Enter Job Role")
else:
    role = selected_role




experience = st.sidebar.selectbox(
    "📈 Experience",
    ["Fresher", "0-2 Years", "3-5 Years", "5+ Years"]
)

interview_type = st.sidebar.selectbox(
    "🎯 Interview Type",
    ["Technical", "HR", "Mixed"]
)

difficulty = st.sidebar.selectbox(
    "⚡ Difficulty",
    ["Easy", "Medium", "Hard"]
)

generate = st.sidebar.button("🚀 Start Interview")

tab1, tab2 = st.tabs(["📋 Generate Questions", "📝 Evaluate Answer"])

with tab1:
    st.subheader("Interview Questions")

    if generate:

      with st.spinner("Generating Interview Questions..."):

        prompt = interview_prompt(
            role,
            experience,
            interview_type,
            difficulty
        )

        response = generate_response(prompt)

        # Remove markdown code blocks if AI returns them
        response = response.replace("```json", "")
        response = response.replace("```", "")
        response = response.strip()

        # Convert JSON string to Python list
        try:
             questions = json.loads(response)
            

        except json.JSONDecodeError:
            st.error("The AI returned an invalid response.")
            st.code(response)
            st.stop()


        if generate:   
            st.progress(100)
            st.success(f"✅ {len(questions)} Interview Questions Generated Successfully")

            # Dashboard metrics
            st.markdown(
                "<h2 style='margin-top:0.4rem;'>📊 Interview Summary</h2>",
                  unsafe_allow_html=True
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
                    <div class="summary-text">{role}</div>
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

                with st.expander(f"🎯 Question {i}"):

                    st.markdown(f"### ❓ Interview Question {i}")

                    st.markdown(
                        f"""
                    > **{q['question']}**
                    """
                    )

                    why_tab, answer_tab, tip_tab = st.tabs([
                        "🧠 Why",
                        "✅ Ideal Answer",
                        "💡 Tip"
                    ])

                    with why_tab:
                         with st.container(border=True):
                            st.markdown(q["why"])

                    with answer_tab:
                        with st.container(border=True):
                            st.markdown(q["ideal_answer"])

                    with tip_tab:
                        with st.container(border=True):
                            st.markdown(f"""
                            <div class="tip-card">
                                <strong>💡 Tip</strong><br>
                                {q["tip"]}
                            </div>
                            """, unsafe_allow_html=True)
                       

    if questions:
        
        st.download_button(
        label="📥 Download Questions",
        data=json.dumps(questions, indent=4),
        file_name = f"{role.replace(' ', '_')}_{difficulty}_Interview_Questions.json",
        mime="application/json"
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

    if evaluate:

        with st.spinner("Evaluating your answer..."):
        
             prompt = evaluate_prompt(question, answer)

             feedback = generate_response(prompt)

             feedback = feedback.replace("```json", "")
             feedback = feedback.replace("```", "")
             feedback = feedback.strip()

             feedback = json.loads(feedback)

        st.markdown("""
        <div class="evaluation-header">
            <h2>📝 Interview Evaluation</h2>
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
                ⭐ Overall Score
            </div>

        <div class="score-value">
                {feedback['score']}/10
            </div>
        </div>
        """,
            unsafe_allow_html=True,
        )


        with st.container(border=True):
         st.subheader("💬 Communication")
         st.write(feedback["communication"])
         st.write("")

        with st.container(border=True):
         st.subheader("💪 Confidence")
         st.write(feedback["confidence"])
         st.write("")

        with st.container(border=True):
         st.subheader("✅ Strengths")
         st.success(feedback["strengths"])
         st.write("")

        with st.container(border=True):
         st.subheader("⚠️ Areas for Improvement")
         st.warning(feedback["weaknesses"])
         st.write("")

        with st.container(border=True):
         st.subheader("✨ Improved Answer")
         st.info(feedback["improved_answer"])
         st.write("")

st.markdown("""
---
<div style="text-align:center; color:#8B949E; font-size:14px;">
Built by Kaustubh Nath using Streamlit • Groq • Llama 3.3 70B
</div>
""", unsafe_allow_html=True)