# FastAPI reference

Phase 7 provides a local development backend. Open `/docs` for the Swagger interface and `/openapi.json` for the versioned application contract. System probes live at `/health` and `/ready`. All domain routes begin with `/api/v1`.

## Browser authentication

Use credentialed fetch requests on the same site. Send `X-Interview-CSRF: 1` on every POST, PATCH, PUT and DELETE request. Browser origins must match `API_ALLOWED_ORIGINS` exactly. The login response sets a host-only HttpOnly cookie named `interview_session`, scoped to `/api/v1`. It uses `SameSite=Lax`, defaults to `Secure`, and expires after eight hours. Keep local frontend and backend hostnames consistent. An HTTP loopback server can use `API_SECURE_COOKIE=false` for local development. Login returns only the account email. Session tokens are never part of a JSON response or a URL. Local accounts are available only with `APP_AUTH_MODE=local`. Logout revokes the hashed server-side session and clears the browser cookie. Account deletion additionally requires a password and explicit confirmation.

```mermaid
sequenceDiagram
    actor B as Browser
    participant A as FastAPI
    participant U as Authentication
    participant D as Database
    B->>A: POST login with CSRF header
    A->>U: Validate credentials and throttle
    U->>D: Store hashed random token and expiration
    A-->>B: Email and HttpOnly session cookie
    B->>A: GET owned record with cookie
    A->>U: Resolve authenticated owner
    U->>D: Query live session token hash
    A->>D: Load record filtered by owner
    A-->>B: Public resource projection
```

## Endpoint groups

| Group | Methods and paths, relative to /api/v1 |
|---|---|
| Authentication | POST `/auth/register`, `/auth/login`, `/auth/logout`. GET `/auth/me`. |
| Profiles and catalog | GET, PUT, DELETE `/profile`. GET `/skills`, `/skills/categories`, `/skills/suggestions`. |
| Jobs | POST `/jobs/analyze`, `/jobs/{id}/compatibility`. GET `/jobs`, `/jobs/{id}`. DELETE `/jobs/{id}`. |
| Practice | POST `/practice/sessions`. GET and DELETE `/practice/sessions/{id}`. PATCH `/practice/sessions/{id}/draft`. POST subroutes `answer`, `skip`, `reveal`, `regenerate`, `finalize`, `retry`, `withdraw`. |
| Mock | POST `/mock/sessions`. GET `/mock/sessions/{id}` and subroute `results`. POST subroutes `answer`, `skip`, `pause`, `resume`, `end`, `next`, `retry`, `withdraw`. |
| History | GET and DELETE `/history`, `/history/{id}`. Bulk deletion requires `confirmed=true`. |
| Analytics | GET `/analytics/summary`, `/analytics/topics`, `/analytics/skills`, `/analytics/categories`, `/analytics/trends`, `/analytics/compare`. |
| Learning | GET and POST `/roadmaps`. GET and DELETE `/roadmaps/{id}`. PATCH `/roadmaps/{id}/items/{item_id}`. Roadmaps use the associated interview ID in their URL. |
| Reports | GET `/reports/{session_id}/pdf`, `/reports/{session_id}/json`. |
| Account | GET and PUT `/preferences`. GET `/account/export`. DELETE `/account`. |

Skills and health probes are public. The other record operations require the cookie. Catalog search uses `query` and optional `category`. Suggestions accept `role` and are deterministic. Custom labels are supplied in profile data. History accepts `search`, `session_type`, `category`, `difficulty`, `newest`, `offset` and `limit`. History, jobs and roadmaps cap the page size at 100. Per-session analytics accept `session_id`. Comparison accepts `first` and `second` session IDs and applies the current comparability rules. Dates are UTC.

Profile and preference writes use the returned revision for edits. Profile deletion takes its revision in the query string. For active interview mutations send the latest integer `revision` and a new UUID v4 `operation_id`. Reuse the same operation ID when replaying the same request after a network failure. Creation also requires an operation ID. While a request is running the server holds an operation reservation. After a 409, retrieve the latest state and wait if another operation is still in progress. Use a new operation ID for an explicit retry, never blindly submit an answer again after losing the response.

## Example workflow

Register and log in with `{"email":"candidate@example.invalid","password":"synthetic passphrase 2026"}`. Send the browser cookie for later requests. Create the profile with PUT `/profile` and the following body:

```json
{
  "revision": null,
  "profile": {
    "target_role": "Data Engineer",
    "experience_level": "Junior",
    "technical_skills": [{"label": "SQL"}, {"label": "Data observability"}]
  }
}
```

Start a practice session with POST `/practice/sessions`:

```json
{
  "operation_id": "304ee8c9-efc0-4ef2-aa65-3d9ee5568236",
  "configuration": {
    "target_role": "Data Engineer",
    "experience_level": "Junior",
    "category": "Technical",
    "question_count": 3,
    "use_profile": true
  },
  "consent": true
}
```

Use the returned session ID and first question ID. Submit to `/practice/sessions/{id}/answer` with `revision`, a fresh `operation_id`, `question_id`, `answer` and `consent: true`. Navigate by setting the zero-based `position` on the draft route. Finalize with the latest revision and another fresh operation ID. Retrieve `/reports/{id}/pdf` or `/reports/{id}/json`. Both send an attachment, and raw answers are excluded unless `include_answers=true`. Assessment text can contain excerpts. Account export includes saved records and excludes active drafts and credentials.

## Active state, concurrency and failures

```mermaid
stateDiagram-v2
    [*] --> Initializing
    Initializing --> AwaitingAnswer: Generate
    Initializing --> RecoverableError: AI failure
    AwaitingAnswer --> EvaluatingAnswer: Submit
    AwaitingAnswer --> Selecting: Skip
    EvaluatingAnswer --> Selecting: Evaluate
    EvaluatingAnswer --> RecoverableError: AI failure
    Selecting --> AwaitingAnswer: Next question
    RecoverableError --> AwaitingAnswer: Retry question
    RecoverableError --> Selecting: Retry evaluation
    AwaitingAnswer --> Paused
    Paused --> AwaitingAnswer
    Selecting --> Completed: Budget reached
    AwaitingAnswer --> Completed: End or time limit
```

A short database transaction authenticates the owner, checks the revision and claims an operation. The synchronous HTTP handler runs Groq through the existing services outside that transaction, in FastAPI's worker thread pool. A second transaction checks the reservation and revision, commits the result and archives any completed session atomically. The active record contains validated configuration and state, profile revision and context fingerprint, and the selected job identifier. Changing or deleting authorized personalization prevents further AI use. The withdrawal endpoint explicitly prevents future calls for that session. Requests already accepted by an external provider cannot be recalled.

Uncompleted sessions are available for 24 hours from creation. Expired rows are inaccessible, and starting an interview prunes the owner's expired rows. Operators can remove expired rows separately for users who never return. On process interruption, the reservation expires after one hour. Mock timing uses UTC epoch seconds to survive process restarts. Time limits are checked by requests, including state retrieval, without a background scheduler. Practice recovery refetches state after an error. If initial generation failed before returning the ID, replay creation with the original operation ID, then use `retry`. If an answer or regeneration failed in an existing practice session, get the latest revision and submit the intended operation again. Mock recoverable provider errors return the current public state with a retry action, which preserves the operation needed to resume. Dedicated active Simulation responses omit evaluations, reference answers, rubric metadata and provider failures. Completed records are visible through results and history.

The AI quota is 20 endpoint operations per account per fixed five-minute window. Job analysis creates a new record for each successful explicit request. Interview operation reservations prevent concurrent committed results and immediate duplicate submissions. External provider calls can be repeated after process failure or reservation expiry. The same Groq request timeout and bounded retry configuration apply as in Streamlit. Write requests have a 256 KiB write-body limit.

Errors use `{"error":{"code":"conflict","message":"Reload the current revision."}}`. Error statuses include 400 for invalid transitions, 401 for authentication, 403 for browser request checks, 404 for unavailable or unowned records, 409 for stale revisions or busy state, 413 for size limits, 422 for malformed inputs, 429 for quotas, 502 for provider failures, 503 for unavailable storage or configuration, and 504 for upstream timeouts. Response bodies omit user inputs and provider exception details. HTTPS, production identity, shared deployment policy and live PostgreSQL checks remain release prerequisites.

## Phase 8 client contract addition

Each public active turn includes a zero-based position in the full question list. The client uses it to select the current turn when the server omits unvisited questions. Active Simulation feedback fields remain excluded.

## Managed identity operations

The local API retains the previous account operations and adds `GET /auth/mode`, `POST /auth/recover`, `POST /auth/verify` and `POST /auth/refresh` under `/api/v1`. Recovery takes an email. Verification takes a one-time hash, `email` or `recovery` kind, and a new password for recovery. Refresh uses the opaque cookie and the existing CSRF header. Frontend GET requests can retry once after successful refresh. Writes do not automatically repeat. Production suppresses interactive API documentation and rejects private HTTP requests. See [production readiness](PRODUCTION_READINESS.md).
