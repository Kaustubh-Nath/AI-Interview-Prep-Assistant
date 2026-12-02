"""Cookie contract, browser request checks and bounded body buffering."""
from dataclasses import dataclass
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

COOKIE = "interview_session"
MAX_BODY = 256 * 1024
LOOPBACK = {"localhost", "127.0.0.1", "::1"}
API_HEADERS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"),
)

def problem(status, code, message):
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status,
                        headers={"Cache-Control": "no-store"})

@dataclass(frozen=True)
class ApiSettings:
    origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173", "http://127.0.0.1:8000", "http://localhost:8000")
    secure_cookie: bool = True
    local_auth: bool = False
    managed_auth: bool = False
    production: bool = False

    @classmethod
    def from_values(cls, values):
        environment = values.get("APP_ENV", "development")
        if environment not in {"development", "production"}:
            raise ValueError("APP_ENV must be development or production.")
        cookie = values.get("API_SECURE_COOKIE", "true")
        if cookie not in {"true", "false"}:
            raise ValueError("API_SECURE_COOKIE must be true or false.")
        default = cls()
        raw = values.get("API_ALLOWED_ORIGINS")
        origins = default.origins if raw is None else tuple(part.strip() for part in raw.split(",") if part.strip())
        for origin in origins:
            parsed = urlsplit(origin)
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                    or parsed.username is not None or parsed.password is not None
                    or "*" in origin or parsed.path or parsed.query or parsed.fragment):
                raise ValueError("API_ALLOWED_ORIGINS must contain exact HTTP origins.")
        if cookie == "false" and (not origins or any(urlsplit(origin).hostname not in LOOPBACK for origin in origins)):
            raise ValueError("Insecure development cookies require a loopback origin allowlist.")
        managed = values.get("APP_AUTH_MODE") == "supabase"
        if environment == "production" and (not managed or cookie != "true" or not origins
                                              or any(not origin.startswith("https://") for origin in origins)):
            raise ValueError("Production startup requires configured managed identity and secure HTTPS origins.")
        return cls(origins, cookie == "true", values.get("APP_AUTH_MODE") == "local", managed,
                   environment == "production")

class ApiSecurity:
    def __init__(self, app, origins, production=False):
        self.app = app
        self.origins = origins
        self.production = production

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False
        path = scope["path"]
        private_response = path == "/api/v1" or path.startswith("/api/v1/") or path in {"/health", "/ready"}

        async def prevent_caching(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = message.setdefault("headers", [])
                if private_response:
                    headers[:] = [(key, value) for key, value in headers if key != b"cache-control"]
                    headers.extend(API_HEADERS)
                if not any(key == b"cache-control" for key, _ in headers):
                    headers.append((b"cache-control", b"no-store"))
            await send(message)

        async def dispatch(incoming):
            try:
                await self.app(scope, incoming, prevent_caching)
            except Exception:
                if started:
                    raise
                await problem(503, "service_unavailable", "An unexpected service error occurred.")(scope, incoming, prevent_caching)

        if self.production and path not in {"/health", "/ready"} and scope["scheme"] != "https":
            await problem(403, "https_required", "Use HTTPS.")(scope, receive, prevent_caching)
            return

        if scope["method"] in {"GET", "HEAD", "OPTIONS"}:
            await dispatch(receive)
            return
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        if headers.get("x-interview-csrf") != "1" or (origin is not None and origin not in self.origins):
            await problem(403, "csrf_check_failed", "Send the CSRF header from an allowed origin.")(scope, receive, prevent_caching)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > MAX_BODY:
                await problem(413, "request_too_large", "The request body exceeds 256 KiB.")(scope, receive, prevent_caching)
                return
            if not message.get("more_body"):
                break

        async def replay():
            nonlocal body
            if body is None:
                return await receive()
            value, body = bytes(body), None
            return {"type": "http.request", "body": value, "more_body": False}

        await dispatch(replay)
