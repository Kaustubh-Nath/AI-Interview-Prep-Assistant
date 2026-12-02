"""Opt-in verification using a fresh, disposable PostgreSQL database."""

from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import select, text

from auth.service import LocalAuthentication
from database.engine import Conflict, Database, NotFound, configured_values, database_url
from database.models import Interview, User
from services.persistence_service import Persistence
from test_analytics import row, session
from test_phase6_storage import PASSWORD, posting, profile


def test_postgresql_runtime(monkeypatch):
    raw = configured_values().get("PHASE9_POSTGRES_TEST_URL")
    if not raw:
        pytest.skip("Set PHASE9_POSTGRES_TEST_URL to a disposable PostgreSQL project.")
    url = database_url(raw)
    if url.get_backend_name() != "postgresql" or url.port == 6543:
        pytest.fail("Use a direct or session-pooler PostgreSQL connection.")
    ca = url.query.get("sslrootcert") or configured_values().get("PHASE9_POSTGRES_SSLROOTCERT")
    if not ca:
        pytest.skip("Download the project's trusted CA and set PHASE9_POSTGRES_SSLROOTCERT before live PostgreSQL verification.")
    url = url.difference_update_query(["app_schema"]).update_query_dict({"sslmode": "verify-full", "sslrootcert": ca})
    schema = "interviewai_test_" + uuid4().hex
    admin = Database(url)
    created = False
    database = Database(url.update_query_dict({"app_schema": schema}))
    try:
        try:
            with admin.engine.begin() as connection:
                # The pooler can use a separate connection to the database.
                assert connection.connection.driver_connection.pgconn.ssl_in_use
                connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            created = True
        except Exception:
            pytest.fail("Verified PostgreSQL connection or isolated schema creation failed.", pytrace=False)
        isolated = url.update_query_dict({"app_schema": schema})
        monkeypatch.setenv("DATABASE_URL", isolated.render_as_string(hide_password=False))
        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        command.upgrade(config, "head")
        command.check(config)
        database.check_schema()
        database.check_private_schema()

        auth = LocalAuthentication(database)
        store = Persistence(auth)
        auth.register("one@example.test", PASSWORD)
        auth.register("two@example.test", PASSWORD)
        first = auth.login("one@example.test", PASSWORD)
        second = auth.login("two@example.test", PASSWORD)
        owner_id = auth.identity(first).id

        store.save_profile(first, profile("JavaScript"), None)
        assert store.profile(first)[0].technical_skills[0].label == "JavaScript"
        assert store.profile(second)[0] is None
        job = store.save_job(first, "Engineer JavaScript Python", posting())
        assert store.job(first, job)["match"].matched_skills == ["JavaScript"]
        with pytest.raises(NotFound):
            store.job(second, job)

        saved = session([row(1, 7.75)], identifier="postgres-runtime-synthetic")
        assert store.save_interview(first, saved)
        assert not store.save_interview(first, saved)
        assert store.interview(first, saved.id).questions[0].evaluation.score == 7.75
        assert store.export_interview(first, saved.id)["metrics"]["overall_score"] == 7.75
        with pytest.raises(NotFound):
            store.interview(second, saved.id)

        # These exceptions also exercise rollback before the next checkout.
        with pytest.raises(Conflict):
            with database.transaction() as unit:
                unit.add(User(email="one@example.test", password_hash="synthetic"))
        with pytest.raises(Conflict):
            with database.transaction() as unit:
                unit.execute(Interview.__table__.update().where(Interview.id == saved.id).values(owner_id="missing"))
        assert database.engine.pool.checkedout() == 0

        auth.delete_account(first, PASSWORD, confirmed=True)
        with database.transaction() as unit:
            assert unit.scalar(select(User.id).where(User.id == owner_id)) is None
            assert unit.scalar(select(Interview.id).where(Interview.id == saved.id)) is None
        assert auth.identity(second).email == "two@example.test"
    finally:
        database.engine.dispose()
        try:
            if created:
                with admin.engine.begin() as connection:
                    connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        finally:
            admin.engine.dispose()
