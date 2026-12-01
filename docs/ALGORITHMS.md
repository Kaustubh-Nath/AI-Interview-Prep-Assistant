# Algorithms

## Historical resume and job analysis

```text
check file extension, size and signature
for PDF, verify readable page count and extract text page by page
for DOCX, check archive entries and expansion, then read paragraphs and tables
normalize Unicode and whitespace, enforce the text budget
remove common contact details and send approved text as JSON data
validate returned fields, provenance and types
verify quotes against the submitted normalized source
flag ambiguous qualifications or unverifiable numeric experience minimums
require candidate review before resume claims enter the confirmed profile
```

PDF extraction reads existing text layers. DOCX extraction reads Word body paragraphs and table cells after verifying ZIP entry count and actual expansion. Neither parser opens attachments or resolves external resources. Text-only analysis uses the same redaction and evidence validation path.

The model extracts major fields and copies supporting excerpts. Documented labels must appear as standalone phrases in their quote. Inferred topics are marked explicitly. Quote verification establishes that the source contains the excerpt. It cannot establish that the excerpt logically supports every interpretation. The job service downgrades recognizable conflicting or optional wording and independently verifies simple numeric experience minima.

## Skill normalization

Apply Unicode NFKC, collapse whitespace, casefold the key and look up an explicit alias. Deduplicate by canonical key while retaining distinct original labels. The first spelling is retained for unlisted aliases.

| Accepted alias | Canonical label |
| --- | --- |
| JS | JavaScript |
| Postgres, PostgreSQL | PostgreSQL |
| ML | Machine Learning |
| sklearn | scikit-learn |

Common spellings of Java, JavaScript, SQL, MySQL, Python and Pandas retain separate keys. No fuzzy equivalence, technology inheritance or proficiency inference is implemented.

## Matching

Each unique criterion is **met**, **known unmet**, or **unknown**. A candidate-confirmed missing skill can establish known-unmet status. A missing profile entry remains unknown. Required technical skills and preferred skills are distinct. Required interpersonal items appear in the skill breakdown and carry no required-technical weight. Criteria whose label names a protected attribute are excluded.

For component *i*, let *w* be its weight, *a* its applicable criterion count, *e* its assessed criterion count, and *m* its met criterion count.

- Component score is `100 × m / e` when `e > 0`.
- Evidence coverage is `100 × Σ(w × e/a) / Σ(w)` over applicable components.
- Compatibility is `Σ(w × e/a × component score) / Σ(w × e/a)` over components with assessed evidence.
- An overall score is unavailable below 40% coverage by default. Partial coverage or reported ambiguity produces a provisional score. The weights and threshold can be supplied through `MatchWeights` in Python.

| Component | Weight | Evidence rule |
| --- | ---: | --- |
| Required technical skills | 40% | Compare controlled aliases against confirmed technical skills and explicit gaps. |
| Relevant experience | 25% | Compare confirmed months against a verified numeric minimum for the exact same scope. |
| Preferred skills | 15% | Use the confirmed skill category and exclude duplicates already classified as required. |
| Relevant projects | 10% | Compare confirmed project labels with documented project expectations using normalized exact labels. |
| Education and qualifications | 10% | Compare documented education or credential labels with confirmed education and certifications. |

```text
deduplicate requirements and compare each with the confirmed profile
exclude ambiguous and unassessed entries from the compatibility denominator
compute effective weights from the share of requirements assessed
withhold compatibility when effective evidence is below the threshold
rank required gaps, unresolved qualifications and example topics
```

Required and preferred skill coverage is also displayed as matched over listed, with an assessed count. It answers a different question from compatibility. The score supports interview preparation and has no established predictive validity or connection to hiring probability.

## Historical hybrid passage selection

```text
slice nonblank lines from reviewed text without rewriting internal characters
split long lines near whitespace, or split at the boundary if no whitespace exists
assign document-order passage IDs and retain original source offsets
pack whole passages into bounded overlapping sections, retaining IDs in the overlap
classify each section into eight required category arrays
check that all selected IDs belong to the supplied section
validate optional one-based inclusive word ranges and provenance
copy the primary quote and supporting excerpts from the Python index
revalidate SourceClaim and verify excerpts against the reviewed source
merge duplicate anchors within categories, combining supporting excerpts in source order
publish only after all sections pass, and require candidate confirmation
```

Passages retain up to 240 source characters. Blank separators remain in the original text and are omitted from the classification payload. Request sections use at most 4,500 passage characters including separators or 160 passages. Overlap targets 800 characters and is capped at 40 passages. Source limits are enforced before calling Groq. Over-dense inputs exceeding 24 sections require an explicit shorter excerpt.

Each category item contains `label_ref` (`passage_id`, `first_word`, `last_word`), `supporting_ids`, `provenance` and `suggestion`. Both word bounds are null for a whole passage. A narrow selection uses whitespace-delimited word positions and strips common edge punctuation while preserving technologies such as C++ and .NET. A documented item must have a null suggestion. An inferred topic may carry a hypothetical display label, while the primary and supporting evidence still come from the index.

## Current manual profile and optional job analysis

```text
read role, experience level, selected and custom skills, and optional background
normalize skills through controlled aliases and stable deduplication
validate required fields, structured entries and contradictory held/gap claims
save only after candidate confirmation and invalidate an older matching result
if a reviewed job is submitted, redact contacts, analyze and validate against source quotes
calculate the existing weighted comparison using confirmed self-report and stated job requirements
```

The matching formulas and weights above remain unchanged. Assessment coverage is the proportion of applicable criteria assessable from the job requirements and confirmed candidate input. An unreported skill remains unknown. An explicit candidate-confirmed gap can be assessed as unmet. The job analyzer continues to verify each supporting quote against the submitted posting. It does not receive the candidate profile.
