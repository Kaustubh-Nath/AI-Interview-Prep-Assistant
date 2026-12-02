# Phase 9 release preparation

## Local Windows setup

The legacy `venv` references a per-user base Python path that could not be resolved at the start of this phase. Keep that environment for recovery. The replacement is `.venv` using CPython 3.12.10. A conventional installed Python 3.12 also works.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install 'pip>=26.2,<27'
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m alembic upgrade head
$env:APP_ENV = "development"
$env:APP_AUTH_MODE = "local"
$env:API_SECURE_COOKIE = "false"
$env:API_ALLOWED_ORIGINS = "http://127.0.0.1:5173"
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Use the existing `.env` or a server-side environment to supply `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_TIMEOUT_SECONDS` and `GROQ_MAX_ATTEMPTS`. Run migrations against the intended database only. The default development database is SQLite in `.local-data`. For an isolated verification run, set `DATABASE_URL` to a new disposable SQLite file before running migrations and starting the server. The replacement environment in this workspace was created from the Python Software Foundation's [Windows NuGet package](https://www.nuget.org/packages/python/3.12.10). On a host with that package extracted, use its `tools/python.exe -m venv .venv` in place of `py -3.12 -m venv .venv`.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --strictPort
```

Use the same loopback hostname throughout. For occupied ports, set `API_PROXY_TARGET` in the frontend terminal and set `API_ALLOWED_ORIGINS` to the actual frontend origin in the backend terminal. Streamlit remains available independently via `.\.venv\Scripts\python.exe -m streamlit run app.py`.

## PostgreSQL verification

For an owner-approved provider, create a **fresh disposable** database named `interviewai_test_phase9`, configure the provider's TLS connection parameters, then set `PHASE9_POSTGRES_TEST_URL` to its `postgresql+psycopg://` URL in an environment variable. Use a direct or compatible session-pooler connection for migrations. Do not point the test at an existing staging, production or personal database. The test rejects databases with existing tables.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_phase9_postgresql.py
```

A developer with an existing Docker installation can use a disposable loopback instance. This generates a throwaway password in the shell.

```powershell
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString("N")
docker run --name interviewai-phase9-pg --rm -d -p 127.0.0.1:55432:5432 -e POSTGRES_PASSWORD -e POSTGRES_DB=interviewai_test_phase9 postgres:17
docker exec interviewai-phase9-pg pg_isready -U postgres -d interviewai_test_phase9
$env:PHASE9_POSTGRES_TEST_URL = "postgresql+psycopg://postgres:$($env:POSTGRES_PASSWORD)@127.0.0.1:55432/interviewai_test_phase9"
.\.venv\Scripts\python.exe -m pytest -q tests/test_phase9_postgresql.py
docker stop interviewai-phase9-pg
Remove-Item Env:PHASE9_POSTGRES_TEST_URL, Env:POSTGRES_PASSWORD
```

The opt-in test covers migrations, drift, scoped persistence, rollback, constraints, pool checkout release and account deletion. PostgreSQL concurrency and network failure recovery require additional runs on the selected topology. No SQLite records are copied. For a managed staging workflow, use a direct or provider-approved session connection for migrations and test TLS certificate verification and pool limits with the actual backend host. See [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres) and [Neon connection strings](https://neon.com/docs/connect/connect-from-any-app).

## Managed identity decision

| Candidate | Fit and limitations to verify |
| --- | --- |
| Auth0 | Hosted account flows with OIDC, email verification and password recovery. The published free plan lists up to 25,000 monthly active users and basic attack protection. Confirm custom domain conditions and account lifecycle or export requirements. [Auth0 pricing](https://auth0.com/pricing) |
| Supabase Auth | Can issue OIDC tokens and can share the database vendor if selected. The published free plan lists 50,000 monthly active users, an OAuth server and custom SMTP, with no provider session timeout feature. Confirm email delivery, recovery, privacy and account deletion behavior. [Supabase OIDC](https://supabase.com/docs/guides/auth/oauth-server) ? [Supabase plans](https://supabase.com/pricing) |

Use a backend-owned OIDC Authorization Code flow with PKCE, nonce and state. Validate the token signature against the issuer's keys, exact issuer, audience, expiry, nonce and verified email as required. Map the stable issuer and subject pair to an existing internal owner ID after an explicit linking flow. Never link accounts solely by a matching email or expose provider secrets or tokens to React. Issue a first-party revocable session only after successful validation. The local Argon2id path remains for development. `APP_ENV=production` currently fails closed at API startup pending provider selection and implementation.

## Proposed deployment and rollback

The proposed topology is Vercel static React assets on the public hostname, a same-origin `/api/v1` rewrite to a Render-hosted FastAPI instance, a private TLS PostgreSQL connection, and backend-only Groq plus managed identity. No service has been provisioned. On Vercel, build from `frontend/` using `npm ci` and `npm run build`, publish `dist/`, keep `VITE_API_BASE_URL` at `/api/v1`, place the approved API rewrite before the SPA fallback, and ensure the CDN does not cache authenticated responses. [Vercel rewrites](https://vercel.com/docs/routing/rewrites)

For Render after managed identity integration, install `requirements.txt` using a supported patched Python 3.12 runtime and use `python -m uvicorn api.main:app --host 0.0.0.0 --port $PORT --no-access-log` in its Linux shell. Keep application access logs off unless request paths and metadata are redacted. Route a readiness probe to `/ready` and a liveness probe to `/health`. Store database URLs, TLS configuration, Groq credentials and future identity credentials only in backend secrets. Use `APP_ENV=production`, a strict public HTTPS origin allowlist and `API_SECURE_COOKIE=true`. Configure secure cookie defaults and HSTS at the verified HTTPS edge. The present API intentionally rejects production startup.

For frontend HTML, stage a policy such as `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`. The style directive permits existing inline chart styles. Start in report-only mode on the actual preview host and tighten after inspecting violations. Test ordinary routes, the SPA fallback, cookies and downloads under HTTPS. API responses already apply no-store and a separate restrictive API CSP in local tests. Preserve HTTPS-only production behavior even when troubleshooting cross-origin requests.

Before release, take a PostgreSQL backup and verify a restore in a disposable database. Run `alembic upgrade head` as a controlled, single-writer migration step and `alembic check` against the migrated test schema. Keep the previous frontend and API revisions available. Roll back both artifacts together where endpoint compatibility requires it. For incompatible data migrations, restore a tested snapshot or use a reviewed forward repair before reopening writes. Never downgrade or restore over live data without a separate operational decision.

## Release gates and residual risks

| Severity | Gate |
| --- | --- |
| High | Approve and integrate managed identity. Verify expired and revoked sessions, token validation and account recovery on staging. |
| High | Run real PostgreSQL migration, isolation, concurrency, network recovery and backup/restore tests on an approved disposable instance. |
| High | Verify HTTPS, proxy forwarding, cache behavior, cookie attributes, CORS, CSP and account deletion in the actual staging topology. |
| Medium | Recheck Groq quota, timeout and invalid-response recovery. Confirm completed data survives interruption. Treat AI input as untrusted and keep provider and consent boundaries explicit. |
| Medium | Complete broader accessibility and owner visual acceptance before archiving the original Stitch export. |
| Medium | Refresh dependency advisory checks on the exact release image and triage any new findings. |

The initial Python version scan reported 107 advisory records across GitPython, certifi, Pillow, pip and urllib3. Records can describe the same issue under multiple IDs. The manifest sets the published fixed-version floors in `security-constraints.txt`. Streamlit 1.67.0 is the first tested minor release that permits Pillow 13. The pip fix applies to the development or build tool rather than the application dependency graph. The rescan found zero published records for the 72 installed Python packages. npm reported zero lockfile advisories for both the production and full dependency sets. These are point-in-time results.

Use the release checklist above with synthetic accounts. Obtain owner approval for providers and secrets configuration before tackling external setup. Never paste credentials into the report or commit them.

## Final sprint handoff

Supabase Auth is the approved managed provider and is implemented behind FastAPI. Its production startup checks require a working Supabase project and verified PostgreSQL TLS. The project credentials, dashboard email configuration, and public URLs were unavailable for live verification. The earlier local checks and rollout guidance above remain historical evidence; use the settings in this section for the managed build.

### Supabase setup checklist

1. In the disposable project, open **Database Settings → SSL Configuration → Download Certificate**. Store it under the ignored `certificates/` or `.certs/` directory, or outside the repository. Set `PHASE9_POSTGRES_SSLROOTCERT` to its local path or add a properly encoded `sslrootcert` parameter to the existing `PHASE9_POSTGRES_TEST_URL`. Keep the session-pooler URL on port 5432 or use a direct connection. See the live verification entry below for the result with the downloaded CA.
2. Before a test run, ensure the project is disposable and the database role can create a schema. Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_phase9_postgresql.py`. The test uses `sslmode=verify-full`, creates a uniquely named private test schema, and removes only that schema at the end. Supabase-managed schemas and SQLite are outside the test scope.
3. Decide on a separate approved production database. Create the private `interviewai` schema as the application database role. Keep it out of the exposed-schema list. Disable the Supabase Data API for an application-only project, or verify the schema remains unexposed and inaccessible to Data API roles. Startup rejects `USAGE` or `CREATE` grants to `anon`, `authenticated`, or `service_role`. [Supabase Data API security](https://supabase.com/docs/guides/api/securing-your-api)
4. Enable email/password and **Confirm email** in Supabase Auth. Set **Site URL** to the exact approved Vercel HTTPS origin and authorize only the corresponding verification URL. Configure permitted SMTP delivery for staging. Use these links in the confirmation and recovery templates, respectively. The fragment keeps the OTP hash out of proxy URLs and the frontend waits for an explicit submission. [Supabase email templates](https://supabase.com/docs/guides/auth/auth-email-templates)

   ```text
   {{ .SiteURL }}/verify#token_hash={{ .TokenHash }}&type=email
   {{ .SiteURL }}/verify#token_hash={{ .TokenHash }}&type=recovery
   ```

5. Configure the backend-only `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and `SUPABASE_SECRET_KEY` (or legacy `SUPABASE_SERVICE_ROLE_KEY`). Generate a Fernet key in a trusted terminal with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and save the output directly into `APP_SESSION_ENCRYPTION_KEY` in the secret store. Never paste it into chat, frontend config, or source. Key rotation requires a session invalidation plan.

### Render and Vercel dashboard fields

| Surface | Field or command |
| --- | --- |
| Render | GitHub repository, branch `v2-development` for staging, root at repository root, free Python web service, `render.yaml` as the configuration reference, health path `/ready`. |
| Render runtime | Set `PYTHON_VERSION` to the approved patched Python 3.12 release available at the host. Build with `python -m pip install -r requirements.txt`. Start with the Uvicorn command in `render.yaml`. |
| Render secrets | Set the Supabase Auth variables above, Groq credentials, the secret-file path for the Supabase CA, and the verified `DATABASE_URL`. Include `app_schema=interviewai&sslmode=verify-full&sslrootcert=<encoded secret-file path>`. Use the direct or session-pooler connection. |
| Proxy trust | Set `FORWARDED_ALLOW_IPS` to the approved ingress addresses or CIDRs you verify for the actual service. Untrusted forwarded headers must not supply the request scheme. The application protects private production routes with HTTPS enforcement and Secure cookies. |
| Release migration | From a controlled shell with the approved production database URL and CA, run `python -m alembic upgrade head` then `python -m alembic check`. Run this once per release before starting the new application instances. No migrations are run by app startup. |
| Vercel | Import from GitHub, root `frontend`, Vite preset, Node 22.12+ compatible runtime, install `npm ci`, build `npm run build`, output `dist`. Keep `VITE_API_BASE_URL=/api/v1`. |
| Vercel routing | Copy `frontend/vercel.example.json` to `frontend/vercel.json` only when the approved Render HTTPS host exists. Replace the placeholder with that origin. Keep the API rewrite before the SPA fallback and keep no-store on proxy responses. Verify HSTS, CSP and cookies on the real staging hostname. |

The managed database migration is `phase9_0001`. It adds a unique provider subject and an encrypted provider session field. Supabase's authenticated User endpoint verifies access tokens server-side before this service checks issuer, audience, expiry, role, subject and verified email. The browser receives an opaque HttpOnly cookie. The server refreshes provider credentials under a row lock and limits the application session to eight hours. Local Argon2id owners remain separate and are not automatically linked by email. Account deletion reauthenticates, removes the provider identity, then cascades application data. A database commit failure after successful provider deletion requires administrator reconciliation. Provider session revocation can take until the app's current access-token expiry to affect an already-issued local cookie.

No public staging or production endpoint was available for this sprint. Do not treat local HTTPS test doubles, production configuration files, or screenshot evidence as deployment verification.

Treat the included Render free configuration as staging. The free service can idle after 15 minutes and resume on the next request. Its filesystem is ephemeral and instance hours and bandwidth are limited. Cap connector usage according to the chosen database and instance count, observe cold starts and provider rate limits in staging, and keep infrastructure changes subject to owner approval. [Render free service limits](https://render.com/docs/free)

## Live Supabase PostgreSQL verification

On 2026-12-02 the isolated PostgreSQL integration test passed against the disposable Supabase project through its session pooler. libpq confirmed TLS on the client connection with `sslmode=verify-full` using the downloaded project CA. The pooler's separate database connection made `pg_stat_ssl` unsuitable for checking the application-to-pooler connection.

Alembic reached `phase9_0001` and passed the drift check. The run also checked private schema grants, owner-scoped persistence, transaction rollback, uniqueness and foreign keys, connection checkout release, and account deletion with cascades. The test dropped its generated schema on exit. Production-host connectivity, concurrent PostgreSQL interview requests, network failure recovery and backup restoration remain separate release checks. Confirm Data API exposure settings on the production project before release.

## Phase 9-10 staging handoff - 2026-12-02

The live Supabase Auth probe confirmed email sign-in, required confirmation, and administrative credential acceptance. The configured Fernet key passed a local encrypt/decrypt check. No account or email was created. The isolated PostgreSQL test passed again over verified TLS. Managed-auth account lifecycle and hosted database connectivity require a separately approved private application schema.

1. **Supabase.** Approve a separate staging database or private application schema and provision it using its application role. Keep it out of Data API exposed schemas and revoke schema access from PUBLIC, anon, authenticated and service_role. Disable the Data API for an app-only project. In Authentication, enable Email and Confirm email. Under URL Configuration use Site URL `<VERCEL_HTTPS_ORIGIN>` and the exact redirect `<VERCEL_HTTPS_ORIGIN>/verify`. Apply the confirmation and recovery templates above. Review JWT expiry, refresh rotation and email limits. Use two disposable inboxes you control. The built-in sender can deliver only to organization team addresses and allows two messages per hour across the project. Use approved custom SMTP for public delivery. Open confirmation and recovery links in the staging browser and submit the forms. [Email delivery limits](https://supabase.com/docs/guides/auth/testing-auth-flows)
2. **Controlled migration.** From the release checkout on a trusted workstation with the approved database URL and local CA path set as `DATABASE_URL`, run `python -m alembic upgrade head` and `python -m alembic check`. Confirm revision `phase9_0001` before the first deploy. Render Free has no dashboard shell. [Render free limits](https://render.com/docs/free)
3. **Render.** Import `Kaustubh-Nath/AI-Interview-Prep-Assistant`, branch `v2-development`, root blank, Python Web Service on Free. Set `PYTHON_VERSION=3.12.16` and confirm runtime availability on deploy. Build with `python -m pip install -r requirements.txt` and start with `python -m uvicorn api.main:app --host 0.0.0.0 --port $PORT --proxy-headers --no-access-log`. Use health check `/ready`. Set `APP_ENV=production`, `APP_AUTH_MODE=supabase`, `API_SECURE_COOKIE=true`, and set `API_ALLOWED_ORIGINS` and `APP_PUBLIC_ORIGIN` to `<VERCEL_HTTPS_ORIGIN>` without a trailing slash. Set `FORWARDED_ALLOW_IPS` to the confirmed service ingress peer addresses or CIDRs. In Secret Files upload `supabase-ca.crt`. Set `DATABASE_URL=postgresql+psycopg://<USER>:<URL_ENCODED_PASSWORD>@<HOST>:5432/<DB>?app_schema=<APP_SCHEMA>&sslmode=verify-full&sslrootcert=%2Fetc%2Fsecrets%2Fsupabase-ca.crt`. Supply `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `APP_SESSION_ENCRYPTION_KEY`, and `GROQ_API_KEY` privately. Set `GROQ_MODEL` if an explicit model override is needed. Check `/health` and `/ready` on the actual Render HTTPS origin. [Runtime selection](https://render.com/docs/python-version) - [Secret files](https://render.com/docs/configure-environment-variables)
4. **Vercel.** Import the same repository from `v2-development` for staging. Use root `frontend`, Vite, Node 22.x, `npm ci`, `npm run build`, and output `dist`. Set only `VITE_API_BASE_URL=/api/v1` for API connectivity. Copy `frontend/vercel.example.json` to `frontend/vercel.json` and replace only the placeholder Render origin. Preserve the API-first rewrite, SPA fallback, security headers and API cache directives. Reserve the staging frontend origin before setting the Render and Supabase origins. Keep staging access restricted until release approval.
5. **Hosted evidence and release.** Test session lifecycle and two-account isolation, the interview workflows and exports, HTTPS/proxy/origin/cookie/cache behavior, PostgreSQL concurrency and persistence, transient recovery and cold starts, and desktop/mobile themes. Record backup restoration only after an authorized restore test. After hosted verification and owner visual acceptance, update the README to the verified frontend URL and prepare the main merge. With release approval, edit the GitHub repository About settings and set Website to the verified frontend URL. Retain Streamlit as the documented fallback.

No Render or Vercel endpoint was verified during this run. Production startup now validates Groq configuration before opening database or identity connections.
