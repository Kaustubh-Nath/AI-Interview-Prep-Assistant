# Repository guidance

- Inspect the current working tree and preserve user changes. Implement only the authorized phase. Obtain explicit approval before committing, pushing, merging or deploying.
- Candidate profiles are manual, candidate-confirmed and validated locally. Job description analysis is optional. Resume uploading, parsing and extraction are out of scope.
- Keep model calls in the centralized Groq client. Validate structured responses with Pydantic, retain job source quote checks and mock external calls in tests. Keep secrets and candidate or job content out of logs.
- Run the requested regression suite and report actual results. Distinguish mocked verification, user-confirmed live results and pending checks.
- Maintain the academic record under `docs/`. Record requirements, implementation, architecture and data flow, algorithms, decisions, actual tests, problems and solutions, limitations, privacy and the changelog. Preserve historical entries when scope changes.

## Authorized phase and future architecture

- The current authorization covers the final Phase 9 and 10 sprint through staging preparation. Public release and main-branch merge require owner approval. [docs/ROADMAP.md](docs/ROADMAP.md) records the production release gates and proposed Phase 10 work. Start each later phase only after separate authorization.
- Keep evaluation, analytics, reporting, candidate management and interview orchestration independent of Streamlit widgets and session state where practical. Use explicit inputs and validated outputs so Streamlit and the FastAPI adapter can call the same services.
- Retain Streamlit as a development and testing interface where practical. The frontend uses React, TypeScript, Vite and Tailwind CSS, with the UI libraries recorded in the frontend design documentation.
- Keep Groq credentials in server-side configuration. The frontend calls authenticated application endpoints and must never receive Groq credentials. Frontend scaffolding and dependencies belong to Phase 8.
