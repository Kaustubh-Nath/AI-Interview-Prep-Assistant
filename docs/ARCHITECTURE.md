# Architecture

## Current Phase 2 architecture

```mermaid
flowchart LR
    A[Manual profile editor] --> B[Local Pydantic validation and skill normalization]
    B --> C[Confirmed CandidateContext in session]
    D[Optional job description] --> E[Consent and contact redaction]
    E --> F[Existing Groq client and local JobContext validation]
    F --> G[Verified job requirements in session]
    C --> H[Deterministic matching]
    G --> H
    H --> I[Assessment coverage, compatibility and interview focus]
    J[Interview Practice] --> K[Existing question generation, JSON download and answer evaluation]
```

Profile creation and matching run locally. The job analysis action sends only the reviewed job description to Groq, and Interview Practice sends the inputs needed for its own actions. A changed confirmed profile or edited posting invalidates the match. Earlier resume architectures below describe discontinued work.


## Phase 0 baseline

[app.py](../app.py) owned rendering, API error messages and JSON parsing. [prompts.py](../prompts.py) built request text. The legacy Groq helper created its SDK client at import time and hardcoded the selected model. See the [Phase 0 audit](AUDIT.md) for the initial working tree and weaknesses.

## Phase 1 request flow

1. [app.py](../app.py) collects input, loads configuration on submission and opens a request-scoped Groq client.
2. The [question generator](../services/question_generator.py) or [answer evaluator](../services/answer_evaluator.py) builds the request using the versioned templates in [prompts.py](../prompts.py). User input is encoded as JSON within the prompt and the system message identifies it as untrusted data.
3. [core/llm_client.py](../core/llm_client.py) calls Groq chat completions and checks that a complete assistant message was returned.
4. [core/validators.py](../core/validators.py) accepts plain JSON or a single enclosing Markdown fence, then validates it against [models/schemas.py](../models/schemas.py).
5. Streamlit receives validated objects for rendering and JSON export. Controlled failures use the safe messages in [core/exceptions.py](../core/exceptions.py).

The question schema requires exactly three question objects. Evaluation requires the existing feedback fields and an integer score from 0 through 10. Both reject unexpected fields. The default model is the working-tree baseline, `openai/gpt-oss-120b`. [Groq model reference](https://console.groq.com/docs/model/openai/gpt-oss-120b)

## Operational decisions

- [config/settings.py](../config/settings.py) resolves root-level Streamlit secrets, environment variables, then the project dotenv file. Missing configuration is surfaced when a user submits an action.
- The SDK has zero automatic retries. Application retries cover connection failures, timeouts, rate limits and server errors with exponential backoff. There are at most three attempts by default, with a 20-second SDK timeout per attempt and an eight-second backoff cap. If a numeric `Retry-After` requests a longer wait, the request ends with a controlled error.
- [core/logger.py](../core/logger.py) records fixed failure categories, HTTP status and attempt number. SDK debug logging is suppressed. The app does not log keys, prompts, response bodies or validation input.
- The model receives the material submitted for the current action. Model instructions are a prompt-injection mitigation. The model has no app tools or database access. Variables interpolated into HTML cards are escaped.
- No persistence is introduced. Results remain tied to the current Streamlit run and can clear on other interactions. The question download avoids triggering a rerun. Provider access and account limits remain deployment-specific.

## Historical Phase 2 candidate intelligence

The interview workspace keeps its existing Phase 1 request path. A separate candidate workspace holds drafts, validated analysis and confirmed profile objects in Streamlit session state. API actions still call the single Groq transport.

```mermaid
flowchart LR
    UI[Candidate workspace] --> Parser[Bounded PDF or DOCX extraction]
    UI --> Inputs[Manual profile or pasted text]
    Parser --> Review[Review and redaction]
    Inputs --> Review
    Review --> Consent[Explicit analysis action]
    Consent --> Groq[Existing Groq client]
    Groq --> Validate[Pydantic and source quote verification]
    Validate --> Session[Session state]
    Inputs --> Confirm[Candidate confirmation]
    Session --> Confirm
    Confirm --> Match[Deterministic matcher]
    Session --> Match
    Match --> Report[Components, coverage and focus]
```

```mermaid
sequenceDiagram
    actor Candidate
    participant UI as Streamlit
    participant State as Session state
    participant API as Groq
    Candidate->>UI: Review text and consent
    UI->>UI: Redact contact data and fingerprint content
    alt New successful request needed
        UI->>API: Submit only redacted text
        API-->>UI: Structured claims and quotes
        UI->>UI: Validate response and quotes
        UI->>State: Save result and fingerprint
    else Unchanged input
        UI->>State: Read existing result
    end
    Candidate->>UI: Confirm profile and calculate match
    UI->>State: Save deterministic comparison
    Candidate->>UI: Change job text or confirm different profile
    UI->>State: Invalidate stale comparison
```

Document bytes remain in the uploader session and are handled in memory. The app does not create a database or persist files. Clearing removes state from the current application session. Provider retention follows Groq’s policies. The quote check verifies the presence of evidence in submitted text. Confirmation, qualification ambiguity rules and explicit scoring eligibility handle the remaining uncertainty. See [ALGORITHMS.md](ALGORITHMS.md).

## Historical Phase 2 hybrid resume extraction

```mermaid
flowchart LR
    A[Reviewed and redacted resume] --> B[Python passage index]
    B --> C[Overlapping sections with stable IDs]
    C --> D[Groq semantic classification]
    D --> E[Pydantic reference response]
    E --> F[Scope, word range and provenance checks]
    F --> G[Deterministic label and quote retrieval]
    B --> G
    G --> H[SourceClaim validation and overlap merge]
    H --> I[Candidate reviews evidence and confirms profile]
    I --> J[Existing job matcher]
    E -. sanitized errors .-> D
    F -. at most one regeneration .-> D
```

The previous provider schema accepted generated labels and quotes. The resume-only provider contract now returns selectors. Job analysis and the interview request paths continue to use their original contracts. The candidate model retains the primary quote and optional supporting excerpts. Each request uses the existing centralized Groq client.
