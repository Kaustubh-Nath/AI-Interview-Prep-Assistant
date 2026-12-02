# Testing

## Phase 1

The previously recorded run passed 55 tests on Python 3.12.10. The user confirmed all seven manual verification checks, including both live Groq workflows. Streamlit Community Cloud deployment verification remains pending.

## Phase 2 test matrix

| Area | Automated cases |
| --- | --- |
| Resume parser | Synthetic PDF and DOCX, Unicode and tables, invalid extension and header, corrupt and blank files, password protection, image-only PDF, file size, page count, archive limits, text size and configuration. |
| Structured analysis | Mocked Groq requests, document grounding, malformed or incomplete structured records, missing company, required and preferred distinctions, confirmed or ambiguous durations and contact redaction. |
| Matching | Aliases, duplicates, distinct technologies, all five weights, unknown and absent evidence, protected criteria and insufficient coverage. |
| Streamlit | Manual candidate confirmation, resume draft edits and provenance, consent, repeated-click suppression, job/profile invalidation, navigation persistence and session clearing. |
| Phase 1 regression | Unchanged question generation, download, evaluation and provider error paths. |

All documents and job descriptions in tests are synthetic. Groq calls are mocked, including the HTTP transport in the Phase 1 SDK integration test.

## Executed Phase 2 results

| Run | Result |
| --- | --- |
| Full suite on Windows, portable CPython 3.12.10 and pytest 9.2.0 | **99 passed in 6.47 seconds**, including 44 new Phase 2 tests. |
| Original Phase 1 regression files run separately | **55 passed in 4.25 seconds**. |

Parser tests used PyMuPDF 1.28.2 and python-docx 1.2.0. Both runs used a workspace-local pytest temporary directory and disabled third-party plugin autoload. No live Groq API request was made for Phase 2. Community Cloud verification remains pending.

### Manual Phase 2 checks pending

1. Save a manual profile, switch workspaces, then confirm the profile is still available.
2. Extract synthetic PDF and DOCX samples, and confirm that image-only and locked PDFs show the expected guidance.
3. Review synthetic resume text, approve transmission, analyze it and correct a documented item before confirming.
4. Analyze a synthetic job posting with separate required and preferred sections and a scoped experience minimum.
5. Confirm the component breakdown, evidence coverage and recommended focus. Edit the profile or job description and verify that the comparison clears.
6. Repeat an unchanged successful analysis and use the clear-session action. Verify that cleared content does not reappear.

## Executed Phase 2 resume robustness regression

```powershell
.\venv\Scripts\python.exe -m pytest -q --basetemp=..pytest-tmp
```

The exact command passed **123 tests in 5.81 seconds**, including the original 99 and 24 new cases. One AnyIO pytest plugin deprecation warning was emitted. Mock HTTP verifies that the installed Groq SDK serializes the strict structured-output request.

Synthetic fixtures cover entry-level, experienced, senior executive, multi-page, table and multi-column layouts, and achievement-heavy resumes. New regressions check section coverage and deduplication, preserve 150 distinct numbered claims across sections, distinguish token cutoff from malformed JSON and schema or evidence failures, and enforce one regeneration without logging or resending invalid model output.

The user previously confirmed a live synthetic Data Analyst resume succeeded and a complex resume failed on the earlier implementation. No live Groq call was made for this fix, and the original complex input was unavailable for retesting.

## Executed live schema diagnostic regression

The requested command `.\venv\Scripts\python.exe -m pytest -q --basetemp=..pytest-tmp` passed **128 tests in 11.81 seconds** with one existing AnyIO pytest plugin deprecation warning. Five new cases verify the strict provider schema and reproduce the reported section-level message for distinct synthetic local violations. The tests assert the logged path, expected type, code, error count, both regeneration attempt numbers, model and finish reason. They also verify that private field data and unrecognized JSON keys never enter the logs. No live API call was made for this change. The original failing field remains pending user-assisted live verification.

## Executed documented-label regression

The requested command `.\venv\Scripts\python.exe -m pytest -q --basetemp=..pytest-tmp` passed **139 tests in 8.34 seconds** with one existing AnyIO plugin deprecation warning. The 11 added cases cover verbatim and paraphrased evidence, combined roles and employers, Unicode and whitespace, numerical claims, all seven initial paths and three persistent employment paths, successful recovery, preservation of supported claims, fabricated quote rejection and log privacy. External calls were mocked. The original complex resume has not been retested live.

## Executed hybrid extraction regression

The exact requested command `.\venv\Scripts\python.exe -m pytest -q --basetemp=.\.pytest-tmp` passed **150 tests in 7.03 seconds**. One existing AnyIO pytest plugin deprecation warning remains. The initial run had **136 passing and three failing** legacy validation path assertions. Replacing the unnecessary two-branch resume result annotation with a single evidence-bearing subclass restored the original error paths.

All 139 original test slots were retained. Three resume-related files adapted mocks and assertions that targeted the old generated-label/quote provider JSON, raw section slicing or generic repair behavior. The direct regressions for the original `documented_label_not_in_quote` rule remain intact. Eleven added cases cover scoped and duplicate references, invalid subspans, provenance, evidence merging, Unicode, dense input and incomplete classifications. Streamlit integration verifies that inferred material does not become a profile fact and confirmed skills remain available to job matching. All provider requests were mocked.

### Local synthetic performance

A 20-iteration benchmark classified 200 synthetic achievement passages over six sections from an 18,909-character document. Median indexing and section construction took **0.29 ms**. Full mocked analysis took **52.86 ms** median, or **8.81 ms per section** when divided by six. Peak traced Python allocation was **456 KiB**. The benchmark made six mocked classification calls, with no regenerations. A submission can request one additional logical classification for regeneration, and transient transport retries are bounded separately.

The six reference responses totaled **37,507 JSON bytes**, versus **60,662 bytes** for equivalent simulated label-and-quote responses. Indexed input data totaled **26,681 bytes**, versus **23,484 bytes** for equivalent plain-text section JSON. Full reference prompt text totaled **35,765 bytes**, excluding system messages and provider schema. These are serialized byte measurements. Token use and live Groq latency were not measured, and relative savings depend on claim length and the number of references.

### Live verification pending

Restart Streamlit and analyze the same reviewed complex resume. Check roles, employer names, dates, project descriptions and numerical achievements. Open supporting excerpts before confirming. Confirm the profile and verify the job match still uses the expected skills. If analysis fails, share only lines containing `event=resume_validation`. No live Groq request was made for this implementation.

## Executed Phase 2 scope revision regression

The requested command `.\venv\Scripts\python.exe -m pytest -q --basetemp=.\.pytest-tmp` passed **92 tests in 5.90 seconds**. It emitted one existing AnyIO pytest plugin deprecation warning. External Groq calls were mocked. No new live verification was performed.

Pytest collection before and after the revision confirmed 150 and 92 test identities. The revised suite retains 76 cases, of which 10 were updated for the manual form or shared contracts and 66 were unchanged. It removes 74 cases tied to the discontinued resume flow and adds 16 cases for the manual profile, session interactions and retained job quote verification.

| Change | Collected cases |
| --- | ---: |
| Removed document parsing tests | 18 |
| Removed resume robustness and reference extraction tests | 51 |
| Removed mixed-module resume service and UI cases | 5 |
| Added manual profile model cases | 12 |
| Added Streamlit manual profile and job privacy cases | 3 |
| Added a retained-job source quote grounding case | 1 |

Manual checks pending include confirming a profile using standard and custom skills, adding and removing optional background rows, navigating between workspaces, testing job analysis and match invalidation, clearing session data, and exercising the original interview flows. Confirm that the workspace exposes only Candidate Profile and Job Analysis and that a job description is optional.

## Executed Phase 3 Practice Studio regression

The requested command `.\venv\Scripts\python.exe -m pytest -q --basetemp=.\.pytest-tmp` passed **119 tests in 6.68 seconds**, including all 92 existing tests and 27 added cases. It emitted one existing AnyIO pytest plugin deprecation warning. Groq calls were mocked.

| Area | Automated verification |
| --- | --- |
| Configuration and context | Invalid roles, levels, categories, difficulties and counts. Default five questions. Standalone and opted-in profile/job paths. Minimal payload and contact redaction. |
| Generation | Technical and behavioral categories, local IDs, answer rubric validation, wrong count/category/difficulty, Unicode duplicate detection, known-question exclusion, recovery and bounded failure. |
| Evaluation | Rubric and behavioral guidance, redaction, bounded invalid response recovery, blank input handling and failure preservation. |
| Session and Streamlit | Single question visibility, reveal gate, navigation, skipping, saved drafts and feedback, no duplicate evaluation on reruns, workspace switching, regeneration, failed new session, clearing, context withdrawal and safe JSON export. |

Phase 2 manual verification is user-confirmed. Phase 3 live verification is pending. For a manual run, start a default session without profile data, answer and evaluate a question, reveal another answer, navigate and regenerate unanswered questions. Verify that answers survive a workspace switch and a failed request. Then try a synthetic confirmed profile and job with consent, withdraw context, and check stale regeneration is blocked. Clear the session and check the quick question and standalone evaluation tabs.

## Executed Phase 3.1 regression

The requested command `.\venv\Scripts\python.exe -m pytest -q --basetemp=.\.pytest-tmp` passed **130 tests in 10.61 seconds** with one existing AnyIO pytest-plugin deprecation warning. All 119 existing regression cases were preserved; 11 were added. Cases cover catalog integrity, category and alias search, role suggestions and unknown roles, input limits, punctuation, bulk addition, removal, confirmed clearing, workspace retention, custom skill matching and preferred-topic personalization. Streamlit tests assert zero Groq client construction during catalog and profile actions. No live provider call was made.

### Phase 4 entry baseline

Before Phase 4 implementation, the same pytest command passed **130 tests in 9.27 seconds** with the existing AnyIO deprecation warning. The original Phase 3.1 result remains **130 tests in 10.61 seconds**.

## Executed Phase 4 regression

The entry baseline passed 130 tests in 9.27 seconds. The final run of `.\venv\Scripts\python.exe -m pytest -q --basetemp=.\.pytest-tmp` passed **158 tests in 9.17 seconds**, including all 130 previous tests and 28 new cases. One existing AnyIO pytest plugin deprecation warning was emitted. Groq requests were mocked. No live API verification was performed.

New tests cover invalid configuration and state transitions, starting and adaptive questions, difficulty thresholds, follow-up limits, mixed coverage, normalized duplicates, question and time budgets, expiry during generation and evaluation, pause/resume, skipping, replay protection, operation-specific retry, privacy, topic selection with custom skills, context withdrawal, transcript export and safe replacement. Streamlit tests include a complete three-turn Simulation with scores hidden until completion and a Coaching flow that recovers after an authentication failure.

Manual verification pending includes a timed Coaching session, a Simulation session, workspace switching with a draft, context withdrawal, and inspection of the completed JSON export.

## Executed Phase 5 analytics regression

The pre-change baseline passed 158 tests in 21.65 seconds. The final requested command `.\venv\Scripts\python.exe -m pytest -q --basetemp=.\.pytest-tmp` passed **195 tests in 13.78 seconds**, including all 158 existing tests and 37 new cases. One existing AnyIO pytest-plugin deprecation warning was emitted. All Groq requests were mocked. Existing evaluation fixtures were updated to provide the expected dimension response while preserving their behavioral assertions.

Coverage includes rubric compatibility, weights, finite numeric boundaries, the 7.75 worked score, decimal adaptive thresholds, legacy scores, missing and skipped statuses, empty sessions, grouping, comparative eligibility, readiness, findings, roadmap, snapshot deduplication, status filters, privacy opt-in, long reports, completed-only Simulation visibility and zero model calls in analytics.

Synthetic ReportLab summary and appendix reports rendered as two and four pages. Text extraction verified page numbers, literal markup handling and the default omission of the private answer. The rendered pages were visually inspected after adjusting the table-heading pagination. The renderer was a local QA-only tool. No renderer or deprecated upload parser was added to the application.

Phase 4 manual verification remains **12 of 16 user-reported checks complete**. Phase 5 live Groq and Community Cloud verification remain pending.

For a manual check, complete a synthetic Mock Interview or finalize Practice with skipped and unevaluated turns. Confirm separate coverage and score, check filters and a rubric breakdown, compare compatible or incompatible sessions, download both export formats with and without the appendix, and clear history. During an active Simulation, verify that the session is absent from analytics.

## Phase 6 — Executed regressions and migration checks

- Pre-change baseline on v2-development at eff8226: 195 passed in 26.47 seconds.
- Final regression: 213 passed in 34.34 seconds, retaining the original 195 cases and adding 18. The run recorded 261 dependency/runtime deprecation warnings from AnyIO and importlib metadata. The workspace Python 3.12 runtime loaded the venv packages because the venv launcher could not resolve its original base interpreter. A fresh workspace pytest temp directory and disabled cache provider avoided access errors in the existing pytest directories.
- SQLite: upgraded a clean isolated database to phase6_0001, checked current revision, and ran Alembic drift detection. Automated tests cover upgrade, downgrade and re-upgrade on a disposable database, foreign key and check constraints, rollback, owner isolation, two-user CRUD and export, authentication, bounded attempts, expiration, saved profile and job revisions, historical analytics, legacy evaluations, preferences, roadmap, deletion, and logout state clearing.
- Mocked Streamlit workflows verify completed-session capture, save retries without extra Groq calls, no active Simulation archive, and removal of history exports after confirmed deletion. No live Groq or managed identity verification was performed.
- PostgreSQL: generated migration SQL offline. PostgreSQL runtime behavior remains unverified.
- The Phase 5 manual result is owner-reported successful without separate checklist confirmations. Phase 4 remains 12 of 16 explicitly marked checks.

## Phase 7 — API and regression verification

- Pre-change baseline on v2-development: 213 passed in 35.83 seconds.
- Final regression on Python 3.12.10: 228 passed in 59.04 seconds. The original 213 cases were retained and 15 HTTP integration cases were added.
- The original venv launcher could not resolve its base Python. The run used the workspace Python 3.12.10 runtime, existing venv dependencies, FastAPI 0.136.1 and its annotation dependency, and an isolated pytest scratch directory. The original venv was preserved.
- The final run recorded 262 warnings: the existing AnyIO pytest compatibility warning, 260 metadata deprecations during Streamlit tests, and one Starlette TestClient HTTPX deprecation. No global warning filter or project code suppression was installed.
- Isolated SQLite tests covered authentication expiry and revocation, cross-user access, consent withdrawal while an AI request is in flight, stale revisions, concurrent generation, adaptive policy, Simulation concealment, application quotas, active expiration, time limits, archive rollback, report privacy and history deletion. Groq was mocked.
- A loopback Uvicorn smoke check returned HTTP 200 for /health, /ready, /docs and /openapi.json. OpenAPI defines 60 method/path operations including the two probes.
- SQLite was upgraded from phase6_0001 to phase7_0001. Alembic reported no schema drift. PostgreSQL DDL was generated offline. Live PostgreSQL, managed identity and Groq remain unverified for Phase 7.

## Phase 8 — Frontend and regression verification

- Frontend: 11 Vitest and React Testing Library tests passed. Mock HTTP cases verified protected navigation, login, registration, session expiry, theme switching, profile and custom skills, job consent and gap distinctions, sparse Practice draft recovery, Simulation concealment, roadmap revision updates and report opt-in.
- TypeScript strict checking, ESLint and the Vite production build passed. Rollup reported two annotation placement warnings in the Zod package.
- Backend: all 228 tests passed in 44.82 seconds using Python 3.12.10 and the Phase 7 workspace runtime fallback. The same 262 dependency warnings were reported. SQLite and the Phase 7 schema were used, with Groq mocked.
- Chromium: local FastAPI and Vite verified registration, sign-in, protected navigation, a confirmed profile with a catalogue and custom skill, reload restoration, a dark dashboard, Simulation setup consent, personal data download, sign-out and mobile layout. Inspected desktop light, desktop dark and mobile light screenshots. Live Groq generation was not exercised in the browser.

## Phase 9 verification

- Patched CPython 3.12.10 environment: **232 backend tests passed, one skipped** in 44.72 seconds. This retains the 228-test baseline and adds four API security cases. The skipped case requires a fresh disposable PostgreSQL database. Two dependency deprecation warnings remained.
- Targeted API and PostgreSQL selection: 19 passed, one skipped. No PostgreSQL runtime or database migration was executed on a live PostgreSQL instance.
- Frontend: **11 tests passed**, with strict TypeScript, ESLint and production build passing. The existing Zod build warnings remained.
- Chromium via the actual Vite API proxy and disposable SQLite verified registration, sign-in and sign-out, profile edits, predefined and custom skills, preference changes, draft restoration after reload, isolated accounts, private reports, roadmap progress and deletion. Live Groq covered the job and Practice flows and both Mock Interview modes. One initial Mock request hit a provider rate limit. The separate bounded Mock run completed. Automated mocks still cover isolated failure paths and adaptive policy branches.
- The browser accessibility sample confirmed keyboard order, sign-in labels, no horizontal overflow at 390 pixels, and primary button contrast of 7.68:1 in light mode and 8.05:1 in dark mode. This was a targeted check rather than a full accessibility audit. The owner has not yet approved the Stitch visuals.
- SQLite migrations reached `phase7_0001` with no drift. No production HTTPS, real PostgreSQL, managed identity or production load claims follow from these tests.

## Final sprint verification

- **233 backend tests passed, one skipped** in 62.99 seconds. The skipped Supabase PostgreSQL test requires the project's trusted CA. Managed auth used an HTTP mock for verification, refresh, recovery, isolation and deletion, with real SQLite persistence. The combined legacy regression remains intact.
- **11 frontend tests passed**. TypeScript, ESLint, Vite production build and diff whitespace checks passed. There are 64 operations in the local OpenAPI document. The built browser JS had no hardcoded loopback API endpoints or targeted privileged secret markers.
- SQLite upgraded from `phase7_0001` to `phase9_0001`. Alembic reported no drift. A separate copy of a populated synthetic SQLite database preserved owner counts and reported no foreign-key violations after migration.
- Chromium through the actual Vite proxy and FastAPI captured 12 representative local screens using disposable SQLite and mocked inference. Active Simulation omitted feedback in the browser. The prior live Groq verification remains the live inference evidence. See [screenshots](sprint-screens/README.md).
- The dependency audit found seven advisory records on the initial cryptography release. The fixed version was installed and constrained. The final Python scan reported zero records for 73 packages and npm reported zero advisories. These are point-in-time results.
- The initial JavaScript bundle measured 99.37 kB gzip, and the deferred charts measured 130.60 kB gzip. No new runtime speedup, hosted capacity, live Supabase Auth, PostgreSQL writes or production HTTPS were verified.

## Live Supabase PostgreSQL regression (2026-12-02)

`.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --tb=short tests/test_phase9_postgresql.py` returned **1 passed, 1 existing AnyIO deprecation warning in 15.95 seconds**. It used an isolated disposable schema and a live Supabase session-pooler connection with `sslmode=verify-full` and the downloaded CA. It exercised migrations and drift, private schema grants, persistence, owner isolation, constraints and rollback, pool checkout release, and account deletion cascades. The generated schema was dropped. The full suite was outside this focused rerun.

## Phase 9-10 local release checks - 2026-12-02

The backend run passed 233 tests with the PostgreSQL test selected separately. After the production startup change, 20 API/managed-auth tests and one new missing-Groq-key regression passed. The live disposable PostgreSQL test passed (1), including TLS, migration drift, grants, isolation, rollback, persistence and deletion. Use a process-scoped `APP_AUTH_MODE=local` and `APP_ENV=development` for regression collection when the root dotenv selects managed auth without a staging HTTPS origin. The initial collection failed with two configuration errors before these overrides. The initial frontend commands required restoring dependencies via `npm ci`.

Frontend tests passed (11), alongside TypeScript, ESLint, and the production build with `VITE_API_BASE_URL=/api/v1`. The bundle pattern check found no loopback API or privileged key patterns. `pip check` passed. The PyPI advisory query reported zero records across 73 installed distributions and npm reported zero advisories for both full and runtime dependency sets. Hosted release-image checks remain pending.
