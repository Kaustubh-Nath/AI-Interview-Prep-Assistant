# Phase 6 database design

## Configuration and transactions

SQLAlchemy 2.x uses a centralized engine and creates a fresh session for each transaction. SQLite defaults to `.local-data/interview.sqlite3` and enables foreign keys on every connection. PostgreSQL uses the psycopg driver and a configured `DATABASE_URL`. An explicit database URL is authoritative. A connection error does not switch engines. Database errors are mapped to controlled messages, and SQL parameter logging is disabled.

Alembic owns schema changes. The app checks the database revision before serving authenticated workflows. A transaction commits an entire profile edit, finalized interview, or account deletion. Any failure rolls it back. Profile and preference writes compare expected revisions. Roadmap changes compare item revisions. Interview inserts are idempotent per owner and stable session ID.

## Entity relationships

```mermaid
erDiagram
    USERS ||--o{ AUTH_SESSIONS : authorizes
    USERS ||--o| CANDIDATE_PROFILES : confirms
    USERS ||--o| USER_PREFERENCES : configures
    CANDIDATE_PROFILES ||--o{ PROFILE_DETAILS : contains
    USERS ||--o{ JOBS : saves
    JOBS ||--o{ JOB_SKILLS : requires
    JOBS ||--o| COMPATIBILITY_ASSESSMENTS : compares
    USERS ||--o{ INTERVIEWS : owns
    INTERVIEWS ||--o{ INTERVIEW_QUESTIONS : presents
    INTERVIEW_QUESTIONS ||--|| CANDIDATE_ANSWERS : records_status
    CANDIDATE_ANSWERS ||--o| EVALUATIONS : evaluates
    EVALUATIONS ||--o{ EVALUATION_DIMENSIONS : assesses
    INTERVIEWS ||--o| ROADMAPS : supports
    ROADMAPS ||--o{ ROADMAP_ITEMS : contains
```

Authentication attempt buckets are independent, short-lived rate-limit records keyed by operation and a global or hashed account bucket.

| Table | Primary key and relationships | Stored facts and constraints |
| --- | --- | --- |
| users | id | Unique normalized email, Argon2id hash and UTC timestamps. |
| auth_sessions | token_hash; owner FK | Expiry indexed. Revocation deletes the token hash. |
| auth_attempt_buckets | key and window | Positive attempt count; window index supports pruning. |
| candidate_profiles | owner FK as PK | Role, level, scope, months within its range, revision and profile options. |
| profile_details | id; profile FK | Kind, label, optional detail fields and unique kind/position per profile. |
| jobs | id; owner FK | Pasted description, extracted job metadata, timestamp and analysis version. |
| job_skills | id; job FK | Required/preferred flag, normalized domain fields and supporting quote. Unique flag/position per job. |
| compatibility_assessments | job FK as PK | Score and coverage in range, source profile revision and versioned comparison findings. |
| interviews | id; owner FK | Completed or finalized status, role, configuration, timing, decisions and a context fingerprint. Owner/time/id index supports history paging. |
| interview_questions | id; interview FK | Unique source question key and presentation position per interview. Question text, topic, category and rubric criteria. |
| candidate_answers | question FK as PK | Submitted text, if any, and one of Evaluated, Skipped, Unanswered, Failed or Unevaluated. |
| evaluations | id; unique answer FK | Overall score from 0 to 10, rubric version, evaluation timestamp when known and versioned feedback. |
| evaluation_dimensions | evaluation FK and dimension name | Score from 0 to 10, weight from 1 to 100 and supporting explanation. Legacy evaluations have no rows. |
| roadmaps | id; unique interview FK | One saved roadmap per completed session. |
| roadmap_items | id; roadmap FK | Unique position, bounded priority/status values, evidence, objective, activity, criterion and revision. |
| user_preferences | owner FK as PK | Validated settings, revision and data version. Consent is requested separately. |

Owned root records have an indexed owner column where practical. Children inherit ownership through their foreign-key chain. All foreign keys have explicit delete cascades. A token is resolved within the same transaction as each owner-scoped operation. Requests never supply an authoritative user ID. A missing record and one held by another account have the same interface result.

## Normalization and snapshots

Account attributes depend on account ID, stable record attributes depend on record ID, and rubric dimension facts depend on evaluation ID plus dimension name. One-to-many facts have separate rows rather than repeated columns. For example, assessments have one row per evaluation and dimensions are children, while job skills are separate rows with independent required/preferred membership. These structures target third normal form for the queryable relationships.

JSON preserves bounded application structures whose internal format is naturally versioned, such as optional background fields, parsed job context, question rubrics, interview decisions, preferences and feedback lists. The profile, job and interview schemas separate large content and repeated child items. A saved compatibility snapshot intentionally retains its profile revision and results, since a later profile would change the calculation. Analytics and reports are computed from questions and evaluations, with no summary tables containing duplicate metrics.

UTC-aware timestamps are stored through a portable SQLAlchemy type that restores UTC information on SQLite. Legacy feedback without a known evaluation timestamp or dimensions retains null values. Historical weights and version references are stored so the registry can interpret earlier evaluations without applying a newer rubric.

## Authentication and data lifecycle

```mermaid
flowchart TD
    R[Register locally] --> H[Throttle and hash password with Argon2id]
    H --> U[Store account]
    L[Sign in] --> V[Throttle and verify credentials]
    V -->|Valid| T[Issue random token and store its hash with expiry]
    V -->|Failure| E[Generic failure]
    T --> S[Store token in Streamlit session state]
    S --> O[Resolve owner inside database transaction]
    O --> Q[Run only owner-scoped repository operation]
    S --> X[Sign out or expire]
    X --> C[Clear temporary state and revoke token on logout]
    S --> D[Confirm account deletion and re-enter password]
    D --> Z[Delete account and cascade its records and tokens]
```

Local mode is opt-in for private development. Production should use a managed OpenID Connect provider with issuer, audience, signature and expiry validation, stable subject mapping, and verified recovery. Streamlit has a provider-based development adapter option. FastAPI and React can later use the same application ownership model behind a production identity adapter. Phase 6 implements neither that adapter nor frontend authentication. [Streamlit OIDC documentation](https://docs.streamlit.io/develop/concepts/connections/authentication)

Argon2id uses the maintained argon2-cffi PasswordHasher. Passwords must contain 12 to 512 characters. Fixed five-minute windows allow five attempts per normalized account bucket and 60 per action globally. Authentication tokens come from a cryptographic source, have eight-hour expiry by default, and only their SHA-256 digests are stored. Password hashes and token digests are excluded from personal export. [Argon2-cffi PasswordHasher reference](https://argon2-cffi.readthedocs.io/en/stable/api.html#argon2.PasswordHasher)

The database is authoritative for saved records. The app keeps active workflows, drafts and pending writes in Streamlit memory, and clears user state on logout or expiry. Unsaved drafts are not restored after reconnecting. Public production requires a managed provider, verified email and recovery, HTTPS, verified PostgreSQL TLS, restricted credentials, encryption at rest, encrypted backups, data retention procedures and deployment security review. Account deletion removes live database records, which may still remain in backups until their scheduled expiry. Local SQLite relies on host filesystem protection.

## Phase 7 active interviews

The `phase7_0001` migration adds `active_interviews`. A user owns zero or more active interviews. The owner foreign key cascades on account deletion. The primary key identifies an interview, which uses a stable ID for subsequent archival. The indexed expiration timestamp determines active availability. An integer revision, operation token and expiring lease guard concurrent edits. A versioned JSON document stores active workflow fields that differ between Practice and Mock, and finalized records reuse the normalized Phase 6 tables. Deleting finalized history also removes its active copy when present.

## Managed identity migration

`phase9_0001` adds a nullable unique managed subject to `users` and an encrypted provider-session field to `auth_sessions`. The SQLite migration uses additive column and index operations to avoid rebuilding the owner table and disturbing cascades. PostgreSQL configuration can place application tables in a private `interviewai` schema. Supabase-managed Auth tables are outside Alembic's scope. The live integration fixture creates and removes only its generated application schema after TLS verification.
