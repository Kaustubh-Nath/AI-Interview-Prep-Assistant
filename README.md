# 🤖 AI Interview Prep Assistant

An AI-powered interview preparation platform built with **Python**, **Streamlit**, and **Groq GPT-OSS 120B**.

## 🌐 Live Application

The project is deployed and live on Streamlit:  
👉**[Launch AI Interview Prep Assistant](https://ai-interview-prep-assistant-maayzc5gorqnxwpndtiksx.streamlit.app/)**


## 📌 Overview

AI Interview Prep Assistant is an AI-powered mock interview platform that generates role-specific interview questions and evaluates user responses using a configurable Groq model. The default is GPT-OSS 120B.

It helps students and job seekers prepare for technical and HR interviews with instant AI-generated feedback.


## Features

- 🎯 AI-generated interview questions
- 💼 Role-specific interview preparation
- 📊 Difficulty selection
- 📝 AI answer evaluation
- 💡 Interview tips
- 📥 Download generated questions
- ⚡ Powered by Groq API


## Tech Stack

- Python
- Streamlit
- Groq API
- GPT-OSS 120B
- Pydantic
- python-dotenv


## Run locally

Use Python 3.12. From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Set `GROQ_API_KEY` in `.env` before running an interview. If a local `.env` already exists, update it instead of copying the example. On macOS or Linux, use `.venv/bin/python` and `cp` for the equivalent commands.

Configuration precedence is root-level Streamlit secrets, process environment, then local `.env`. The optional settings are `GROQ_MODEL` (default `openai/gpt-oss-120b`), `GROQ_TIMEOUT_SECONDS` (default 20), and `GROQ_MAX_ATTEMPTS` (default 3 total attempts). The model must support Groq chat completions. [Groq model documentation](https://console.groq.com/docs/models)

## Streamlit Community Cloud

Choose `app.py` as the entry point and Python 3.12 in the deployment settings. Supply the API key as a root-level TOML secret and add the optional settings if needed. [Streamlit secrets documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)

```toml
GROQ_API_KEY = ""
GROQ_MODEL = "openai/gpt-oss-120b"
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite mocks Groq and uses synthetic answers. For optional live verification, run the app with your own key and use synthetic content in both interview tabs. Live requests go to Groq and may count toward your usage limits.

See [architecture](docs/ARCHITECTURE.md), [roadmap](docs/ROADMAP.md) and [changelog](docs/CHANGELOG.md).

## Candidate intelligence

Choose **Candidate Intelligence** in the sidebar. Enter a target job role, select an experience level and choose or type technical skills. Add optional background and preferences, then click **Save and confirm profile**. The profile is self-reported, stays in the current session and does not require an API key.

A job description is optional. To compare one, open **Job Analysis**, review and approve the posting for transmission, then calculate compatibility. Assessment coverage shows the share of applicable criteria that could be assessed. Missing profile details remain unknown. Use **Interview Practice** in the sidebar with or without a profile or job description. See [the scoring algorithm](docs/ALGORITHMS.md).

Use **Clear candidate and job session** to remove the profile and job analysis from your session. Clearing does not retract a job description already sent to Groq.

## Screenshots

### 🏠 Home
![Home](images/Home.png)

### 📋 Generated Questions
![Questions](images/Questions.png)

### 📝 Evaluation
![Evaluation](images/Evaluation.png)

### ✨ Improvements & Evaluation
![Improvements](images/Improvementsand%20Evaluation.png)



## Future Improvements

- PDF export
- Voice-based mock interview
- Interview history
- User authentication
- Performance analytics


## Author
Kaustubh Nath
