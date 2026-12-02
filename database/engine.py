"""Centralized connection settings and transactions for SQLite and PostgreSQL."""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
import os
import re

from dotenv import dotenv_values
from sqlalchemy import URL, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from alembic.runtime.migration import MigrationContext

from config.settings import DEFAULT_ENV_FILE
from core.exceptions import InterviewError

SCHEMA_HEAD = "phase9_0001"


class StorageError(InterviewError):
    """Controlled failure in the database or account subsystem."""


class Conflict(StorageError):
    """An optimistic edit or unique constraint conflicted."""


class NotFound(StorageError):
    """The record is absent or belongs to a different owner."""


def configured_values(secrets: Mapping | None = None, env_file: Path = DEFAULT_ENV_FILE) -> dict:
    return {**dotenv_values(env_file, interpolate=False, encoding="utf-8-sig"), **os.environ, **(secrets or {})}


def database_url(raw: str | None = None) -> URL:
    if raw is None:
        filename = DEFAULT_ENV_FILE.with_name(".local-data") / "interview.sqlite3"
        return URL.create("sqlite+pysqlite", database=str(filename))
    try:
        url = make_url(raw.strip())
        if url.drivername == "postgresql":
            url = url.set(drivername="postgresql+psycopg")
        if url.drivername in {"sqlite", "sqlite+pysqlite", "postgresql+psycopg"}:
            return url
    except (ArgumentError, ValueError, AttributeError):
        pass
    raise StorageError("DATABASE_URL must specify SQLite or PostgreSQL with psycopg.")


def make_engine(url: URL):
    schema = url.query.get("app_schema")
    if schema is not None and (url.get_backend_name() != "postgresql" or not isinstance(schema, str)
                               or not re.fullmatch(r"interviewai(?:_[a-z0-9]+)*", schema) or len(schema) > 63):
        raise StorageError("Invalid private application schema.")
    url = url.difference_update_query(["app_schema"])
    try:
        options = {"hide_parameters": True}
        if url.get_backend_name() == "sqlite":
            if url.database and url.database != ":memory:" and not url.database.startswith("file:"):
                Path(url.database).parent.mkdir(parents=True, exist_ok=True)
            options["connect_args"] = {"timeout": 15, "autocommit": False}
        else:
            options.update(pool_pre_ping=True, connect_args={"connect_timeout": 5})
        engine = create_engine(url, **options)
    except (SQLAlchemyError, OSError, ImportError, ValueError):
        raise StorageError("Database configuration could not be opened.") from None
    if url.get_backend_name() == "sqlite":
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _):
            previous = connection.autocommit
            connection.autocommit = True
            try:
                cursor = connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()
            finally:
                connection.autocommit = previous
    if schema:
        @event.listens_for(engine, "connect", insert=True)
        def select_private_schema(connection, _):
            previous = connection.autocommit
            connection.autocommit = True
            try:
                with connection.cursor() as cursor:
                    cursor.execute(f'SET search_path TO "{schema}"')
                    cursor.execute("SELECT current_schema()")
                    if cursor.fetchone()[0] != schema:
                        raise StorageError("The private application schema does not exist.")
            finally:
                connection.autocommit = previous
    return engine


class Database:
    def __init__(self, url: URL) -> None:
        self.engine = make_engine(url)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)

    def check_private_schema(self) -> None:
        with self.transaction() as session:
            if session.scalar(text("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_roles
                    WHERE rolname IN ('anon', 'authenticated', 'service_role')
                      AND (has_schema_privilege(rolname, current_schema(), 'USAGE')
                           OR has_schema_privilege(rolname, current_schema(), 'CREATE'))
                )
            """)):
                raise StorageError("The application schema is accessible to a Supabase Data API role.")

    def check_schema(self) -> None:
        try:
            with self.engine.connect() as connection:
                if MigrationContext.configure(connection).get_current_heads() != (SCHEMA_HEAD,):
                    raise StorageError("Database schema needs migration. Run Alembic upgrade head.")
        except SQLAlchemyError:
            raise StorageError("The database is unavailable. Check its connection settings.") from None

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        try:
            with self.sessions.begin() as session:
                yield session
        except IntegrityError:
            raise Conflict("The record conflicts with existing data. Reload and try again.") from None
        except SQLAlchemyError:
            raise StorageError("The database operation failed. Check the connection and try again.") from None
