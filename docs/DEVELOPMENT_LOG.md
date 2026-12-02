# Development log

## Phase 0

Inspected the existing Streamlit and Groq flows and recorded the baseline in [AUDIT.md](AUDIT.md).

## Phase 1

Separated configuration, Groq transport, validation and interview services. The automated suite passed 55 tests on Python 3.12.10. The user subsequently confirmed all seven manual checks, including live question generation and live answer evaluation. Streamlit Community Cloud verification remains pending.

## Phase 2

Added session-only candidate profiles, document extraction, grounded Groq analysis, interpretable matching and interview focus. Preserved the Phase 1 entry point and working-tree changes. The repository and its visible parent directories had no AGENTS.md. Applied the academic documentation requirements supplied in the phase authorization.

The first full run had 94 passing tests and two failures. Stable deduplication now preserves the first confirmed spelling. The Streamlit test allows 15 seconds for a cold rendering run. See [TESTING.md](TESTING.md) for final results.

## Phase 2 follow-up — resume robustness

The user reported 99 passing local tests, successful PDF text extraction and successful live analysis of a short synthetic Data Analyst resume. A complex professional resume reached the generic invalid-response message. Code review located that message in the Pydantic catch, where JSON syntax and response schema errors were indistinguishable. Synthetic cases reproduced both validation paths, provider length cutoffs and layout-sensitive source evidence failures. The original live response was unavailable and its exact cause could not be isolated.

Added strict output configuration for the default model, overlap-based analysis, one regeneration per submission and privacy-safe stage diagnostics. The venv launcher failed in the initial restricted execution. The requested venv command subsequently ran in the approved local environment. See [TESTING.md](TESTING.md) for the final result.

## Phase 2 live schema diagnostics follow-up

The user reported a second live failure on a complex resume after the 123-test robustness run. Tracing the exact UI message identified the local schema-validation branch. The earlier diagnostics did not preserve the specific field, so diagnostic metadata was added before asking the user to repeat the live check. No resume or provider payload is logged or retained for diagnosis.

## Phase 2 targeted documented-label fix

User-assisted live logs narrowed the complex resume failure to `documented_label_not_in_quote`. Section 1 had seven failures across employment, projects and achievements. Three employment failures persisted after regeneration. The configured GPT-OSS 120B completion ended with `stop`. No raw labels or quotes were supplied.

Revised the resume prompt with six fictional correct/incorrect examples and separated validation feedback from report data. The one allowed regeneration receives only schema-owned paths, error codes and constraints in addition to the reviewed section. Synthetic tests reproduce the seven and three error counts. The original resume still requires live retesting.

## Phase 2 hybrid extraction

The user reported that the 139-test targeted prompt fix still failed live. Section 1 of 2 from GPT-OSS 120B ended with `stop`. Six `documented_label_not_in_quote` errors occurred at employment index 2 and achievement indices 0, 3, 4, 5 and 6. Regeneration left employment indices 2, 6 and 7. The provider could return schema-conforming strings while violating the local evidence relationship.

Switched the resume path to deterministic retrieval with semantic classification by source ID. Continued chronology and testing are recorded in [TESTING.md](TESTING.md). Live retesting is pending.

## Phase 2 scope revision

The owner discontinued uploading, parsing and AI extraction after repeated live failures and the cost of maintaining the document pipeline. CI-BUG-001 is closed through feature discontinuation. The previous parser and hybrid tests are historical records. The project did not establish a successful live technical fix for the original resume.

Replaced resume-assisted entry with a manual profile, retained optional job description analysis and removed the document-only dependencies. The narrower flow creates a profile without network calls, requires candidate confirmation and leaves Phase 3 for separate authorization.

## Phase 3 Practice Studio

The user confirmed Phase 2 manual verification after the scope revision and 92-test run. CI-BUG-001 remains closed through feature discontinuation.

Added guided practice, opt-in personalization, structured feedback, navigation and bounded regeneration alongside the quick question and standalone evaluation tabs. Added mocked regressions for the phase. The first combined run passed 117 tests. A subsequent privacy refinement replaced stored personalization payloads with a fingerprint and added tests for cleared job context and question-only export. See [TESTING.md](TESTING.md) for final results.

## Phase 3.1 — Expanded Skill Catalog and Custom Skill Management

Expanded the existing native selector with a categorized catalog, search, local role suggestions, removable selections, confirmed clearing and custom bulk entry. Preserved manual profile confirmation and the Phase 3 opt-in personalization budget. See TESTING.md for executed regression results.

## Phase 4 mock interview

The recorded Phase 3.1 implementation run passed 130 tests in 10.61 seconds. The Phase 4 entry rerun passed 130 in 9.27 seconds before application changes. Added a session-based conversational mock interviewer with deterministic strategy, shared model services and structured completion export. See TESTING.md for final verification.

## Phase 5 performance analytics

The user reported 12 of 16 Phase 4 manual checks complete. Four remain pending. The pre-change regression rerun passed 158 tests in 21.65 seconds. Added rubric-based evaluation, completed-session analytics, comparisons, learning roadmaps and privacy-aware reports. Phase 5 verification is recorded separately in TESTING.md.

## Project roadmap revision

The owner approved planning for a dedicated professional frontend before deployment. The revised sequence places persistence in Phase 6, FastAPI in Phase 7, frontend development in Phase 8, integration and hardening in Phase 9, and deployment and final academic documentation in Phase 10. Phase 5 remains the authorized implementation scope. This was a documentation revision. Earlier implementation and verification records still describe their original work.

## Phase 6 — Database, Authentication and Persistence

Implementation began from `v2-development` tracking `origin/v2-development`, with local refs at the successfully pushed Phase 5 checkpoint `eff8226`. The owner reported that Phase 5 worked during manual verification. Individual Phase 5 checks were not separately confirmed. Phase 4 remains at 12 of 16 explicitly marked checks.

Added SQLite/PostgreSQL engine configuration, an initial Alembic revision, private local authentication, owner-scoped data services, persistent history and user data controls. Streamlit remains the development interface. FastAPI and React are proposed work.

## Phase 7 — FastAPI backend

The branch was `v2-development` tracking `origin/v2-development`; the pre-change suite passed 213 tests. Added versioned API endpoints, development cookie authentication, an active-session migration and isolated SQLite API tests. Kept Streamlit as a development interface. See [TESTING.md](TESTING.md) for the verification boundary.

## Phase 8 — Stitch frontend

Retained the supplied HTML and PNG references under `stitch-export/`. Rebuilt their layout patterns with reusable React features and replaced synthetic scores, outdated resume workflows and unsupported controls with API-backed screens. Chromium verified local account and profile workflows, and representative screenshots were inspected.


## Phase 8.1 — Targeted cleanup and synchronization

Preserved the Phase 6 checkpoint and the Phase 7 and 8 implementation. Verified the local recovery archive at `.phase1-tools/phase8.1-recovery.zip` before deleting files. The original Stitch export remains local for visual acceptance.

| Item | Reason for removal | Safety evidence | Replacement |
| --- | --- | --- | --- |
| Tracked root terminal capture beginning with `ume analysis with manual candidate profiles` | Accidental terminal output | ANSI escape sequences, no code definitions or references, archived before removal | Git history and the recovery archive |
| Pytest scratch directories, Python caches and `frontend/dist/` | Regenerable verification outputs | Explicit workspace paths and test-only SQLite fixtures. Standalone local databases and runtimes were retained. | Pytest and the Vite build |
| Old PDF QA renderings and helper scripts, scope snapshots and trial FastAPI install directories | Superseded local QA artifacts | No project references. The Python fallback runner, its installed dependencies and wheels were retained. | Reproducible tests and the academic verification record |

Windows denied access to ten ignored scratch directories. npm also left some locked native-package staging copies during tool restoration. The review found no active resume module or confirmed redundant runtime module to remove. No dependency manifest or lockfile changed.

Verification passed with 15 targeted API tests, all 228 backend tests, all 11 frontend tests, TypeScript, ESLint and the production build. The backend used the existing Python 3.12.10 fallback. Git ignore rules now cover the legacy double-dot temporary directory and the original local Stitch export. Credential-pattern checks and the staged path review reported no matches requiring remediation.


## Phase 8.2 — Targeted code and performance optimization

| Item | Reason | Safety evidence | Replacement |
| --- | --- | --- | --- |
| Unused `datetime` import in local authentication | No code references the symbol. | AST scan and authentication regressions passed. | Existing `timedelta` import remains. |
| Direct NumPy dependency and second mean calculation | Analytics used NumPy only for population standard deviation and computed the mean twice. | Repository-wide import search and an exact fractional-score regression confirmed the use and result. | Standard-library `statistics.pstdev` and reuse of the calculated mean. NumPy remains transitive through the data stack. |
| Separate answer and evaluation read queries | Each relationship is scalar by database constraint. | Query-count and owner-scoped round-trip assertions verified legacy, rubric-backed, skipped and failed rows. | Joined scalar reads within batched question and dimension collection loads. |
| Eager authentication and workspace imports | The landing page loaded authentication form and workspace code before navigation. | All frontend regressions passed with the existing routes and controls. | Lazy route chunks, a shared feedback component and one shared brand component. |

The AST scan covered API, authentication, core, configuration, database, models, services, analytics and Streamlit imports. Existing ESLint covered frontend imports and local bindings. Retained `app.py`, `prompts.py` and root `style.css` because Streamlit and services use them. The README uses the images directory. The local tools contain the working Python fallback and recovery archive, and the Stitch export remains available for visual acceptance. Found no active resume upload code. Compatibility wrappers with unresolved dynamic or external callers were retained.

| Measurement | Before | After |
| --- | ---: | ---: |
| Runtime source files and lines, excluding tests, tooling and generated assets | 77 / 12,065 | 79 / 12,114 |
| Direct Python runtime dependencies | 14 | 13 |
| Initial production JavaScript, raw / gzip | 482.47 / 148.73 kB | 312.18 / 99.25 kB |
| All production JavaScript chunks, raw / gzip | 939.32 / 279.33 kB | 941.91 / 287.01 kB |
| SQLite repository detail queries / median elapsed | 5 / 2.86 ms | 3 / 2.35 ms |
| SQLite repository history queries / median elapsed | 6 / 38.38 ms | 4 / 19.42 ms |

Bundle sizes use Vite's reported output, with totals summed across rounded chunks. SQLite measurements used 20 synthetic sessions with five evaluated questions each, three warmups and ten measured calls. The timing figures describe the local sample only. Repository counts exclude authentication. The existing persistence regression checks the authenticated path separately. Coverage, score formulas, authorization and Simulation visibility remain covered by the existing suites.

Verification passed with 43 targeted backend tests, all 228 backend tests in 33.96 seconds, all 11 frontend tests, strict TypeScript, ESLint and the production build. PostgreSQL and live Groq were outside these measurements. The original charts chunk still loads separately at 130.60 kB gzip.


### Phase 8.2 — Final directory review

| Item | Reason |
| --- | --- |
| Obsolete offline PostgreSQL DDL export | Alembic can regenerate it from the preserved migrations. |
| Standalone pip bootstrap script | The existing Python 3.12 fallback can already run pip. |
| Vite build and caches, Python bytecode caches, and the final pytest scratch directory | Regenerable outputs removed after final verification. |

The root Streamlit stylesheet, README screenshots, frontend hero asset, app entry point and shared prompts each have live references. No source directories or assets were relocated. Kept local databases, environments, verification tools, recovery archives and the original Stitch export. Archive the Stitch originals outside the repository once visual acceptance is complete. Windows denied removal of twelve older ignored pytest scratch directories and four ignored npm staging directories. The active installed packages and test environment were preserved.

Final verification passed with 228 backend tests in 33.20 seconds, 11 frontend tests, TypeScript, ESLint and the Vite production build. The backend used the existing Python 3.12 fallback and a disposable system temporary directory.

## Phase 9 ? Local integration and release gates

The legacy Windows launcher points at an absent per-user Python installation. The standard installer did not create the requested workspace interpreter, so the official CPython 3.12.10 NuGet runtime was used to create a new `.venv`. The previous environment, credentials and local data were preserved. Pip verification and framework imports succeeded. Alembic upgraded an isolated SQLite database to `phase7_0001` with no drift. Node 26.13.0 and npm 11.20.0 passed the frontend checks.

Synthetic browser checks used React on loopback port 5199, its proxy and FastAPI on 8199 with disposable SQLite. Live Groq verified job analysis and compatibility, question generation and regeneration, Practice evaluation and reference reveal, live Coaching feedback and Simulation progression. Draft restoration, feedback concealment, history, analytics, roadmap progress, report downloads, account preferences, isolation and deletion were verified against the running API. A Groq 429 during the first Mock Interview sequence resulted in a recoverable state. A separate bounded run later completed the Mock Interview checks.

The API now fails closed in production pending managed identity, confines insecure development cookies to loopback origins, and adds no-store, a restrictive API CSP, anti-framing, MIME and referrer headers. Tests cover these controls and Secure cookie attributes. npm found zero advisories. The Python advisory check initially found 107 records across five packages, including records with overlapping advisory IDs. Fixed versions were verified. Streamlit moved to 1.67.0 because the previous pin excluded patched Pillow. All 72 installed Python packages were rescanned with zero reported records.

One-off local browser-proxied reads on synthetic data took 6 ms for profile, 7 ms for preferences, 23 ms for history and 11 ms for analytics summary. These samples are not load measurements. Vite still reports 99.25 kB gzip initial JavaScript and 130.60 kB gzip for the deferred charts. No new performance improvement is claimed.

Managed identity provider selection, PostgreSQL runtime, HTTPS staging and owner visual acceptance remain pending. The original Stitch export is preserved. Production instructions, rollback and risk levels are recorded in [production readiness](PRODUCTION_READINESS.md).

## Final sprint ? Managed auth and release preparation

Added the Supabase provider adapter, opaque Secure cookie lifecycle, encrypted refresh credentials, managed-subject mapping and email confirmation and reset flows. The owner-scoped API remains authoritative. The disposable Supabase session pooler responded to the TLS probe, but standard trust stores rejected its CA chain. No credentials were sent on a weakened connection and no remote migrations were run.

Prepared the migration and private schema checks, controlled Render/Vercel configuration, owner setup steps, and the academic handoff. The first consolidated regression uncovered a test cookie with the wrong domain/path. Corrected that test fixture and ran the final regression after the targeted cryptography advisory fix. See [testing](TESTING.md) and [production readiness](PRODUCTION_READINESS.md).

## 2026-12-02 ? Live PostgreSQL verification

Verified Supabase PostgreSQL through the session pooler with the configured CA. The initial test checked the pooler-to-database connection through `pg_stat_ssl`. Updated the assertion to read libpq's TLS status on the application connection and retained full certificate and hostname verification. The focused test passed in 15.95 seconds with one existing AnyIO deprecation warning. It exercised migration, schema drift, owner isolation, persistence, rollback, constraints and account deletion, then dropped only the generated test schema. Added `certificates/` to Git exclusions for local trust material.

## 2026-12-02 - Phase 9-10 execution

Validated managed-auth configuration and confirmed live provider email/confirmation settings plus admin credential acceptance. Retested the isolated PostgreSQL schema over verified TLS. Added a startup validation for missing Groq credentials, preserving the centralized client, and verified the failure with synthetic settings. Recorded the staged deployment commands and dashboard dependencies. No hosted backend or frontend was available for verification.
