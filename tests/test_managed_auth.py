"""Managed auth uses a synthetic identity-provider transport and real app sessions."""
import base64
from datetime import timedelta
import json
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select, update

from api.main import create_app
from api.security import ApiSettings
from core.exceptions import ConfigurationError
from database.models import AuthSession, User, utc_now
from test_phase6_storage import PASSWORD, database


def test_production_startup_rejects_missing_groq_key(monkeypatch):
    origin = "https://interview.example.test"
    for key, value in {
        "APP_ENV": "production",
        "APP_AUTH_MODE": "supabase",
        "API_SECURE_COOKIE": "true",
        "API_ALLOWED_ORIGINS": origin,
        "APP_PUBLIC_ORIGIN": origin,
        "SUPABASE_URL": "https://project.supabase.co",
        "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_synthetic",
        "SUPABASE_SECRET_KEY": "sb_secret_synthetic",
        "APP_SESSION_ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "DATABASE_URL": "postgresql://db.example.test/app?sslmode=verify-full&sslrootcert=ca.crt&app_schema=interviewai",
        "GROQ_API_KEY": "",
    }.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(ConfigurationError, match="GROQ_API_KEY"):
        create_app()


def test_managed_identity_lifecycle(database, monkeypatch):
    origin = "https://interview.example.test"
    url = "https://project.supabase.co"
    subject = str(uuid4())
    email = "managed@example.test"
    claims = {"sub": subject, "iss": url + "/auth/v1", "aud": "authenticated",
              "role": "authenticated", "exp": int((utc_now() + timedelta(hours=1)).timestamp())}

    def access():
        return "header." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=") + ".signature"

    requests = []
    confirmed = True

    def identity_provider(request):
        path = request.url.path
        requests.append((request.method, path, request.url.params.get("grant_type")))
        if path.endswith("/user") and request.method == "GET":
            if request.headers.get("authorization") != "Bearer " + access():
                return httpx.Response(401)
            return httpx.Response(200, json={"id": subject, "email": email,
                                            "email_confirmed_at": "timestamp" if confirmed else None})
        if path.endswith("/token") or path.endswith("/verify"):
            return httpx.Response(200, json={"access_token": access(), "refresh_token": "test-provider-refresh"})
        if "/admin/users/" in path:
            assert request.headers["apikey"] == "sb_secret_synthetic"
            assert path.endswith(subject)
        return httpx.Response(204)

    for key, value in {
        "APP_ENV": "development",
        "APP_PUBLIC_ORIGIN": origin,
        "SUPABASE_URL": url,
        "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_synthetic",
        "SUPABASE_SECRET_KEY": "sb_secret_synthetic",
        "APP_SESSION_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    }.items():
        monkeypatch.setenv(key, value)
    app = create_app(ApiSettings((origin,), True, False, True), database.engine.url,
                     identity_transport=httpx.MockTransport(identity_provider))
    base = "/api/v1"
    data = {"email": email, "password": PASSWORD}
    with TestClient(app, base_url=origin, headers={"X-Interview-CSRF": "1", "Origin": origin}) as browser:
        assert browser.post(base + "/auth/register", json=data).status_code == 204
        assert browser.get(base + "/auth/mode").json() == {"mode": "supabase"}
        confirmed = False
        assert browser.post(base + "/auth/login", json=data).status_code == 401
        confirmed = True
        claims["aud"] = "wrong"
        assert browser.post(base + "/auth/login", json=data).status_code == 401
        claims["aud"] = "authenticated"
        response = browser.post(base + "/auth/login", json=data)
        assert response.status_code == 200 and response.json() == {"email": email}
        assert "test-provider-refresh" not in response.headers["set-cookie"]
        with database.transaction() as unit:
            owner = unit.scalar(select(User).where(User.managed_subject == subject))
            owner_id = owner.id
            stored = unit.scalar(select(AuthSession).where(AuthSession.owner_id == owner_id))
            assert "test-provider-refresh" not in stored.provider_session
            unit.execute(update(AuthSession).where(AuthSession.owner_id == owner_id)
                         .values(expires_at=utc_now() - timedelta(seconds=1)))
        assert browser.get(base + "/auth/me").status_code == 401
        assert browser.post(base + "/auth/refresh").status_code == 204
        assert ("POST", "/auth/v1/token", "refresh_token") in requests
        assert browser.put(base + "/profile", json={
            "profile": {"target_role": "Engineer", "experience_level": "Junior",
                        "technical_skills": [{"label": "Python"}]},
        }).status_code == 200
        first_cookie = browser.cookies.get("interview_session")
        first_subject, first_email = subject, email
        subject, email = str(uuid4()), "different@example.test"
        claims["sub"] = subject
        assert browser.post(base + "/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
        assert browser.get(base + "/profile").json()["profile"] is None
        browser.cookies.clear()
        browser.cookies.set("interview_session", first_cookie, domain="interview.example.test", path="/api/v1")
        subject, email = first_subject, first_email
        claims["sub"] = subject
        assert browser.get(base + "/profile").json()["profile"]["target_role"] == "Engineer"
        assert browser.post(base + "/auth/recover", json={"email": email}).status_code == 204
        assert browser.post(base + "/auth/verify", json={
            "token_hash": "synthetic-test-token", "kind": "recovery", "password": PASSWORD,
        }).status_code == 204
        assert browser.get(base + "/auth/me").status_code == 401
        assert browser.post(base + "/auth/login", json=data).status_code == 200
        with database.transaction() as unit:
            assert unit.scalar(select(User.id).where(User.managed_subject == subject)) == owner_id
        assert browser.request("DELETE", base + "/account", json={
            "password": PASSWORD, "confirmed": True,
        }).status_code == 204
        assert browser.get(base + "/auth/me").status_code == 401
        with database.transaction() as unit:
            assert unit.get(User, owner_id) is None
