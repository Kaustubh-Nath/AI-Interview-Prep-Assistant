# Repository guidance

- Inspect the current working tree and preserve user changes. Implement only the authorized phase. Obtain explicit approval before committing, pushing, merging or deploying.
- Candidate profiles are manual, candidate-confirmed and validated locally. Job description analysis is optional. Resume uploading, parsing and extraction are out of scope.
- Keep model calls in the centralized Groq client. Validate structured responses with Pydantic, retain job source quote checks and mock external calls in tests. Keep secrets and candidate or job content out of logs.
- Run the requested regression suite and report actual results. Distinguish mocked verification, user-confirmed live results and pending checks.
- Maintain the academic record under `docs/`. Record requirements, implementation, architecture and data flow, algorithms, decisions, actual tests, problems and solutions, limitations, privacy and the changelog. Preserve historical entries when scope changes.

## Authorized phase and future architecture

- The current authorization covers Phase 5. The revised sequence in [docs/ROADMAP.md](docs/ROADMAP.md) records proposed work for Phases 6 through 10. Start each later phase only after separate authorization.
- In Phase 5 and, once authorized, Phase 6, keep evaluation, analytics, reporting, candidate management and interview orchestration independent of Streamlit widgets and session state where practical. Use explicit inputs and validated outputs so Streamlit and a later FastAPI adapter can call the same services.
- Retain Streamlit as a development and testing interface where practical. The proposed production frontend uses React, TypeScript, Vite and Tailwind CSS, with UI libraries selected in Phase 8.
- Keep Groq credentials in server-side configuration. The future frontend may call authenticated application endpoints and must never receive Groq credentials. API implementation, frontend scaffolding and frontend dependency installation belong to their respective later phases.
