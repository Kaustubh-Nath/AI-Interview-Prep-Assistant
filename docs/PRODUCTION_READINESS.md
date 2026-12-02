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
