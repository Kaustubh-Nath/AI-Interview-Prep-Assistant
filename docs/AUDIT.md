# Phase 0 repository audit

The inspected working tree had changes in [app.py](../app.py), `gemini_helper.py` (Phase 0 snapshot) and [README.md](../README.md). Those changes already included a Groq model migration and basic HTTP error messages.

| Source at audit | Finding |
| --- | --- |
| [app.py](../app.py) | Streamlit renders question generation, JSON download and answer evaluation. It also handles provider failures, strips Markdown fences and parses raw JSON. Evaluation parsing and both response shapes lack validation. |
| [gemini_helper.py](../gemini_helper.py) | Despite its name, this module uses Groq. It creates a client at import time and hardcodes the model. It has no application-specific timeout or retry policy. |
| [prompts.py](../prompts.py) | Existing prompts define three question objects and one evaluation object, including technical accuracy and a score. |
| [requirements.txt](../requirements.txt) | Runtime dependencies are declared in a UTF-16 file. No direct validation or test dependency is declared. |
| [.gitignore](../.gitignore) | Local dotenv credentials and the virtual environment are ignored. Streamlit secrets are not covered. |

There was no test suite, persistence layer or CI workflow. Questions and evaluations were rendered on the submission run. The reported traceback omitted the provider error body. Groq's documented August 2026 Llama retirement makes model availability a likely cause for affected accounts.

The local virtual environment referenced a missing Python installation during the earlier troubleshooting pass.
