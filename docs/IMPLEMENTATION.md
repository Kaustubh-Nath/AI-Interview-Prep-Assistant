# Implementation

## Historical Phase 2 objectives and requirements

| Requirement | Implementation |
| --- | --- |
| Candidate profile | Manual or resume-assisted, editable and confirmed before use. Stores contact-free facts with optional session-only name and original evidence. |
| Resume parsing | PDF and DOCX extraction in memory, configurable byte, page, archive and character budgets, signature checks and controlled errors. |
| Resume and job analysis | Existing Groq transport, versioned prompts, Pydantic schemas, verified source quotes and explicit provenance. |
| Matching and preparation | Deterministic skill normalization and evidence-weighted scoring, component breakdowns and ranked interview focus. |
| Reliability | Session state retains submitted results, clears stale comparisons and prevents repeated successful submissions of unchanged text. |
| Privacy | Explicit consent, contact redaction, protected criteria excluded, no app persistence and a clear-session action. |
| Compatibility | Python 3.12 and Streamlit with the existing Phase 1 interview entry point preserved. |

## Implementation files

- [app.py](../app.py) routes between interview practice and candidate intelligence. [Candidate intelligence UI](../ui/candidate_intelligence.py) owns session state and explicit submission controls.
- [settings.py](../config/settings.py) defines resume budgets. `resume_parser.py` (retired) processes uploaded bytes. [text.py](../core/text.py) normalizes text and redacts common identifiers.
- [intelligence.py](../models/intelligence.py) defines the reusable profile, evidence, job and score models. [prompts.py](../prompts.py), [validators.py](../core/validators.py), `resume_analyzer.py` (retired) and [job_analyzer.py](../services/job_analyzer.py) implement extraction and verification over the existing Groq client.
- [skill_normalizer.py](../services/skill_normalizer.py) and [skill_matcher.py](../services/skill_matcher.py) implement aliases, scoring and recommendations. Four new test files exercise Phase 2. No files were removed in this phase.

## Libraries

PyMuPDF reads PDF pages and distinguishes encrypted, damaged and image-only inputs. python-docx reads Word paragraphs and tables. Python’s zipfile module checks the DOCX container before parsing. Pydantic validates the shared data contracts, Groq provides the existing text-analysis API, Streamlit provides session state and pytest runs synthetic fixtures and mocked integrations.

## Historical hybrid resume implementation

- `services/resume_source.py` indexes source slices and constructs overlapping request sections. `models/resume_references.py` defines the strict wire schema.
- `services/resume_analyzer.py` validates references and reconstructs primary and supporting evidence in Python. `models/intelligence.py` retains supplementary evidence without changing the job claim schema.
- `prompts.py` asks Groq to classify references. `core/validators.py` verifies reconstructed primary and supporting quotes. The candidate workspace displays both and requires profile confirmation before matching.
- The source index and API payloads exist in memory only. No new libraries were added.

## Revised Phase 2 implementation

The manual editor collects a required target role, experience level and technical skills. Optional fields cover education, interpersonal skills, employment and internships, projects and technologies, certifications, achievements, target company and preferred interview topics. Repeatable education, employment, project and certification inputs support add and remove actions. Confirmed gaps and scoped experience remain separate assessment inputs.

The existing Pydantic candidate model validates the profile and uses controlled skill aliases. Project technologies remain contextual. They do not automatically establish a separately declared skill. Candidate records carry confirmation provenance without supporting quote fields. Job requirements retain their distinct source quotes and validation.

Removed the upload, parser, classification, source-index and reconstruction paths, along with their UI, parser configuration, provider options and tests. PyMuPDF and python-docx were removed from runtime requirements. Development requirements continue to include the runtime requirements and testing tools.
