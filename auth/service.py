"""Argon2id credentials, bounded login attempts and revocable bearer sessions."""

from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
import re
from typing import Protocol
from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.engine import Conflict, Database, StorageError
from database.models import AttemptBucket, AuthSession, User, utc_now

_EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
_SESSION = re.compile(r"[A-Za-z0-9_-]{43}")
_GENERIC = "Unable to authenticate with these credentials."
_SESSION_ERROR = "Your session is unavailable or expired. Sign in again."


class AuthenticationError(StorageError):
    """Invalid, expired, revoked or throttled authentication."""


class AuthenticationThrottled(AuthenticationError):
    """A local authentication attempt limit was reached."""


@dataclass(frozen=True)
class Identity:
    id: str
    email: str


class AuthenticationProvider(Protocol):
    db: Database

    def owner(self, session: Session, token: str) -> User: ...
    def identity(self, token: str) -> Identity: ...


def _digest(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


class LocalAuthentication:
    def __init__(self, database: Database, *, clock=utc_now, lifetime: timedelta = timedelta(hours=8),
                 hasher: PasswordHasher | None = None) -> None:
        if not timedelta(minutes=1) <= lifetime <= timedelta(hours=24):
            raise ValueError("Session lifetime must be between one minute and 24 hours")
        self.db, self.clock, self.lifetime = database, clock, lifetime
        self.hasher = hasher or PasswordHasher()
        self._dummy = self.hasher.hash(token_urlsafe(32))

    @staticmethod
    def _email(email: str) -> str | None:
        normalized = email.strip().casefold()
        return normalized if len(normalized) <= 254 and _EMAIL.fullmatch(normalized) else None

    @staticmethod
    def _bucket(session: Session, key: str, window: int, limit: int) -> bool:
        conditions = (AttemptBucket.key == key, AttemptBucket.window == window)
        statement = update(AttemptBucket).where(*conditions, AttemptBucket.attempts < limit).values(
            attempts=AttemptBucket.attempts + 1,
        )
        if session.execute(statement).rowcount:
            return True
        if session.get(AttemptBucket, (key, window)) is not None:
            return False
        try:
            with session.begin_nested():
                session.add(AttemptBucket(key=key, window=window, attempts=1))
                session.flush()
        except IntegrityError:
            return bool(session.execute(statement).rowcount)
        return True

    def _allow(self, action: str, email: str) -> None:
        window = int(self.clock().timestamp()) // 300
        with self.db.transaction() as session:
            permitted = self._bucket(session, action + ":global", window, 60)
            if permitted:
                permitted = self._bucket(session, action + ":" + _digest(email), window, 5)
            session.execute(delete(AttemptBucket).where(AttemptBucket.window < window - 1))
        if not permitted:
            raise AuthenticationThrottled("Unable to authenticate now. Try again in a few minutes.")

    def register(self, email: str, password: str) -> None:
        normalized = self._email(email)
        if normalized is None or not 12 <= len(password) <= 512:
            raise AuthenticationError("Enter a valid email and a password of 12 to 512 characters.")
        self._allow("register", normalized)
        hashed = self.hasher.hash(password)
        try:
            with self.db.transaction() as session:
                if session.scalar(select(User.id).where(User.email == normalized)) is None:
                    session.add(User(email=normalized, password_hash=hashed))
        except Conflict:
            # The externally visible result is the same for an existing email.
            pass

    def _verify(self, password: str, encoded: str) -> bool:
        try:
            return self.hasher.verify(encoded, password)
        except (VerificationError, InvalidHashError):
            return False

    def login(self, email: str, password: str) -> str:
        normalized = self._email(email)
        self._allow("login", normalized or "invalid address")
        with self.db.transaction() as session:
            user = session.scalar(select(User).where(User.email == normalized, User.managed_subject.is_(None))) if normalized else None
        encoded = user.password_hash if user else self._dummy
        if not 12 <= len(password) <= 512 or not self._verify(password, encoded) or user is None:
            raise AuthenticationError(_GENERIC)
        token = token_urlsafe(32)
        now = self.clock()
        with self.db.transaction() as session:
            session.execute(delete(AuthSession).where(AuthSession.owner_id == user.id, AuthSession.expires_at <= now))
            session.add(AuthSession(owner_id=user.id, token_hash=_digest(token), expires_at=now + self.lifetime))
            if self.hasher.check_needs_rehash(encoded):
                session.execute(update(User).where(User.id == user.id, User.password_hash == encoded)
                                .values(password_hash=self.hasher.hash(password)))
        return token

    def owner(self, session: Session, token: str) -> User:
        """Resolve ownership inside the same transaction as an application operation."""
        if not isinstance(token, str) or not _SESSION.fullmatch(token):
            raise AuthenticationError(_SESSION_ERROR)
        user = session.scalar(select(User).join(AuthSession, AuthSession.owner_id == User.id).where(
            AuthSession.token_hash == _digest(token), AuthSession.expires_at > self.clock(),
            User.managed_subject.is_(None),
        ))
        if user is None:
            raise AuthenticationError(_SESSION_ERROR)
        return user

    def identity(self, token: str) -> Identity:
        with self.db.transaction() as session:
            user = self.owner(session, token)
            return Identity(user.id, user.email)

    def logout(self, token: str) -> None:
        if isinstance(token, str) and _SESSION.fullmatch(token):
            with self.db.transaction() as session:
                session.execute(delete(AuthSession).where(AuthSession.token_hash == _digest(token)))

    def delete_account(self, token: str, password: str, *, confirmed: bool) -> None:
        if not confirmed:
            raise AuthenticationError("Confirm account deletion before continuing.")
        identity = self.identity(token)
        self._allow("delete", identity.email)
        with self.db.transaction() as session:
            user = self.owner(session, token)
            if not 12 <= len(password) <= 512 or not self._verify(password, user.password_hash):
                raise AuthenticationError(_GENERIC)
            session.delete(user)
