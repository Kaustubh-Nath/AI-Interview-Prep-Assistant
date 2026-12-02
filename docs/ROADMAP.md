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

Phase 5 implements completed-session analytics, dimension scoring, comparisons, learning recommendations and local exports. Phase 5 was checkpointed at `eff8226`. Its manual verification was owner-reported successful without individual results.

## Phase 6 — Database, Authentication and Persistence

Phase 6 adds opt-in private local accounts, SQLAlchemy and Alembic storage, user-owned history, preferences and data controls. See [DATABASE_DESIGN.md](DATABASE_DESIGN.md) and [TESTING.md](TESTING.md) for the verification boundaries.

## Phase 7 — FastAPI Backend REST API

Phase 7 adds the versioned development API and database-backed active interview state. Production identity and PostgreSQL runtime verification remain release prerequisites. [API reference](API_REFERENCE.md)

## Phase 8 — Professional React frontend

Phase 8 integrates the supplied Stitch layouts and the FastAPI development contract. Full-stack security and performance verification is future work. [Frontend design](FRONTEND_DESIGN.md)

## Phase 9 ? Full-stack integration and production readiness

Local integration, development environment repair, security and release preparation are authorized. Managed identity, real PostgreSQL runtime, and HTTPS staging verification remain release gates. See [production readiness](PRODUCTION_READINESS.md).

## Phase 10 ? Production deployment and academic documentation

Proposed future work. Start after the release gates and separate owner authorization. Retain Streamlit for development and testing where practical.

The final sprint implements the managed provider and prepares release configuration. Staging credentials, trusted PostgreSQL CA, HTTPS verification and owner sign-off remain outstanding.
