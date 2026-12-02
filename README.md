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

## Practice Studio

In **Interview Practice**, open **Practice Studio**. Set a role, category, difficulty and question count. If you have a confirmed profile or analyzed job, you can opt to send selected context to Groq. Reference answers appear after evaluation or explicit reveal. You can navigate, skip, regenerate unanswered questions, download the question list or clear the session. The existing **Generate Questions** and **Evaluate Answer** tabs remain available.

## Mock Interview

Choose **Mock Interview** in the sidebar. Configure the role, mode, preferred topics and optional timer. Enter predefined or custom skills as topics. Coaching gives feedback after each evaluation. Simulation keeps feedback hidden until the end. The interviewer adapts difficulty and coverage to evaluated answers. You can pause, resume, skip, end and download a completed transcript. The transcript may contain your submitted answers.

## Performance Analytics

Complete a Mock Interview or select **Finalize for analytics** in Practice Studio. Open **Performance Analytics** to inspect scores, coverage, rubric dimensions, gaps and a learning roadmap. Compare compatible sessions in the current Streamlit history. PDF and JSON downloads exclude submitted answers by default. Analytics and exports run locally.

## Candidate intelligence

Choose **Candidate Intelligence** in the sidebar. Enter a target job role, select an experience level and choose technical or domain skills. Browse 23 categories, search the catalog, or switch to Role suggestions for supported roles. Use **Custom skills** and **Add Skill** to add one skill or paste comma-separated or newline-separated entries. Interpersonal skills have a separate selector. Add optional background and preferences, then click **Save and confirm profile**. The profile is self-reported, stays in the current session and does not require an API key.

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

## Phase 6 local accounts and history

Guest mode is the default and stores work only for the current Streamlit session. For private local development with persistent accounts, use PowerShell:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\venv\Scripts\python.exe -m alembic upgrade head
$env:APP_AUTH_MODE = "local"
.\venv\Scripts\python.exe -m streamlit run app.py
```

Register on the sign-in page. Choose a password with 12 to 512 characters. Completed interviews and finalized Practice Studio sessions go to Interview History. Account Settings contains preferences, personal data export and account deletion. To use another database, set `DATABASE_URL` in the shell or local `.env` before running both Alembic and the app. The default is `sqlite:///.local-data/interview.sqlite3`. For PostgreSQL use a `postgresql+psycopg://` URL with credentials supplied through a secret store.

Run `python -m alembic current` to inspect the schema revision. The app never migrates or resets it on startup. See [database design](docs/DATABASE_DESIGN.md) for upgrade and rollback guidance and public deployment prerequisites.

## Phase 7 FastAPI development server

Install the current development requirements and migrate the same database used by Streamlit. Then run the API on loopback:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\venv\Scripts\python.exe -m alembic upgrade head
$env:APP_AUTH_MODE = "local"
$env:API_SECURE_COOKIE = "false"
.\venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` to explore the API. Check `/health` for process health and `/ready` for database readiness. Run the existing Streamlit entry point independently with `python -m streamlit run app.py`. The insecure cookie setting above is solely for HTTP loopback development. See [API reference](docs/API_REFERENCE.md) for the production prerequisites and consent, revision and error contracts.

## Phase 8 React frontend

Start FastAPI in one PowerShell terminal at the repository root:

```powershell
python -m pip install -r requirements-dev.txt
python -m alembic upgrade head
$env:APP_AUTH_MODE = "local"
$env:API_SECURE_COOKIE = "false"
$env:API_ALLOWED_ORIGINS = "http://127.0.0.1:5173"
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Start the frontend in a second terminal at the repository root:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --strictPort
```

Open `http://127.0.0.1:5173`. Use the same hostname for development URLs. Vite proxies `/api` to port 8000. Set `API_PROXY_TARGET` for a different development backend or `VITE_API_BASE_URL` to override the browser-visible base, including `/api/v1`. Keep Groq keys in the backend environment. The insecure cookie setting is for HTTP loopback only. Run `npm.cmd test`, `npm.cmd run typecheck`, `npm.cmd run lint`, or `npm.cmd run build` from `frontend/`. See the [frontend design and screen mapping](docs/FRONTEND_DESIGN.md).

## Phase 9 release preparation

See the [production readiness guide](docs/PRODUCTION_READINESS.md) for the rebuilt Windows environment, local startup, disposable PostgreSQL verification and release gates.

## Final sprint handoff

See the [deployment checklist](docs/PRODUCTION_READINESS.md) and [academic report handoff](docs/ACADEMIC_REPORT_HANDOFF.md). Public deployment remains pending owner approval and staging verification.
