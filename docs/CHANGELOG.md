# Changelog

## V2.0 Phase 1

- Preserved Streamlit question generation, JSON download and answer evaluation.
- Split configuration, transport, prompt construction, services and structured response validation.
- Kept `openai/gpt-oss-120b` as the default from the pre-phase working tree. The earlier migration replaced Groq's retired Llama model for affected account tiers.
- Added controlled provider errors, sanitized logs, request timeouts and bounded retries.
- Added pytest unit tests and mocked Streamlit workflow coverage.
- Added local and Community Cloud configuration instructions.

### Verification

The Windows run used portable CPython 3.12.10 and pytest 9.2.0. The suite passed all 55 tests in 2.78 seconds with a workspace-local pytest temporary directory and third-party plugin autoload disabled. An earlier attempt was blocked by the machine’s default temporary directory permissions. The suite includes mocked Groq SDK and HTTP calls. Live Groq access and a Community Cloud deployment were not exercised.

## V2.0 Phase 2

- Added candidate intelligence with manually confirmed profiles and editable resume drafts.
- Added bounded PDF and DOCX extraction, job analysis, quote verification and privacy controls.
- Added explainable compatibility and evidence coverage, component scores, aliases and personalized preparation topics.
- Added session-state lifecycle, stale comparison invalidation and duplicate analysis suppression.
- Added academic documentation and synthetic test coverage.
- Recorded Phase 1 live verification as user-confirmed. Community Cloud verification remains pending.

Phase 2 verification passed 99 automated tests. The original 55 Phase 1 tests also passed independently. Phase 2 live Groq and Community Cloud checks remain pending.

## Phase 2 follow-up — resume robustness

- Added resume-only strict structured output, a larger completion budget and bounded overlapping sections.
- Added a single regeneration from reviewed source text, complete-result validation and source-evidence verification.
- Added actionable stage errors, sanitized diagnostics and a PDF preview reminder about layout order.
- Added synthetic regression coverage for candidate seniority, multi-page and tabular files, numerical metrics, malformed and incomplete responses, evidence errors and SDK request serialization.

## Phase 2 follow-up — live schema diagnostics

- Added field-level diagnostics for local resume validation, including the configured model and completion finish reason.
- Labeled the existing documented-label rule with a specific validation error code. Required fields, evidence checks, prompts and request budgets are unchanged.
- Added synthetic reproductions for length, evidence relationship, null and extra-field violations and a provider-schema comparison test.

## Phase 2 follow-up — documented-label repair

- Confirmed a live local validation failure with seven employment, project and achievement label mismatches, and three remaining employment mismatches after regeneration.
- Added verbatim-source examples for role, employer, project, achievement, certification and technical skill labels.
- Added field-specific sanitized feedback to the same single regeneration. Schema, evidence verification and privacy rules remain in force.
- Added synthetic recovery, persistent-failure, normalization and fabricated-evidence regressions. Live retest of the original resume is pending.

## Phase 2 follow-up — hybrid deterministic resume extraction

- Replaced generated documented labels and quotes with semantic classification by validated source identifiers.
- Added deterministic passage indexing, evidence reconstruction, supporting excerpts and overlap deduplication.
- Preserved one bounded regeneration, candidate confirmation and the existing job matching workflow.
- Updated synthetic regression fixtures and academic documentation. Live retest of the original complex resume remains pending.

## V2.0 Phase 2 scope revision

- Removed resume upload, parsing, AI extraction, source indexing, reconstruction and associated configuration and diagnostics.
- Removed PyMuPDF and python-docx from runtime requirements.
- Added a local manual profile with editable skills, typed background entries and candidate confirmation.
- Retained optional job analysis, deterministic scoring and Interview Practice. Labels now distinguish assessment coverage from independently verified evidence.
- Closed CI-BUG-001 through feature discontinuation and retained the historical record and previous test results.

## Phase 3 Intelligent Practice Studio

- Added configurable guided sessions and optional personalization from confirmed profile and analyzed job inputs.
- Added structured questions and evaluation, draft retention, navigation, skipping, reference reveal and question-only JSON export.
- Added deterministic duplicate checks, bounded response recovery, context-aware regeneration and local session clearing.
- Preserved the quick question generator, standalone evaluator and revised Phase 2 candidate workspace. Recorded Phase 2 manual verification as user-confirmed.

## Phase 3.1 Expanded Skill Catalog and Custom Skill Management

- Added 217 predefined skills across 23 categories, plus local suggestions for 15 roles.
- Added search and filtering, selected counts, confirmation before clearing, and custom single or bulk entry.
- Retained confirmed-profile matching and Studio safeguards. Prioritized a preferred confirmed skill in the Studio personalization payload.

## Phase 4 adaptive agentic mock interview

- Added a conversational Mock Interview workspace, Coaching and Simulation modes, deterministic adaptive questions and local timed sessions.
- Added guarded retries, pause/resume, context withdrawal protection and completed-session JSON export.
- Preserved the earlier workspaces and arbitrary custom skill topics. No dependencies were added.

## Phase 5 performance analytics and career intelligence

- Added five weighted rubric definitions and deterministic dimension scoring for Practice and Mock turns.
- Added local history, analytics, comparison, preparation indicators, skill findings and a prioritized learning roadmap.
- Added PDF and JSON exports with opt-in submitted answers.
- Recorded partial Phase 4 manual verification separately from automated tests.

## Roadmap revision

- Documented the proposed FastAPI and React architecture and the revised sequence through Phase 10.
- Added guidance on service boundaries, Streamlit's development role and server-side Groq credentials. This revision changes documentation only.

## Phase 6 — Database, Authentication and Persistence

- Added an Alembic-managed, owner-scoped relational database and private local account mode.
- Persisted confirmed profiles, selected jobs, finalized interviews, evaluations, roadmap progress and preferences.
- Added historical analytics, report downloads, personal data export and confirmed deletion.
- Kept guest workflows available. The production identity provider and public deployment remain future work.

## Phase 7 — FastAPI backend

- Added a versioned API for accounts, profiles, skills, jobs, active interviews, history, analytics, roadmaps and reports.
- Added owner-scoped active-state restoration, mutation revisions, operation reservations and atomic archival.
- Added browser request protections, AI quotas and dedicated active Simulation projections.
- Added the API reference and preserved independent Streamlit execution.

## Phase 8 — React frontend integration

- Added an authenticated React frontend matching the supplied Stitch design system.
- Connected accounts, candidate profiles, skills, job intelligence, practice, adaptive mock interviews, assessment analytics, history, report downloads and learning roadmaps.
- Added frontend tests, screenshot references, and a screen-to-API map. A new additive question position in active responses supports sparse Practice navigation.

## Phase 9 ? Local production-readiness work

- Verified a replacement Windows Python environment and local browser integration with synthetic accounts.
- Added API response security headers, loopback-only insecure-cookie configuration, and a production startup guard pending managed identity.
- Applied targeted dependency security fixes and prepared an opt-in disposable PostgreSQL test and release guide.

## Final sprint ? Managed identity and release preparation

- Added Supabase Auth, encrypted provider-session storage, verified owner mapping and email lifecycle screens.
- Added private PostgreSQL schema configuration, managed startup checks, and controlled release templates for Render and Vercel.
- Added a focused provider-mock lifecycle regression and the academic report handoff.

## V2.0 Phase 9-10 staging preparation - 2026-12-02

- Enforced Groq configuration validation on production startup and added a regression for a missing key.
- Recorded live Supabase configuration and disposable PostgreSQL TLS checks, local regression results and the staged Render/Vercel setup.
