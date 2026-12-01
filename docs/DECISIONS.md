# Architecture decisions

## Phase 1

- Keep one Groq implementation and centrally validate response shapes. Application retries replace SDK retries.
- Retain GPT-OSS 120B as the configurable default established in the working tree.

## Phase 2

- Keep candidate intelligence in its own Streamlit workspace and use a session-only data lifecycle.
- Use bounded in-memory parsing and require a separate action to transmit reviewed text.
- Preserve verbatim evidence and distinguish model-derived documented or inferred claims from candidate confirmation.
- Use deterministic aliases, scoped duration and exact qualification labels. Unknown qualifications lower evidence coverage and do not silently become a negative outcome.
- Reuse validated CandidateContext and JobContext records in later phases. This phase introduces no adaptive interview or database.

## Phase 2 resume robustness

- Use strict JSON Schema with GPT-OSS 20B/120B and JSON Object Mode on other configured models. Keep the configured model and the local Pydantic and quote checks. The provider schema omits local length and semantic constraints. [Groq structured outputs](https://console.groq.com/docs/structured-outputs)
- Bound resume requests to sections of at most 4,500 characters with at least 800 characters of overlap. Process the entire reviewed input, reject text above 40,000 characters, and allow one regeneration across all sections. The remaining LLM retry policy still handles transport errors separately.
- Increase the resume-only completion budget to 6,144 tokens and use low reasoning effort on GPT-OSS to leave room for extracted data. Leave the existing interview and job request settings in place.
- Regenerate from the original redacted section and discard invalid model JSON. Publish a result only when every section passes local validation and quoted evidence verification.
- Deduplicate identical section-overlap claims and calculate missing categories across the complete multi-section result. Semantic omissions, PDF reading order and cross-section context still require review.

## Phase 2 targeted documented-label fix

Keep the current schema. A derived display label would need separate provenance and adds no value to resolving the confirmed extraction mismatch. Preserve the current normalized, contiguous word-boundary check and independent source quote verification.

Give the existing regeneration the path, error code and constraint from sanitized Pydantic metadata. Do not send the prior candidate-specific output or add regeneration attempts. Preserve valid claims by regenerating the full section from its reviewed source and asking for all supported claims. The resulting completeness still depends on model extraction.

## Hybrid deterministic resume extraction

Repeated live label-to-quote failures justified changing the resume wire contract. Sequential line-fragment IDs preserve document order and work across existing overlap. Optional local word ranges let classification isolate a skill or role without relying on model-generated character offsets. Multiple references preserve context from separate employer, role, date and achievement lines.

Use a separate wire schema with strict provider output on supported models and full local Pydantic validation. Python builds source evidence. Semantic correctness still requires review. Keep the complete-result policy because exposing a partially validated profile would require separate incomplete-state UX and controls. Keep one regeneration per submission and send only sanitized validation metadata.

## Phase 2 scope revision

Adopt manual, structured candidate input as the lasting project scope. Retire resume upload, parsing, extraction and reconstruction. This removes an unreliable source of live errors, reduces dependencies and eliminates network calls for profile creation. Record the closure of CI-BUG-001 as discontinuation.

Keep optional job extraction, strict response validation and quote verification in the existing service. Preserve deterministic weighting and express candidate input as self-reported confirmation. Omitted skills remain unknown and project technologies do not imply proficiency. Interview Practice continues to work independently of Candidate Intelligence.
