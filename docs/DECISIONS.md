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

## Phase 3 Practice Studio

- Keep the quick practice tools available and reuse their services, client and validation.
- Treat generated company tailoring as practice material. Never represent it as verified interview history.
- Save answers, evaluation snapshots and reveal state per question. Only an explicit and successful new session can replace answered work.
- Use deterministic duplicate keys and one retry for invalid model output. Avoid embeddings, persistent storage and analytics.
- Keep a fingerprint rather than a second copy of the profile/job payload. If selected context changes or is withdrawn, protect existing questions and require a new session before rebuilding with it.

## Phase 3.1 skill selection

Keep curated catalog data separate from Streamlit controls. Use static role suggestions and reuse controlled alias normalization so catalog interactions never issue provider requests. Custom skills use the same model as catalog selections. No fuzzy merging is used. Preserve the existing matching invalidation and Studio context checks on profile confirmation.

## Phase 4 orchestration

Use Python for budgets, transition guards, score thresholds, coverage and next actions. This keeps policy explainable and testable without delegating control or requesting private reasoning from the model. Groq generates a question and evaluates a submitted answer against its rubric. Reuse shared validation, duplicate normalization, contact redaction and opt-in context selection.

Store a fingerprint rather than duplicate profile data. An interview cannot reuse changed or revoked context. A new interview replaces existing work only after explicit confirmation and successful initial generation.

## Phase 5 analytics decisions

Let Groq assess dimensions and let Python score them from versioned weights. Keep old overall scores without generating missing dimensions. Archive completed or finalized work by session ID, separate from live workspaces. Limit comparisons to compatible samples and frame all scores as preparation feedback. Use local findings and activities for the roadmap, and default PDF and JSON exports to excluding submitted answers.

## Roadmap revision after Phase 5

Build a dedicated professional frontend before production deployment. Persistence and authentication come first, followed by the FastAPI adapter, the React frontend, full-stack integration and production deployment. These are proposed later phases. Keep Streamlit for development and testing where practical, and share validated Python services across interfaces. Groq remains server-side. See [ROADMAP.md](ROADMAP.md) and [ARCHITECTURE.md](ARCHITECTURE.md).

## Phase 6 — Authentication and relational persistence

Use Argon2id-based local accounts in explicitly enabled private development environments. Production OIDC requires a configured provider and an issuer/subject identity mapping. Keep token validation and repository ownership checks upstream of UI actions. Keep stable relational identifiers and constraints for the record graph, with versioned JSON only for flexible payloads. Store completed or finalized sessions and leave active drafts in memory.

## Phase 7 — HTTP session transport and persistence

Use a host-only HttpOnly session cookie and explicit origin/header checks for browser mutations. Keep the existing private local identity provider as an opt-in development mechanism. Store backend-owned active states with schema version and revision. Use expiring operation reservations and short transactions so database rows do not stay locked during Groq calls. Retain the existing adaptive policy and use an explicit active Simulation response with no evaluation or reference answer fields.

## Phase 8 — Adapt the supplied design to available operations

Keep the Stitch colors, typography, editorial layouts and visual asset. Use local theme preference and accessible buttons and dialogs. Replace unavailable controls and unsupported claims with direct navigation to real workflows. Keep owned drafts and reports on the backend and use a typed client for credentials, CSRF and revision-based requests.

## Final sprint provider decision

The owner approved Supabase Auth, Supabase PostgreSQL, Render and Vercel. Preserve the internal owner ID and bind it to the verified Supabase subject. Avoid automatic email-based linking between legacy and managed accounts. Defer public release until certificate trust, email and recovery flows, HTTPS proxy trust and owner visual acceptance are verified.
