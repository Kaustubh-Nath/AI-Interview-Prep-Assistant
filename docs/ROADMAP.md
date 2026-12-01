# V2.0 roadmap

- Phase 0 documents the existing repository, operational risks and architecture.
- Phase 1 stabilizes the current question and evaluation workflows, separates application layers and adds mocked regression coverage.
- Later phases require separate authorization. Their current status and scope are recorded below.

## Historical Phase 2 scope before revision

Candidate intelligence adds manual and resume-assisted profiles, PDF and DOCX text extraction, job description analysis, deterministic matching and interview focus. Reusable candidate and job context objects are available. Community Cloud verification and any later adaptive interview work remain pending.


## Current Phase 2 scope

Manual, candidate-confirmed profiles, optional job description analysis, deterministic matching and interview focus are the supported workflows. Resume uploading, parsing and AI extraction were removed permanently from the project roadmap. CI-BUG-001 is closed through feature discontinuation. Earlier implementation and verification results remain part of the historical record.

Community Cloud verification remained pending at the end of Phase 2.


## Phase 3 Practice Studio

Guided practice adds configurable questions, optional personalization, single-question navigation, rubric-based feedback and local session management. Later phases require separate authorization. Advanced analytics and readiness scoring remain Phase 5 scope.

## Phase 4 agentic mock interview

Phase 4 adds local adaptive orchestration, one-question generation, rubric evaluation and a completed interview transcript. Advanced analytics, readiness scoring and detailed reports remain Phase 5 scope and require separate authorization.

## Phase 5 — Performance Analytics and Career Intelligence

Phase 5 implements completed-session analytics, dimension scoring, comparisons, learning recommendations and local exports. It remains the current authorized scope. See [TESTING.md](TESTING.md) for automated results and pending manual verification.

## Proposed development sequence after Phase 5

| Phase | Scope |
| --- | --- |
| 6 | Database, Authentication and Persistence |
| 7 | Backend REST API Development using FastAPI |
| 8 | Professional Frontend Development using React, TypeScript, Vite, Tailwind CSS and suitable UI libraries |
| 9 | Full-stack Integration, Security, Performance Optimization and Final Testing |
| 10 | Production Deployment and Academic Project Documentation |

Phases 6–10 are proposed future work and each requires separate authorization. Retain Streamlit for development and testing where practical. During Phases 5 and 6, keep core services reusable outside Streamlit so the future REST API can expose them without duplicating business logic.
