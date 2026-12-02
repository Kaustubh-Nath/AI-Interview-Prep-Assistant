"""Versioned FastAPI app for private local development."""
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Response
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.cors import CORSMiddleware

from api.contracts import AccountDelete, Credentials, ErrorView, IdentityView, RecoveryRequest, VerificationRequest
from api.dependencies import State, Token
from api.interviews import router as interviews
from api.records import router as records
from api.security import ApiSecurity, ApiSettings, COOKIE, problem
from auth.supabase import SupabaseAuthentication, SupabaseSettings
from auth.service import AuthenticationError, LocalAuthentication, AuthenticationThrottled
from config.settings import load_settings
from core.exceptions import ConfigurationError, InputError, InterviewError, ProviderError, ResponseError
from core.llm_client import GroqClient
from database.engine import Conflict, Database, NotFound, StorageError, configured_values, database_url
from services.active_interviews import ActiveInterviews, RateLimited
from services.persistence_service import Persistence

ERRORS = {status: {"model": ErrorView, "description": label} for status, label in {
    400: "Invalid operation", 401: "Authentication required", 403: "CSRF check failed",
    404: "Resource unavailable", 409: "Concurrent or stale operation", 413: "Request too large",
    422: "Invalid input", 429: "Rate limit exhausted", 502: "AI response unavailable",
    503: "Service unavailable", 504: "AI request timed out",
}.items()}

auth = APIRouter(tags=["Accounts"])


@auth.post("/auth/register", status_code=204)
def register(body: Credentials, state: State):
    state.store.auth.register(body.email, body.password)
    return Response(status_code=204)


@auth.post("/auth/login", response_model=IdentityView)
def login(body: Credentials, response: Response, state: State):
    value = state.store.auth.login(body.email, body.password)
    identity = state.store.auth.identity(value)
    set_session_cookie(response, state, value)
    return IdentityView(email=identity.email)


def set_session_cookie(response, state, value):
    response.set_cookie(COOKIE, value, httponly=True, secure=state.config.secure_cookie,
                        samesite="lax", path="/api/v1", max_age=int(state.store.auth.lifetime.total_seconds()))


def clear_cookie(state):
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, path="/api/v1", secure=state.config.secure_cookie, httponly=True, samesite="lax")
    return response


@auth.post("/auth/logout", status_code=204)
def logout(state: State, token: Token):
    state.store.auth.logout(token)
    return clear_cookie(state)


@auth.get("/auth/mode")
def auth_mode(state: State) -> dict[str, str]:
    return {"mode": "supabase" if state.config.managed_auth else "local"}


@auth.post("/auth/recover", status_code=204)
def recover(body: RecoveryRequest, state: State):
    if not state.config.managed_auth:
        raise NotFound("Managed identity is unavailable.")
    state.store.auth.recover(body.email)
    return Response(status_code=204)


@auth.post("/auth/verify", status_code=204)
def verify(body: VerificationRequest, state: State):
    if not state.config.managed_auth:
        raise NotFound("Managed identity is unavailable.")
    state.store.auth.confirm(body.token_hash, body.kind, body.password)
    return Response(status_code=204)


@auth.post("/auth/refresh", status_code=204)
def refresh(state: State, token: Token):
    if not state.config.managed_auth:
        raise NotFound("Managed identity is unavailable.")
    state.store.auth.refresh(token)
    return Response(status_code=204)


@auth.get("/auth/me", response_model=IdentityView)
def identity(state: State, token: Token):
    return IdentityView(email=state.store.auth.identity(token).email)


@auth.get("/account/export", response_model=dict)
def export_account(response: Response, state: State, token: Token, include_answers: bool = False):
    response.headers["Content-Disposition"] = 'attachment; filename="personal-data.json"'
    data = state.store.export_personal_data(token, include_answers=include_answers)
    data["active_session_retention"] = "Active drafts expire after 24 hours and are excluded from this export."
    return data


@auth.delete("/account", status_code=204)
def delete_account(body: AccountDelete, state: State, token: Token):
    state.store.auth.delete_account(token, body.password, confirmed=body.confirmed)
    return clear_cookie(state)


def client():
    return GroqClient(load_settings())


def create_app(settings=None, db_url=None, *, client_factory=client, identity_transport=None):
    values = configured_values()
    settings = settings if settings is not None else ApiSettings.from_values(values)

    managed = SupabaseSettings.from_values(values, settings.origins) if settings.managed_auth else None
    if managed and values.get("APP_ENV") == "production":
        db_url = db_url if db_url is not None else database_url(values.get("DATABASE_URL"))
        if (db_url.get_backend_name() != "postgresql" or db_url.query.get("sslmode") != "verify-full"
                or not db_url.query.get("sslrootcert") or db_url.port == 6543
                or not db_url.query.get("app_schema")):
            raise ValueError("Production requires verified PostgreSQL TLS and a private application schema.")
        load_settings()

    @asynccontextmanager
    async def lifespan(app):
        app.state.config = settings
        app.state.store = None
        try:
            db = Database(db_url if db_url is not None else database_url(values.get("DATABASE_URL")))
        except StorageError:
            if managed:
                raise
            yield
            return
        if managed and values.get("APP_ENV") == "production":
            try:
                db.check_schema()
                db.check_private_schema()
            except StorageError:
                db.engine.dispose()
                raise StorageError("Managed production database startup checks failed.") from None
        provider = SupabaseAuthentication(db, managed, transport=identity_transport) if managed else LocalAuthentication(db)
        app.state.store = Persistence(provider)
        app.state.interviews = ActiveInterviews(app.state.store.auth, client_factory)
        try:
            if managed and settings.production:
                provider.check_configuration()
            yield
        finally:
            if managed:
                provider.client.close()
            db.engine.dispose()

    application = FastAPI(title="AI Interview Prep Assistant API", version="1.0.0", lifespan=lifespan,
                          description="Interview preparation, practice and owner-scoped history.",
                          docs_url=None if settings.production else "/docs",
                          redoc_url=None if settings.production else "/redoc",
                          openapi_url=None if settings.production else "/openapi.json",
                          responses=ERRORS)
    application.add_middleware(ApiSecurity, origins=settings.origins, production=settings.production)
    application.add_middleware(CORSMiddleware, allow_origins=list(settings.origins), allow_credentials=True,
                               allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                               allow_headers=["Content-Type", "X-Interview-CSRF"],
                               expose_headers=["Content-Disposition"])

    @application.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return problem(422, "invalid_input", "Request fields do not match the documented schema.")

    @application.exception_handler(StarletteHTTPException)
    async def http_error(request, error):
        labels = {401: "authentication_required", 404: "not_found", 503: "service_unavailable"}
        return problem(error.status_code, labels.get(error.status_code, "request_failed"), error.detail)

    @application.exception_handler(InterviewError)
    async def application_error(request, error):
        if isinstance(error, (RateLimited, AuthenticationThrottled)):
            return problem(429, "rate_limited", "Too many attempts. Wait and try again.")
        if isinstance(error, AuthenticationError):
            return problem(401, "authentication_required", str(error))
        if isinstance(error, NotFound):
            return problem(404, "not_found", "The requested record is unavailable.")
        if isinstance(error, Conflict):
            return problem(409, "conflict", str(error))
        if isinstance(error, (ConfigurationError, StorageError)):
            return problem(503, "service_unavailable", "The service is unavailable. Check application configuration.")
        if isinstance(error, ProviderError) and error.code == "timeout":
            return problem(504, "ai_timeout", "The AI request timed out. Try again.")
        if isinstance(error, (ProviderError, ResponseError)):
            return problem(502, "ai_failed", "The AI request could not be completed. Try again.")
        return problem(400, "invalid_operation", str(error) if isinstance(error, InputError) else "The operation failed.")

    @application.get("/health", tags=["System"], response_model=dict[str, str])
    def health():
        return {"status": "ok"}

    @application.get("/ready", tags=["System"], response_model=dict[str, str])
    def ready():
        if application.state.store is None:
            raise StorageError("Database unavailable.")
        application.state.store.auth.db.check_schema()
        return {"status": "ready"}

    for router in (auth, records, interviews):
        application.include_router(router, prefix="/api/v1")
    generate_spec = application.openapi

    def openapi():
        schema = generate_spec()
        for path in schema["paths"].values():
            for method in {"post", "put", "patch", "delete"} & path.keys():
                parameters = path[method].setdefault("parameters", [])
                if not any(item["name"] == "X-Interview-CSRF" for item in parameters):
                    parameters.append({"name": "X-Interview-CSRF", "in": "header", "required": True,
                                       "schema": {"type": "string", "enum": ["1"], "default": "1"},
                                       "description": "Required for changes made by a browser or API client."})
        return schema

    application.openapi = openapi
    return application


app = create_app()
