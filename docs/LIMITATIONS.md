# Limitations

## Historical Phase 2 hybrid resume extraction

- A valid reference establishes text provenance. Semantic classification can still be wrong, incomplete or omit nearby context. Review and confirm facts in the candidate profile.
- PDF and DOCX parsing order remains dependent on the source layout. Two-column text may interleave and visually related items can fall outside one section. Correct the reviewed text before analysis as needed.
- Word ranges use whitespace boundaries. Skills joined without spaces may require manual edits. Long lines split into passages and may need multiple supporting references.
- Reconstruction preserves the reviewed and redacted content, which can differ from PDF glyph layout and already excludes recognized personal identifiers. Redaction remains best effort.
- A failed section prevents publication of a new resume result. A previously successful draft may remain visible under its existing label. Valid isolated claims from a failed request are not returned.
- Local benchmark data excludes Groq network, queue and model execution time. Token consumption and latency require a separate live synthetic measurement. The original complex resume has not been retested on the hybrid pipeline.

## Current Phase 2 limitations

- Profiles are self-reported and session-only. The app does not verify qualifications independently.
- Job extraction depends on the wording and completeness of the submitted description. Quote checks establish provenance and cannot establish every interpretation.
- Matching uses controlled aliases and exact normalized labels or experience scope where appropriate. Related technologies and credentials do not automatically count as equivalents.
- Compatibility is a preparation aid. Assessment coverage can be partial or unavailable. Neither metric estimates a hiring probability.
- Preferred interview topics can inform recommendations from job matching. They do not automatically populate the existing Interview Practice screens.

## Phase 3 Practice Studio limitations

- State is local to the current Streamlit session. Closing or restarting it can lose current work.
- Duplicate prevention detects exact and normalized matches. Semantic paraphrases may pass.
- Company tailoring does not establish historical provenance. Evaluation and sample answers still require review for correctness.
- Personalization uses a bounded subset and contact redaction is best effort. Review settings and answers before submission.
- Practice scores are per-answer guidance. No readiness score or advanced analytics are implemented. Live Phase 3 and Community Cloud verification remain pending.

## Phase 3.1 skill selection limitations

The suggestions are curated, and exact normalized role names are used for role mappings. Similar job titles without a mapping still support search and custom entry. Matching recognizes only controlled aliases. Custom entries containing a comma cannot be kept as a single item through bulk input, but the native multiselect can add a single custom value directly. The Studio sends up to eight confirmed technical/domain skills when opted in and prioritizes the matching preferred topic.

## Phase 4 mock interview

Timers are observed at interactions and around requests. In-flight requests cannot be cancelled at the deadline. Session data can be lost when the Streamlit session ends. Normalized duplicate checks do not detect paraphrases. The adaptation thresholds are heuristics, and model feedback and company-tailored questions may require review. Transcript downloads may contain submitted answers. Scores describe practice responses and do not predict hiring outcomes. Phase 4 live verification remains pending.

## Phase 5 analytics limitations

- History is scoped to the current Streamlit session. Closing the session or restarting the app can lose it.
- Samples and rubric weights are preparation heuristics. Comparisons remain descriptive even when the observed category, difficulty and rubric mixes match.
- Skill performance represents a single tagged topic per question. A score cannot establish mastery.
- Legacy or standalone scores lack dimensions. Standalone feedback has no question/session metadata and is outside the history.
- PDF uses the bundled ReportLab Helvetica fonts, so unsupported writing systems may require future font coverage. Export feedback may contain excerpts even when the raw answer field is omitted.
- Live Phase 5 verification is pending.

## Phase 6 persistence limitations

Local accounts are intended for private development. Public use requires managed identity, TLS, audited deployment configuration, encrypted storage and backups, a documented retention and restore policy, and an account recovery process. SQLite was verified locally; PostgreSQL SQL generation was checked offline. Active drafts are held in Streamlit memory and cannot be restored after loss of the connection. Deleting local records does not erase data already delivered to external services, downloaded files or retained backups.
