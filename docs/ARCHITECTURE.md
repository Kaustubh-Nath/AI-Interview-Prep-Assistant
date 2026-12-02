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

## Phase 3 Practice Studio

```mermaid
flowchart LR
    A[Practice configuration] --> B[Validate settings]
    C[Confirmed profile and analyzed job] --> D[Opt-in context builder]
    B --> E[Question service]
    D --> E
    E --> F[Shared Groq client]
    F --> G[Validate structure, count and uniqueness]
    G --> H[Practice session in Streamlit]
    H --> I[One question and answer draft]
    I --> J[Evaluation service with question rubric]
    J --> F
    F --> K[Validated practice feedback]
    K --> H
```

```mermaid
stateDiagram-v2
    [*] --> Configure
    Configure --> Active: Start and generation succeeds
    Active --> Active: Navigate, skip, reveal or evaluate
    Active --> Active: Replace unanswered questions after validation
    Active --> Active: Failed request preserves existing work
    Active --> Active: Explicit start replaces session after generation succeeds
    Active --> Configure: Clear practice session
```

Candidate Intelligence, quick question generation and standalone evaluation retain their original paths. The studio has its own session keys and can run without candidate or job data. It stores the session configuration and a context fingerprint and rebuilds an opted-in payload from current inputs when needed.

## Phase 3.1 skill catalog

Candidate Intelligence reads curated catalog options and role mappings locally. The selector merges custom input into the same draft skill collections as catalog choices. Confirmation updates CandidateContext, invalidates outdated job matching and participates in the existing Studio context checks.

## Phase 4 adaptive mock interview

```mermaid
flowchart LR
    UI[Mock Interview workspace] --> S[Monotonic clock and validated session]
    S --> P[Deterministic policy]
    P --> Q[Shared question service]
    UI --> E[Shared rubric evaluator]
    Q --> G[Central Groq client]
    E --> G
    Q --> S
    E --> S
    S --> UI
    S --> T[Completed summary and transcript]
```

```mermaid
stateDiagram-v2
    [*] --> Initializing
    Initializing --> Generating
    Generating --> Awaiting
    Generating --> Error
    Awaiting --> Evaluating
    Awaiting --> Selecting: Skip
    Evaluating --> Selecting: Valid feedback
    Evaluating --> Error
    Selecting --> Generating
    Error --> Generating: Retry question
    Error --> Evaluating: Retry saved answer
    Awaiting --> Paused
    Selecting --> Paused
    Error --> Paused
    Paused --> Awaiting: Resume previous state
    Paused --> Selecting: Resume previous state
    Paused --> Error: Resume previous state
    Selecting --> Completed: Budget exhausted
    Awaiting --> Completed: End or deadline
    Generating --> Completed: Deadline
    Evaluating --> Completed: Deadline
```

```mermaid
flowchart TD
    A[Start with explicit configuration] --> B[Generate one question]
    B --> C[Submit or skip]
    C -->|Submit| D[Evaluate against the rubric]
    C -->|Skip| E[Check remaining budget]
    D --> E
    E -->|Available| F[Select difficulty, topic and strategy]
    F --> B
    E -->|Exhausted| G[Show summary and export]
```

Coaching pauses between evaluated turns for review. Simulation advances after evaluation and keeps results hidden while active. The diagrams show the primary transitions. Manual end and checked expiry can also terminate any active state. State and transcripts remain session-local.

## Phase 5 performance analytics

```mermaid
flowchart LR
    A[Practice or Mock answer] --> B[Existing Groq evaluator]
    B --> C[Validated dimension assessments]
    C --> D[Python weighted score]
    D --> E[Session-local turns]
    E --> F[Completed or finalized session snapshot]
    F --> G[Performance Analytics]
    G --> H[Plotly breakdowns and local metrics]
    G --> I[Findings and learning roadmap]
    G --> J[PDF and JSON]
```

```mermaid
flowchart TD
    S[Workspace rerun] --> A{Completed or finalized?}
    A -->|Yes| B[Archive unique session ID]
    A -->|No| C[Keep active or Simulation data private]
    B --> D[Select a history session and filters]
    D --> E[Calculate statistics and coverage]
    E --> F[Compare comparable sessions and build roadmap]
    F --> G{Include submitted answers?}
    G -->|Explicit opt-in| H[Generate detailed exports in memory]
    G -->|Default| I[Generate summary exports in memory]
```

Snapshots are independent of the live interview objects. A history clear keeps session-ID markers for the current Streamlit session so cleared entries do not reappear on rerun. Legacy scores remain overall-only. No analytics path sends data to Groq.

## Proposed API and professional frontend

The current implementation runs in Streamlit. The diagram below is a proposal for Phases 6 through 10.

```mermaid
flowchart LR
    B[Proposed React and TypeScript frontend] --> A[Proposed FastAPI REST adapter]
    S[Streamlit development and testing interface] --> L[Reusable Python services]
    A --> L
    L --> D[Proposed authenticated storage]
    L --> G[Server-side Groq client]
```

During Phase 5 and the future Phase 6, keep evaluation, analytics, reporting, candidate management and interview orchestration reusable outside Streamlit wherever practical. Keep widget rendering and session-state access at the interface boundary. Service entry points should take explicit, validated inputs and return structured results or report bytes. Where persistence or identity is needed in Phase 6, make those dependencies explicit so the future API can supply them without embedding Streamlit behavior in business logic.

Phase 7 proposes REST adapters for these service areas with server-side validation, authentication and authorization. Phase 8 proposes a browser client built with React, TypeScript, Vite and Tailwind CSS, using UI libraries chosen during that phase. Streamlit can remain available for development and regression checks. Phase 9 integrates and hardens the system before Phase 10 deploys it.

The proposed browser client calls the application API. Groq requests stay behind the server-side client, and Groq credentials must never be included in frontend configuration, browser bundles, API responses or client logs.

## Phase 6 persistence boundary

```mermaid
flowchart LR
  UI[Streamlit adapters] --> Auth[Authentication service]
  UI --> P[Persistence service]
  P --> Auth
  P --> Repo[Owner-scoped repository]
  Repo --> Session[Explicit SQLAlchemy transaction]
  Auth --> Session
  Session --> DB[(SQLite or configured PostgreSQL)]
  P --> Analysis[Existing analytics and report services]
```

The database owns saved records. Streamlit owns widget state, consent and active workflows. Finalized snapshots are validated before recording. PostgreSQL is a configurable target. Production OIDC, FastAPI and React remain later-phase work. See [database design](DATABASE_DESIGN.md).

## Phase 7 server boundary

```mermaid
flowchart LR
    Browser[Browser client] --> HTTP[FastAPI /api/v1]
    HTTP --> Authentication[Existing authentication]
    HTTP --> Existing[Existing domain services]
    HTTP --> Active[Active interview service]
    Active --> Store[(Versioned database state)]
    Active --> Existing
    Existing --> Groq[Centralized Groq client]
    Existing --> Saved[(Owned interviews and reports)]
    Streamlit --> Existing
```

HTTP handlers are synchronous and use the framework's worker threads for database and Groq calls. The ownership and transaction boundaries remain reusable outside Streamlit, and HTTP response models control which fields each client can see. React remains proposed. [API reference](API_REFERENCE.md)

## Phase 8 client boundary

React Router provides shared public and authenticated navigation. Feature pages use TanStack Query and a typed fetch client. The browser receives public API responses while FastAPI controls authorization, interview state, adaptive decisions and provider calls. Vite uses a same-host development proxy. Streamlit remains a separate interface. [Frontend design and component flow](FRONTEND_DESIGN.md)

## Phase 9 release boundary

Production is proposed as a same-origin browser-to-API proxy. Managed identity will resolve to internal owners after provider approval. Until then, the FastAPI production mode rejects startup and the existing Argon2id login is for local development. Private API responses have a restrictive CSP and no-store behavior. See [production readiness](PRODUCTION_READINESS.md).

## Final sprint managed identity

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant S as Supabase Auth
    participant D as Application database
    B->>A: Same-origin login with CSRF header
    A->>S: Password exchange and authenticated User check
    S-->>A: Verified user and provider credentials
    A->>D: Resolve stable owner and store encrypted provider session
    A-->>B: Opaque Secure HttpOnly application cookie
    B->>A: Owner-scoped interview and history requests
    A->>D: Verify the opaque session and authorize the owner
```

Production startup checks managed auth, verified PostgreSQL TLS, private schema access and migration state. Supabase email and HTTPS behavior are pending live staging checks. [Deployment handoff](PRODUCTION_READINESS.md)
