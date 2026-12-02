"""Supabase Auth integration. Existing database owners remain authoritative."""

import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, select

from auth.service import AuthenticationError, AuthenticationThrottled, LocalAuthentication, _digest, _SESSION, _GENERIC
from database.engine import StorageError
from database.models import AuthSession, User, utc_now


@dataclass(frozen=True, repr=False)
class SupabaseSettings:
    url: str
    public_key: str
    admin_key: str
    encryption: Fernet
    origin: str

    @classmethod
    def from_values(cls, values, origins):
        url = (values.get("SUPABASE_URL") or "").rstrip("/")
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".supabase.co")
                or parsed.netloc != parsed.hostname or parsed.path or parsed.query or parsed.fragment):
            raise ValueError("Managed identity requires a valid HTTPS Supabase project URL.")
        public_key = values.get("SUPABASE_PUBLISHABLE_KEY")
        admin_key = values.get("SUPABASE_SECRET_KEY") or values.get("SUPABASE_SERVICE_ROLE_KEY")
        origin = values.get("APP_PUBLIC_ORIGIN")
        if (not public_key or not admin_key or public_key == admin_key or not origin or origin not in origins
                or not origin.startswith("https://")):
            raise ValueError("Managed identity requires server-only Supabase keys and a trusted HTTPS public origin.")
        try:
            encryption = Fernet(values["APP_SESSION_ENCRYPTION_KEY"].encode("ascii"))
        except (KeyError, AttributeError, ValueError):
            raise ValueError("Managed identity requires a valid session encryption key.") from None
        return cls(url, public_key, admin_key, encryption, origin)


class SupabaseAuthentication(LocalAuthentication):
    """Authenticate externally and issue an opaque, same-site application session."""

    def __init__(self, database, settings: SupabaseSettings, *, transport=None):
        from datetime import timedelta

        self.db, self.settings = database, settings
        self.clock, self.lifetime = utc_now, timedelta(hours=8)
        self.client = httpx.Client(base_url=settings.url + "/auth/v1/", timeout=8, transport=transport)

    def _call(self, method, path, *, data=None, token=None, admin=False, hide_duplicate=False, missing_ok=False):
        key = self.settings.admin_key if admin else self.settings.public_key
        headers = {"apikey": key}
        if token or (admin and not key.startswith("sb_secret_")):
            headers["Authorization"] = "Bearer " + (token or key)
        try:
            response = self.client.request(method, path, json=data, headers=headers)
            if missing_ok and response.status_code == 404:
                return {}
            if response.status_code == 429:
                raise AuthenticationThrottled("Identity provider rate limit reached. Try again later.")
            if response.status_code >= 500:
                raise StorageError("The identity provider is temporarily unavailable.")
            result = response.json() if response.content and (response.is_success or hide_duplicate) else {}
            if hide_duplicate and isinstance(result, dict) and result.get("error_code") in {
                "user_already_exists", "email_exists",
            }:
                return {}
            if not response.is_success:
                raise AuthenticationError(_GENERIC)
            if not isinstance(result, dict):
                raise ValueError()
            return result
        except (httpx.RequestError, ValueError):
            raise StorageError("The identity provider is temporarily unavailable.") from None

    def check_configuration(self):
        settings = self._call("GET", "settings")
        if settings.get("mailer_autoconfirm") is not False or settings.get("external", {}).get("email") is not True:
            raise StorageError("Supabase email authentication and email confirmation must be enabled.")
        self._call("GET", "admin/users/" + str(uuid4()), admin=True, missing_ok=True)

    def register(self, email, password):
        email = self._email(email)
        if email is None or not 12 <= len(password) <= 512:
            raise AuthenticationError(_GENERIC)
        self._allow("managed-register", email)
        self._call("POST", "signup", data={"email": email, "password": password}, hide_duplicate=True)

    def recover(self, email):
        email = self._email(email)
        if email is None:
            return
        self._allow("managed-recovery", email)
        self._call("POST", "recover", data={"email": email}, hide_duplicate=True)

    def _verified(self, result):
        """Use Supabase's authenticated User endpoint as the token verifier."""
        try:
            access = result["access_token"]
            user = self._call("GET", "user", token=access)
            # Claims are read only after the issuing provider has verified the token.
            encoded = access.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
            subject = str(UUID(user["id"]))
            email = self._email(user["email"])
            expiry = datetime.fromtimestamp(claims["exp"], tz=timezone.utc)
            if (claims["sub"] != subject or claims["iss"] != self.settings.url + "/auth/v1"
                    or claims["aud"] != "authenticated" or claims.get("role") != "authenticated"
                    or expiry <= self.clock() or not user.get("email_confirmed_at") or not email):
                raise ValueError()
            return subject, email, expiry
        except (AttributeError, KeyError, IndexError, TypeError, ValueError, OverflowError):
            raise AuthenticationError(_GENERIC) from None

    def confirm(self, token_hash, kind, password=None):
        if kind == "recovery" and (not password or not 12 <= len(password) <= 512):
            raise AuthenticationError(_GENERIC)
        self._allow("managed-confirm", token_hash)
        result = self._call("POST", "verify", data={"token_hash": token_hash, "type": kind})
        subject, _, _ = self._verified(result)
        if kind == "recovery":
            self._call("PUT", "user", data={"password": password}, token=result["access_token"])
            with self.db.transaction() as unit:
                owner = unit.scalar(select(User.id).where(User.managed_subject == subject))
                if owner:
                    unit.execute(delete(AuthSession).where(AuthSession.owner_id == owner))
        self._call("POST", "logout?scope=local", token=result["access_token"])

    def _pack(self, result, deadline):
        refresh_token = result.get("refresh_token")
        if not isinstance(refresh_token, str) or not refresh_token:
            raise AuthenticationError(_GENERIC)
        payload = {"refresh": refresh_token, "access": result["access_token"], "deadline": deadline.isoformat()}
        return self.settings.encryption.encrypt(json.dumps(payload).encode()).decode()

    def _unpack(self, row):
        if not row or not row.provider_session:
            raise AuthenticationError(_GENERIC)
        try:
            data = json.loads(self.settings.encryption.decrypt(row.provider_session.encode()))
            return data, datetime.fromisoformat(data["deadline"])
        except (InvalidToken, AttributeError, KeyError, TypeError, ValueError):
            raise AuthenticationError(_GENERIC) from None

    def login(self, email, password):
        email = self._email(email)
        self._allow("managed-login", email or "invalid address")
        if not email:
            raise AuthenticationError(_GENERIC)
        result = self._call("POST", "token?grant_type=password", data={"email": email, "password": password})
        subject, verified_email, expiry = self._verified(result)
        deadline, token = self.clock() + self.lifetime, token_urlsafe(32)
        with self.db.transaction() as unit:
            user = unit.scalar(select(User).where(User.managed_subject == subject))
            if user is None:
                if unit.scalar(select(User.id).where(User.email == verified_email)):
                    raise AuthenticationError(_GENERIC)
                user = User(email=verified_email, password_hash="!", managed_subject=subject)
                unit.add(user)
                unit.flush()
            unit.add(AuthSession(owner_id=user.id, token_hash=_digest(token), expires_at=min(expiry, deadline),
                                 provider_session=self._pack(result, deadline)))
        return token

    def owner(self, session, token):
        if not isinstance(token, str) or not _SESSION.fullmatch(token):
            raise AuthenticationError(_GENERIC)
        user = session.scalar(select(User).join(AuthSession, AuthSession.owner_id == User.id).where(
            AuthSession.token_hash == _digest(token), AuthSession.expires_at > self.clock(),
            AuthSession.provider_session.is_not(None), User.managed_subject.is_not(None),
        ))
        if user is None:
            raise AuthenticationError(_GENERIC)
        return user

    def refresh(self, token):
        if not isinstance(token, str) or not _SESSION.fullmatch(token):
            raise AuthenticationError(_GENERIC)
        self._allow("managed-refresh", token)
        with self.db.transaction() as unit:
            row = unit.scalar(select(AuthSession).where(AuthSession.token_hash == _digest(token)).with_for_update())
            data, deadline = self._unpack(row)
            if deadline <= self.clock():
                raise AuthenticationError(_GENERIC)
            user = unit.get(User, row.owner_id)
            if row.expires_at <= self.clock():
                result = self._call("POST", "token?grant_type=refresh_token", data={"refresh_token": data["refresh"]})
                subject, _, expiry = self._verified(result)
                if subject != user.managed_subject:
                    raise AuthenticationError(_GENERIC)
                row.provider_session, row.expires_at = self._pack(result, deadline), min(expiry, deadline)
            return token

    def logout(self, token):
        if not isinstance(token, str) or not _SESSION.fullmatch(token):
            return
        with self.db.transaction() as unit:
            row = unit.get(AuthSession, _digest(token))
            if not row:
                return
            unit.delete(row)
            try:
                data, _ = self._unpack(row)
            except AuthenticationError:
                return
        try:
            self._call("POST", "logout?scope=local", token=data["access"])
        except (AuthenticationError, StorageError):
            # The browser's application session was already revoked.
            pass

    def delete_account(self, token, password, *, confirmed):
        if not confirmed:
            raise AuthenticationError(_GENERIC)
        identity = self.identity(token)
        self._allow("managed-delete", identity.email)
        result = self._call("POST", "token?grant_type=password",
                            data={"email": identity.email, "password": password})
        subject, _, _ = self._verified(result)
        with self.db.transaction() as unit:
            user = self.owner(unit, token)
            if user.managed_subject != subject:
                raise AuthenticationError(_GENERIC)
            self._call("DELETE", "admin/users/" + subject, admin=True)
            unit.delete(user)
