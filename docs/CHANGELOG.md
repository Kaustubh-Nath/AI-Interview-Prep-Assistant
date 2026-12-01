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
