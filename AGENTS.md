# Repository guidance

- Inspect the current working tree and preserve user changes. Implement only the authorized phase. Obtain explicit approval before committing, pushing, merging or deploying.
- Candidate profiles are manual, candidate-confirmed and validated locally. Job description analysis is optional. Resume uploading, parsing and extraction are out of scope.
- Keep model calls in the centralized Groq client. Validate structured responses with Pydantic, retain job source quote checks and mock external calls in tests. Keep secrets and candidate or job content out of logs.
- Run the requested regression suite and report actual results. Distinguish mocked verification, user-confirmed live results and pending checks.
- Maintain the academic record under `docs/`. Record requirements, implementation, architecture and data flow, algorithms, decisions, actual tests, problems and solutions, limitations, privacy and the changelog. Preserve historical entries when scope changes.
