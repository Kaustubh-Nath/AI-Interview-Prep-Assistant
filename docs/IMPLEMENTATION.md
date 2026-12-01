# Implementation

## Historical Phase 2 objectives and requirements

| Requirement | Implementation |
| --- | --- |
| Candidate profile | Manual or resume-assisted, editable and confirmed before use. Stores contact-free facts with optional session-only name and original evidence. |
| Resume parsing | PDF and DOCX extraction in memory, configurable byte, page, archive and character budgets, signature checks and controlled errors. |
| Resume and job analysis | Existing Groq transport, versioned prompts, Pydantic schemas, verified source quotes and explicit provenance. |
| Matching and preparation | Deterministic skill normalization and evidence-weighted scoring, component breakdowns and ranked interview focus. |
| Reliability | Session state retains submitted results, clears stale comparisons and prevents repeated successful submissions of unchanged text. |
| Privacy | Explicit consent, contact redaction, protected criteria excluded, no app persistence and a clear-session action. |
| Compatibility | Python 3.12 and Streamlit with the existing Phase 1 interview entry point preserved. |

## Implementation files

- [app.py](../app.py) routes between interview practice and candidate intelligence. [Candidate intelligence UI](../ui/candidate_intelligence.py) owns session state and explicit submission controls.
- [settings.py](../config/settings.py) defines resume budgets. `resume_parser.py` (retired) processes uploaded bytes. [text.py](../core/text.py) normalizes text and redacts common identifiers.
- [intelligence.py](../models/intelligence.py) defines the reusable profile, evidence, job and score models. [prompts.py](../prompts.py), [validators.py](../core/validators.py), `resume_analyzer.py` (retired) and [job_analyzer.py](../services/job_analyzer.py) implement extraction and verification over the existing Groq client.
- [skill_normalizer.py](../services/skill_normalizer.py) and [skill_matcher.py](../services/skill_matcher.py) implement aliases, scoring and recommendations. Four new test files exercise Phase 2. No files were removed in this phase.

## Libraries

PyMuPDF reads PDF pages and distinguishes encrypted, damaged and image-only inputs. python-docx reads Word paragraphs and tables. Python’s zipfile module checks the DOCX container before parsing. Pydantic validates the shared data contracts, Groq provides the existing text-analysis API, Streamlit provides session state and pytest runs synthetic fixtures and mocked integrations.

## Historical hybrid resume implementation

- `services/resume_source.py` indexes source slices and constructs overlapping request sections. `models/resume_references.py` defines the strict wire schema.
- `services/resume_analyzer.py` validates references and reconstructs primary and supporting evidence in Python. `models/intelligence.py` retains supplementary evidence without changing the job claim schema.
- `prompts.py` asks Groq to classify references. `core/validators.py` verifies reconstructed primary and supporting quotes. The candidate workspace displays both and requires profile confirmation before matching.
- The source index and API payloads exist in memory only. No new libraries were added.

## Revised Phase 2 implementation

The manual editor collects a required target role, experience level and technical skills. Optional fields cover education, interpersonal skills, employment and internships, projects and technologies, certifications, achievements, target company and preferred interview topics. Repeatable education, employment, project and certification inputs support add and remove actions. Confirmed gaps and scoped experience remain separate assessment inputs.

The existing Pydantic candidate model validates the profile and uses controlled skill aliases. Project technologies remain contextual. They do not automatically establish a separately declared skill. Candidate records carry confirmation provenance without supporting quote fields. Job requirements retain their distinct source quotes and validation.

Removed the upload, parser, classification, source-index and reconstruction paths, along with their UI, parser configuration, provider options and tests. PyMuPDF and python-docx were removed from runtime requirements. Development requirements continue to include the runtime requirements and testing tools.

## Phase 3 requirements and implementation

| Area | Implementation |
| --- | --- |
| Configuration | Role, experience, optional company and topic, six categories, three difficulties and one to eight questions, five by default. Profile defaults update untouched fields. |
| Generation | Extend the shared question service using only selected settings and opt-in confirmed profile or validated job context. Use a bounded response retry and stable local question IDs. |
| Practice | Display one question, retain drafts and feedback, navigate or skip, and unlock reference answers on explicit reveal or successful evaluation. |
| Evaluation | Reuse the shared Groq client and validate score, strengths, weaknesses, missing concepts, factual corrections, clarity, recommendations and sample answer. |
| Session safety | Preserve work after failed requests. Require an explicit start to apply edited settings. Replace only unanswered questions. Clear all studio keys on request. |
| Privacy | Disclose external transfer, bound fields, redact common contact details, exclude raw job text and applicant organization names, and prevent reuse of changed or deselected context. |

`models/practice.py` defines validated contracts. `services/practice_session.py` handles state transitions and opt-in context. `ui/practice_studio.py` handles Streamlit actions. The existing services and centralized prompts contain the generation and evaluation paths. No dependencies were added.

## Phase 3.1 — Expanded Skill Catalog and Custom Skill Management

`config/skill_catalog.py` defines 217 suggestions across 23 technical, business and interpersonal categories and mappings for 15 common roles. `services/skill_selection.py` filters suggestions, parses single or bulk custom input and merges selections using the existing controlled aliases. The Candidate Intelligence editor uses native searchable multiselects, keeps selected skills visible across filters and separates technical/domain entries from interpersonal entries. Clearing all selections requires confirmation and affects the profile draft until it is saved.

Custom and catalog skills use the same candidate model and save path. Matching and compatibility continue to use the shared normalization key. The Studio prioritizes a selected preferred skill within its bounded, opt-in profile context, including custom skills.

## Phase 4 mock interview implementation

`models/mock_interview.py` defines configuration, turns, decisions and state. `services/interview_policy.py` chooses deterministic strategies. `services/mock_interview_session.py` enforces transitions, active time, idempotent submissions, retries and export. `ui/mock_interview.py` renders the conversational workspace. Existing prompt and generation/evaluation services accept the mock-specific strategy and rubric extensions.

Configuration supports six categories, three difficulty levels, two modes, three to fifteen questions, a default of ten, untimed or five duration presets, up to eight free-text preferred topics and optional confirmed profile/job context. The report shows actual question, skipped and evaluated counts, assessed topics, individual feedback, average over evaluated answers, difficulty changes and deterministic decisions. No dependencies were added.

## Phase 5 analytics implementation

- `config/rubrics.py` and `models/assessment.py` define weights, metadata and deterministic dimension scoring. Existing Practice and Mock evaluators use a single dimension-response request with bounded repair.
- `models/analytics.py` and `services/analytics_history.py` validate and archive completed Mock and finalized Practice sessions. Active simulations are not captured.
- `analytics/metrics.py` and `analytics/insights.py` provide local metrics, sample-aware observations, comparisons and learning recommendations.
- `ui/performance_analytics.py` renders overview cards, Plotly charts, rubric breakdowns, filters and exports. `services/report_generator.py` renders ReportLab PDFs with paginated tables and an optional flowing appendix.
- NumPy and Pandas are direct dependencies for variability and table/chart data. Plotly and ReportLab supply visualizations and PDFs. These paths do not require an API key.

## Phase 6 implementation

`database/engine.py` configures portable SQLAlchemy transactions and migration checks. `database/models.py` and `database/repository.py` define constraints and scoped persistence. `auth/service.py` manages identity, passwords and sessions. `services/persistence_service.py` composes authentication, domain validation, analytics and exports. `ui/account.py`, `ui/analytics_state.py` and `ui/interview_history.py` adapt them for Streamlit. Alembic revisions are reviewed source files. Historical evaluations use their stored rubric version and preserve legacy overall-only evaluations.

## Phase 7 implementation

FastAPI composition lives in `api/main.py`. Cookie, CORS and body checks use `api/security.py` and `api/dependencies.py`. `api/records.py` and `api/interviews.py` expose existing services. `api/contracts.py` defines public projections, including a separate Simulation response. `services/active_interviews.py` handles operation reservations, state restoration, consent and atomic archiving. The `phase7_0001` Alembic revision adds the active interview table and leaves the Phase 6 migration intact.

## Phase 8 implementation

The `frontend/` application uses React, strict TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Lucide, Recharts, React Hook Form and Zod. Shared controls live in `src/ui.tsx`. The API client and types live in `src/api.ts`. Profile, settings, job, interview and reporting modules hold their own presentation state. Charts load separately. The frontend consumes one additive backend turn position field for sparse Practice lists.
