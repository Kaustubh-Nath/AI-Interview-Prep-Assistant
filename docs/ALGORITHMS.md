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

## Phase 3 practice algorithms

```text
validate requested settings and build bounded, redacted optional context
on explicit start, request exact question count from the shared provider
validate shape, concrete categories, difficulty and uniqueness
if valid, generate IDs and publish the session; otherwise retain existing work
save drafts and results by question ID while moving through questions
on evaluation, return cached feedback for the unchanged submitted answer
otherwise validate feedback before replacing the previous result
on regeneration, check current opt-in context fingerprint and replace only blank unanswered turns
```

Question keys apply NFKC normalization, case-folding, and removal of whitespace and sentence punctuation while keeping plus and hash characters. A set checks both batch duplicates and previously seen questions in the active session. The prompt includes up to 20 recent exclusions. Generation and evaluation each allow one response-repair attempt. Transport retries remain independently bounded by the shared Groq client.

## Phase 3.1 skill selection

Normalize filter text and exact role names with Unicode normalization, whitespace collapse and case-folding. Filter the selected category by substring or controlled alias. Role suggestions are a static mapping, and unknown roles return an empty suggestion list. Keep already selected labels in the multiselect options even when the filter changes.

Split custom input by commas or newlines, validate the batch, and merge with stable normalized keys. Preserve punctuation and separate technical/domain skills from interpersonal skills. Limits are 4,096 characters and 40 entries per custom batch, 240 characters per skill and 100 selected skills total. Catalog skills follow their declared group. Other custom skills follow the chosen type. Only the explicit profile save confirms the draft.

## Phase 4 adaptive policy

| Condition | Default action |
| --- | --- |
| First question | Use starting difficulty and first eligible topic. |
| Score 0–3 | Reduce difficulty or ask a foundation question at Beginner. Rotate where possible after an unsuccessful foundation turn. |
| Score 4–6 with missing concepts and fewer than two consecutive follow-ups | Probe a missing concept at the same difficulty. |
| Score 7–8, no actionable gap, or follow-up limit reached | Maintain difficulty and rotate topics or categories when useful. |
| Score 9–10 | Increase one level when available. |
| Skipped or unevaluated | Rotate coverage without awarding knowledge credit. |
| Question or active time limit | Complete and retain current records. |

Thresholds are configurable Python heuristics in `Policy`. Mixed interviews favor underrepresented categories. Topic selection favors topics without demonstrated coverage, then fewer question exposures. Demonstrated coverage requires an evaluation with a score of at least 7 and a nonempty demonstrated-concepts list.

```text
check the deadline and context fingerprint
select and record one deterministic decision
request one distinct question and validate it before consuming a slot
save a submitted answer once by its active question ID
evaluate against the current rubric
if time expired, retain valid feedback and complete
otherwise show Coaching feedback or advance Simulation
retry only the saved failed operation when explicitly requested
```

The monotonic clock accumulates active time and stops accumulating while paused. Checks occur at interactions and before and after logical provider operations. An evaluation that returns successfully after the deadline is retained. A late question is discarded and no slot is consumed for it.

## Phase 5 rubric and analytics methodology

Rubric v1 uses the question's concrete category, including in Mixed interviews. These configurable preparation weights are heuristics. Add a new version when changing an established definition.

| Category | Dimension weights |
| --- | --- |
| Technical | Technical accuracy 35%, relevance 20%, depth of knowledge 20%, clarity 15%, completeness 10% |
| Behavioral | Situation and task 20%, action 30%, result 25%, relevance 15%, clarity 10% |
| HR | Relevance 25%, specificity and examples 25%, clarity 20%, professional judgment 20%, completeness 10% |
| Situational | Problem understanding 20%, decision-making 30%, reasoning 25%, feasibility 15%, clarity 10% |
| Project-based | Technical understanding 25%, contribution 25%, implementation reasoning 20%, results and evaluation 20%, clarity 10% |

The backend validates exact dimension keys, finite values from 0 to 10, and weights totaling 100. It calculates `Σ(weight × dimension score) / Σ(weight)` before display rounding. For Technical scores 8, 7, 6, 9 and 10 in table order, the numerator is 775 and the overall score is **7.75/10**, or **77.5%**. A model-supplied total does not determine the score. The session mean gives each successfully evaluated question equal weight. Median, extrema, and population standard deviation use the same valid scores. No score is imputed for missing, skipped or failed evaluations.

Coverage is evaluated / presented × 100. Completion rate is (evaluated + skipped) / presented × 100. A Practice question is presented when first shown. A shown question replaced by regeneration remains a presentation. Question order follows presentation order. Topic groups normalize case and spacing, and skill groups also apply controlled aliases. Each question contributes to a single group within each breakdown. Dimension summaries group by category, version and dimension. Legacy overall-only entries do not contribute dimension values.

The preparation indicator requires five evaluations and 60% coverage by default. It applies bands below 40%, 40–59.99…%, 60–79.99…% and at least 80% to the performance percentage. Ineligible samples are preliminary. Strength and improvement heuristics use means at least 8 and below 6, respectively. Findings are counted once per evaluated question. Single-question observations are preliminary. Confirmed gaps and unassessed skills stay distinct from interview-observed gaps.

```text
capture completed session if ID is new
group evaluated scores and count unavailable statuses
identify low scores, recurring missing concepts, corrections and demonstrated strengths
rank per-topic actions by priority, supporting evaluation count and job relevance
prefer specific concept or factual-correction objectives for equally supported findings
compare only matching session types, roles, modes, starting difficulty and rubric mixes
```

Phase 4 originally used integer scores. Phase 5 permits decimals and preserves the exhaustive thresholds: at most 3, above 3 through 6, above 6 through 8, and above 8. No uncovered interval required a policy correction.

## Phase 6 persistence and invalidation

1. Resolve the authenticated token to a current owner.
2. Scope the record query to that owner and use one transaction for the write and its related rows.
3. On profile or preference edits, compare the expected revision before writing. For saved compatibility results, compare the underlying profile revision before marking results current.
4. On finalization, index the snapshot by owner and stable session ID. Preserve completed results if a retry finds the same record.
5. Reconstruct historical analytics from questions, answers and evaluation records using the Phase 5 calculations and the evaluation's stored rubric version.

No extra Groq requests are needed to retrieve history or generate reports.

## Phase 7 active operation protocol

1. Authenticate and find the owner-scoped session. Check its revision, expiration, prior operation ID and consent.
2. Claim the current revision in a short transaction with a random reservation and deadline.
3. Run the existing practice or mock transition and Groq work outside that transaction.
4. Verify the reservation and revision are still current, recheck personalization, and write the new state. Archive a completed state in the same transaction.
5. For a lost response replay the same operation ID. An explicit retry of a provider failure uses a fresh operation ID and the current revision.

A concurrent consent withdrawal changes the revision and clears the reservation so an in-flight result cannot commit. This cannot recall data already sent to the provider.

## Phase 8 interview synchronization

1. Resolve the owned session ID from the URL or current browser tab and fetch the latest server state.
2. Submit explicit operations with the current revision and an operation ID. Send evaluation consent only after candidate selection.
3. Update the query cache with committed state. Refetch on conflicts. A rejected or failed AI mutation never automatically repeats.
4. Render only fields the server permits. Treat the server timer and progression as authoritative.
