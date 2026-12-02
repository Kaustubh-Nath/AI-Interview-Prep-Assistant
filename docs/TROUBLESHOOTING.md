# Troubleshooting

| Symptom | Cause or diagnostic | Resolution |
| --- | --- | --- |
| No local Python in the original virtual environment | The venv pointed to a missing Python installation. | Create a fresh Python 3.12 environment. The Phase 2 automated run used a workspace-local portable runtime. |
| Pytest cannot access its temporary directory | Windows restricted the default pytest temp directory. | Use a fresh writable workspace path with `--basetemp`. |
| DOCX or PDF is rejected | Signature, size, encryption, archive expansion, page count or text limit check failed. | Export a clean, unlocked file or paste a shorter text excerpt. |
| Image-only resume | No readable text layer was found. | Paste the text manually or upload a text-based resume. |
| Analysis returned unsupported evidence | A model quote did not match the submitted text or documented phrase. | Retry with a shorter, clearer excerpt. |
| A component has no score | Its job requirement or candidate evidence was missing, ambiguous or unconfirmed. | Check the scope, confirmed evidence and applicable requirements. |
| Duplicate skill changes the displayed spelling | The first full Phase 2 run showed that later aliases overwrote an earlier spelling. | Deduplication now preserves the first spelling, unless later evidence has stronger provenance. |
| First mocked Streamlit match timed out | Cold table rendering exceeded AppTest's original three-second limit. | Set the candidate workspace test timeout to 15 seconds. |

A later collection run identified a syntax error in the protected-criteria regular expression. Correcting the string literal restored collection and added a targeted regression test.

## Phase 2 resume analysis diagnostics

The reported message “The AI returned an invalid response. Try again.” came from the original Pydantic validation catch. That catch merged JSON syntax failures and schema failures. A provider-reported length cutoff used a different message, and a source quote mismatch also had a separate message. The original response and finish reason are unavailable, so the exact live validation cause is unconfirmed.

| Stage in the diagnostic log | Meaning | Action |
| --- | --- | --- |
| `resume_pdf_extraction_failed` or `resume_docx_extraction_failed` | The local parser could not produce readable text. | Use the displayed file-specific guidance or paste text. |
| `resume_truncated_response` | Groq reported `finish_reason=length`. The transport logs the token limit and the numeric usage when supplied. | If the regeneration also fails, analyze a shorter reviewed excerpt. |
| `resume_json_syntax` | The response contained malformed or incomplete JSON. | Retry or submit a clearer excerpt. |
| `resume_schema_missing_fields`, `resume_schema_extra_fields`, `resume_schema_field_type_or_constraint` | A parsed response violated the strict local schema. | Retry or confirm the affected facts manually. |
| `resume_schema_documented_label_mismatch` or `resume_source_evidence` | A documented label or quote failed the evidence rules. | Correct broken lines, column order or tables in the preview before retrying. |
| `resume_provider_json_validation` | Groq rejected its own generated JSON before it reached local validation. | Retry with reviewed text. |
| `resume_empty_response` or `resume_unexpected_finish_reason` | Groq returned no usable answer. | Retry or use manual profile entry. |

A two-column synthetic PDF reproduced row-wise interleaving with the existing spatial extraction order. The individual strings survived, but column-wise adjacency did not. The preview now asks users to inspect column and table order. No OCR or semantic layout reconstruction was added.

Logs contain fixed event names and numeric metadata. They omit candidate identifiers, filenames, text, prompts, JSON field names supplied by the model, response bodies and exception payloads.

## Live resume schema failure follow-up

“Resume section 1 of 2 … fields that did not meet the required format” is emitted when local Pydantic validation raises a schema error and the existing regeneration cannot recover. A JSON syntax failure, reported completion cutoff or source-quote failure produces a different message. The earlier logs did not capture the failing location or rule, so the exact failure is still unknown.

Start Streamlit from PowerShell and submit the same reviewed resume once. Find the terminal lines containing `event=resume_validation` for section 1. Share only those lines from the original attempt (`regeneration_attempt=0`) and regeneration (`regeneration_attempt=1`). Leave the resume, response, credentials and unrelated logs out of the report.

Each line includes validation stage, allowlisted schema path, expected type or constraint, error code, total error count, regeneration attempt, configured model ID and completion finish reason. Unknown JSON keys appear as `<unexpected-field>`. The documented-label rule uses the explicit code `documented_label_not_in_quote` at the affected claim object.

The default strict provider schema and local schema agree on the nine required arrays, nested object shape, provenance enum and rejection of additional fields. Empty arrays are accepted, and null is disallowed. There are no numeric fields in the resume response. Local validation additionally enforces nonblank strings, the 240-character label and 800-character quote limits, and the relationship between a documented label and its quote. Source excerpt verification then checks the quote against the submitted section separately. These differences are possible failure sources. They do not establish what failed live.

The regeneration prompt currently receives generic instructions to regenerate and copy contiguous evidence. It receives no field-specific feedback from the validation error. This diagnostic change does not alter the prompt, retry count, provider schema, or validation and evidence rules.

## Confirmed documented-label mismatch

The user supplied logs for `openai/gpt-oss-120b`, section 1 of 2, local Pydantic stage and `finish_reason=stop`. All errors were `documented_label_not_in_quote`. The first attempt failed at `$.employment[0..2]`, `$.projects[1..2]` and `$.achievements[0..1]` (seven total). One regeneration left the three employment failures. The logs establish that the labels violated the quote containment rule. They do not reveal the original label or quote text.

The rule applies NFKC normalization, removes unsupported control and formatting characters, case-folds and collapses whitespace. It searches for a contiguous literal match with no adjacent Unicode word character. The source quote is independently checked against the submitted section. The previous prompt said to copy labels, but gave no worked examples or field-specific correction. The revised prompt shows how to preserve exact wording, numbers, dates and qualifications. If an error persists, verify the preview order and share only the `event=resume_validation` lines.

## Hybrid resume reference failures

A repeat live run after the targeted prompt correction produced six documented-label failures with a normal `stop` completion and three employment failures after regeneration. The hybrid wire schema removes generated documented labels and quotes.

If the hybrid flow reports invalid resume references, check reading order or retry a shorter reviewed excerpt. Share only terminal lines with `event=resume_validation`. Reference codes distinguish unknown IDs, IDs outside the supplied section, duplicate support IDs, bad word ranges and invalid provenance. Logs contain paths and codes, without supplied or invented ID values. Persistent invalid references fail the analysis after the existing bounded regeneration.

## Current Phase 2 issues and known closure

**CI-BUG-001 is closed through feature discontinuation.** Resume uploading, parsing and AI extraction were removed. The earlier live errors and diagnostics above remain historical. The original resume issue was never verified as fixed.

If a manual profile will not save, check the target role, experience level and at least one technical skill. Every started background row needs its primary field. Resolve any skill listed under both held skills and confirmed gaps. Save edits again before recalculating compatibility.

If assessment coverage is low, verify that the job states the criteria and that the profile confirms the applicable skills and scoped experience. Missing information remains unknown.

## Practice Studio

- If Start fails, review the role and settings, check Groq configuration and retry. A failed new session leaves the current session available.
- If regeneration is disabled, the selected question already has an answer, no unanswered questions remain, or the opted-in profile/job context was changed or withdrawn. Start a new session to apply a different context.
- If feedback is for a previous answer, evaluate the edited draft to refresh it. An unchanged answer reuses its existing feedback.
- If generated questions repeat or the returned count is wrong, the studio makes one repair attempt. Persistent failures produce a controlled message.

## Phase 4 mock interview

Use Retry failed operation after correcting an API error. A failed evaluation retains the submitted answer. A failed question retains the existing turn and strategy plan. Changed or withdrawn context requires a new interview before external requests continue. If elapsed time appears static, refresh or interact with the page. The app does not enforce background cancellation.

## Phase 5 analytics

An active session is not available in history. End a Mock Interview or finalize Practice Studio first. Unavailable scores indicate there are no valid evaluations. Check assessment coverage separately. If comparison is unavailable, inspect role, mode, category, difficulty and rubric mix. Review the export opt-in before sharing a detailed appendix.

## Phase 6 — Database and local sign-in

- If the schema revision is missing or outdated, confirm that the app and Alembic use the same `DATABASE_URL`, then run `python -m alembic upgrade head`.
- For an unavailable PostgreSQL service, check connection settings and reachability. There is no SQLite fallback for an explicitly configured URL.
- On a profile revision conflict, reload the saved profile before editing again. Recompute a saved compatibility assessment after a confirmed profile change.
- A failed finalized-session save can retry on a rerun in the same Streamlit connection. Keep that connection open until the saved record appears in History.
- Re-sign in after expiry. A browser refresh or lost Streamlit connection can clear temporary drafts.

## Phase 7 — API development

- If `/ready` returns 503, confirm the API and Alembic use the same database and run `python -m alembic upgrade head`.
- If requests return 403, use an explicitly allowed origin and send `X-Interview-CSRF: 1`.
- If login succeeds but the cookie is absent on later HTTP requests, use the same loopback hostname and the HTTP-only development setting described in the README.
- If an active operation returns 409, refetch state. Use the returned revision for the next operation, or wait if the reservation is still active.
- The original Windows venv points to a base interpreter path inaccessible in the tool environment. The regression suite used the workspace Python 3.12 runtime with existing venv packages and a fresh temporary path. The existing environment was preserved.

## Phase 8 frontend development

- Keep `127.0.0.1` consistent for the Vite and FastAPI hostnames. If a browser mutation returns 403, check the API origin allowlist, Vite port and CSRF header.
- For failed or timed-out interview operations, restore the current session before using retry. A failed initial creation can be recovered with its original operation identifier while the setup is open.
- Restart the Vite server after changing frontend environment variables.

## Supabase certificate verification

The supplied session-pooler hostname resolved and accepted a TLS handshake, but standard Windows and certifi trust checks rejected the chain. Download the project CA from the Supabase Dashboard and use `PHASE9_POSTGRES_SSLROOTCERT` with the existing test URL. Keep hostname validation enabled and use the correct direct or session-pooler hostname. [Supabase TLS guidance](https://supabase.com/docs/guides/platform/ssl-enforcement)
