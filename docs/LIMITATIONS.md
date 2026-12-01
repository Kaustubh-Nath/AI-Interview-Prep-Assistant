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
