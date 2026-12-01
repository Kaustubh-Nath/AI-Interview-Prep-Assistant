from datetime import datetime, timedelta, timezone
from pathlib import Path
import json

from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher
import pytest
from sqlalchemy import event, func, inspect, select, text

from auth.service import AuthenticationError, LocalAuthentication
from database.engine import Conflict, Database, StorageError, database_url
from database.models import Answer, AuthSession, DimensionRecord, Evaluation, Interview, Job, ProfileDetail, User
from models.intelligence import CandidateContext, JobContext
from models.persistence import UserPreferences
from services.persistence_service import Persistence
from test_analytics import row, session
from test_intelligence_analysis import claim, job_payload

PASSWORD = "synthetic secure password"
CONFIG = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{(tmp_path / 'isolated.sqlite3').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(CONFIG))
    command.upgrade(config, "head")
    db = Database(database_url(url))
    db.check_schema()
    yield db
    db.engine.dispose()


@pytest.fixture
def accounts(database):
    auth = LocalAuthentication(database, hasher=PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1))
    for name in ("first", "second"):
        auth.register(f"{name}@example.test", PASSWORD)
    return (Persistence(auth), auth.login("first@example.test", PASSWORD),
            auth.login("second@example.test", PASSWORD))


def profile(*skills):
    return CandidateContext.model_validate({
        "target_role": "Data Engineer", "experience_level": "Junior",
        "technical_skills": [{"label": item} for item in skills],
        "projects": [{"label": "Synthetic Project", "technologies": ["JS"]}],
        "employment": [{"label": "Engineer", "organization": "Synthetic Org", "period": "2026"}],
        "education": [{"label": "BSc"}], "certifications": [{"label": "Synthetic Certification"}],
        "achievements": [{"label": "Synthetic achievement"}],
    })


def posting():
    return JobContext.model_validate(job_payload(
        title=claim("Engineer"), required_skills=[claim("JavaScript", kind="technical")],
        preferred_skills=[claim("Python", kind="technical")],
    ))


def test_database_configuration_and_schema_guard(tmp_path):
    assert database_url().get_backend_name() == "sqlite"
    assert database_url("postgresql://user:PRIVATE@example.test/test").drivername == "postgresql+psycopg"
    assert "PRIVATE" not in str(database_url("postgresql://user:PRIVATE@example.test/test"))
    with pytest.raises(StorageError, match="DATABASE_URL"):
        database_url("mysql://user:secret@example.test/db")
    empty = Database(database_url(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}"))
    with pytest.raises(StorageError, match="migration"):
        empty.check_schema()
    empty.engine.dispose()


def test_migration_upgrade_and_rollback_guidance_on_test_file(database):
    assert {"users", "interviews", "profile_details", "evaluation_dimensions"} <= set(inspect(database.engine).get_table_names())
    assert database.engine.dialect.name == "sqlite"
    with database.transaction() as db:
        assert db.scalar(text("PRAGMA foreign_keys")) == 1
    command.downgrade(Config(str(CONFIG)), "base")
    assert "users" not in inspect(database.engine).get_table_names()
    command.upgrade(Config(str(CONFIG)), "head")
    database.check_schema()


def test_foreign_key_and_transaction_rollback(database):
    with pytest.raises(Conflict):
        with database.transaction() as db:
            db.add(User(email="rollback@example.test", password_hash="dummy"))
            db.flush()
            db.add(AuthSession(owner_id="missing", token_hash="hashed", expires_at=datetime.now(timezone.utc)))
    with database.transaction() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0


def test_registration_generic_failure_password_and_token_storage(database):
    auth = LocalAuthentication(database, hasher=PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1))
    with pytest.raises(AuthenticationError, match="12 to 512"):
        auth.register("first@example.test", "short")
    auth.register(" FIRST@example.test ", PASSWORD)
    auth.register("first@example.test", "different password sample")
    for email in ("first@example.test", "absent@example.test"):
        with pytest.raises(AuthenticationError, match="Unable to authenticate with these credentials"):
            auth.login(email, "wrong password sample")
    token = auth.login("first@example.test", PASSWORD)
    with database.transaction() as db:
        user, session_row = db.scalar(select(User)), db.scalar(select(AuthSession))
        assert user.password_hash.startswith("$argon2id$")
        assert PASSWORD not in user.password_hash
        assert token != session_row.token_hash and len(session_row.token_hash) == 64
        assert session_row.expires_at.utcoffset() == timedelta(0)
    assert auth.identity(token).email == "first@example.test"
    auth.logout(token)
    with pytest.raises(AuthenticationError):
        auth.identity(token)


def test_throttle_and_expiry(database):
    now = [datetime(2026, 12, 1, tzinfo=timezone.utc)]
    auth = LocalAuthentication(database, clock=lambda: now[0], lifetime=timedelta(minutes=1),
                               hasher=PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1))
    auth.register("first@example.test", PASSWORD)
    for _ in range(5):
        with pytest.raises(AuthenticationError, match="credentials"):
            auth.login("first@example.test", "wrong password sample")
    with pytest.raises(AuthenticationError, match="Try again"):
        auth.login("first@example.test", PASSWORD)
    now[0] += timedelta(minutes=5)
    token = auth.login("first@example.test", PASSWORD)
    now[0] += timedelta(minutes=1)
    with pytest.raises(AuthenticationError, match="expired"):
        auth.identity(token)


def test_profile_round_trip_normalization_revision_and_isolation(accounts):
    store, first, second = accounts
    revision = store.save_profile(first, profile("JS", "JavaScript", "SAP FICO"), None)
    confirmed, saved_revision = store.profile(first)
    assert saved_revision == revision
    assert [skill.label for skill in confirmed.technical_skills] == ["JavaScript", "SAP FICO"]
    assert confirmed.projects[0].technologies == ["JavaScript"]
    assert confirmed.employment[0].organization == "Synthetic Org"
    assert store.profile(second) == (None, None)
    with pytest.raises(Conflict):
        store.delete_profile(second, revision)
    newer = store.save_profile(first, profile("SQL"), revision)
    with pytest.raises(Conflict):
        store.save_profile(first, profile("Python"), revision)
    assert store.profile(first)[1] == newer
    store.delete_profile(first, newer)
    assert store.profile(first) == (None, None)


def test_job_roundtrip_selective_delete_and_stale_compatibility(accounts):
    store, first, second = accounts
    revision = store.save_profile(first, profile("JS"), None)
    job = store.save_job(first, "Engineer: JavaScript required. Python preferred.", posting())
    saved = store.job(first, job)
    assert saved["analysis"].required_skills[0].label == "JavaScript"
    assert saved["match"].matched_skills == ["JavaScript"]
    assert not store.jobs(second)
    for operation in (store.job, store.delete_job, store.update_job_match):
        with pytest.raises(StorageError, match="unavailable"):
            operation(second, job)
    store.save_profile(first, profile("SQL"), revision)
    revised = store.job(first, job)
    assert revised["stale"] and revised["match"] is None
    store.update_job_match(first, job)
    assert not store.job(first, job)["stale"]
    store.delete_job(first, job)
    assert not store.jobs(first)


def test_interview_roundtrip_evaluations_and_zero_ai_retrieval(accounts, database, stub_groq):
    store, first, second = accounts
    value = session([row(1, 7.75, topic="SAP FICO", answer="PRIVATE RAW ANSWER"),
                     row(2, 6, legacy=True), row(3, status="Skipped"), row(4, status="Failed")])
    value.strategy = [{"action": "Maintain"}]
    assert store.save_interview(first, value)
    assert not store.save_interview(first, value)
    statements = []

    def count_statement(*args):
        statements.append(args[2])

    event.listen(database.engine, "before_cursor_execute", count_statement)
    try:
        saved = store.interview(first, value.id)
        assert len(statements) == 4  # Owner lookup, interview, questions with scalar relations, dimensions.
        statements.clear()
        assert store.interviews(first, search="engine", difficulty="Beginner")[1] == 1
        assert len(statements) == 5  # Same reads plus pagination count.
    finally:
        event.remove(database.engine, "before_cursor_execute", count_statement)
    assert saved.questions[0].evaluation.score == 7.75
    assert saved.questions[0].evaluation.assessment.weights["technical_accuracy"] == 35
    assert saved.questions[1].evaluation.assessment is None
    assert [item.status for item in saved.questions] == ["Evaluated", "Evaluated", "Skipped", "Failed"]
    assert saved.strategy == value.strategy
    assert store.interviews(first, search="%")[1] == 0
    assert store.interviews(second)[1] == 0
    assert "PRIVATE RAW ANSWER" not in json.dumps(store.export_interview(first, value.id))
    assert "PRIVATE RAW ANSWER" in json.dumps(store.export_interview(first, value.id, include_answers=True))
    for operation in (store.interview, store.delete_interview, store.export_interview, store.roadmap, store.save_roadmap):
        with pytest.raises(StorageError, match="unavailable"):
            operation(second, value.id)
    assert not store.interviews(first, search="not a role")[0]
    stub_groq[0].assert_not_called()


def test_failed_multirow_finalization_is_atomic(accounts, database):
    store, first, _ = accounts
    value = session([row(1, 7), row(1, 8)])
    with pytest.raises(Conflict):
        store.save_interview(first, value)
    with database.transaction() as db:
        assert db.scalar(select(func.count()).select_from(Interview)) == 0
        assert db.scalar(select(func.count()).select_from(Answer)) == 0


def test_mock_status_must_be_completed(accounts):
    from models.mock_interview import MockConfig

    store, first, _ = accounts
    value = session([row(1, 9)]).model_copy(update={
        "session_type": "Mock Interview",
        "configuration": MockConfig(target_role="Engineer", experience_level="Junior", mode="Simulation"),
    })
    with pytest.raises(StorageError, match="Finish"):
        store.save_interview(first, value)
    completed = value.model_copy(update={"completion_status": "Completed", "active_seconds": 13.5})
    assert store.save_interview(first, completed)
    saved = store.interview(first, completed.id)
    assert saved.configuration.mode == "Simulation" and saved.active_seconds == 13.5


def test_roadmap_preferences_and_report_ownership(accounts):
    store, first, second = accounts
    value = session([row(1, 4, missing_concepts=["Indexes"])])
    store.save_interview(first, value)
    assert store.save_roadmap(first, value.id)
    assert not store.save_roadmap(first, value.id)
    item = store.roadmap(first, value.id)[0]
    with pytest.raises(StorageError):
        store.update_roadmap_item(second, value.id, item["id"], "Completed", item["revision"])
    store.update_roadmap_item(first, value.id, item["id"], "Completed", item["revision"])
    assert store.roadmap(first, value.id)[0]["status"] == "Completed"
    with pytest.raises(Conflict):
        store.update_roadmap_item(first, value.id, item["id"], "In progress", item["revision"])
    assert store.interview(first, value.id).questions[0].evaluation.score == 4
    prefs = UserPreferences(target_role="Engineer", report_privacy="Summary only")
    revision = store.save_preferences(first, prefs, None)
    assert store.preferences(first) == (prefs, revision)
    assert store.preferences(second)[0].target_role is None


def test_export_and_account_deletion_cascades_and_revokes(accounts, database):
    store, first, second = accounts
    additional_token = store.auth.login("first@example.test", PASSWORD)
    store.save_profile(first, profile("JS"), None)
    store.save_job(first, "Engineer position", posting())
    store.save_interview(first, session([row(1, 7, answer="PRIVATE RAW ANSWER")]))
    export = json.dumps(store.export_personal_data(first))
    assert "first@example.test" in export and "second@example.test" not in export
    assert PASSWORD not in export and first not in export and "argon2" not in export
    assert "PRIVATE RAW ANSWER" not in export
    assert "PRIVATE RAW ANSWER" in json.dumps(store.export_personal_data(first, include_answers=True))
    with pytest.raises(AuthenticationError, match="Confirm"):
        store.auth.delete_account(first, PASSWORD, confirmed=False)
    with pytest.raises(AuthenticationError, match="credentials"):
        store.auth.delete_account(first, "wrong password sample", confirmed=True)
    store.auth.delete_account(first, PASSWORD, confirmed=True)
    for token in (first, additional_token):
        with pytest.raises(AuthenticationError):
            store.profile(token)
    assert store.auth.identity(second).email == "second@example.test"
    with database.transaction() as db:
        for entity in (Job, ProfileDetail, Interview, Answer, Evaluation, DimensionRecord):
            assert db.scalar(select(func.count()).select_from(entity)) == 0


def _signed_app(monkeypatch, store, token):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("APP_AUTH_MODE", "local")
    monkeypatch.setattr("ui.account._store", lambda _: store)
    app = AppTest.from_file(str(CONFIG.parent / "app.py"), default_timeout=15)
    # A server-side binding is equivalent to the state after a successful login.
    from ui.account import Binding
    app.session_state["account_binding"] = Binding(store, token)
    return app.run()


def _button(app, label):
    return next(button for button in app.button if button.label == label)


def test_authenticated_ui_restores_profile_and_logout_clears_state(accounts, monkeypatch, stub_groq):
    store, first, second = accounts
    store.save_profile(first, profile("SAP FICO"), None)
    app = _signed_app(monkeypatch, store, first)
    app.sidebar.radio[0].set_value("Candidate Intelligence").run()
    assert not app.exception
    assert app.multiselect(key="ci_skills").value == ["SAP FICO"]
    app.session_state["mi_sensitive_example"] = "Temporary"
    next(item for item in app.sidebar.button if item.label == "Sign out").click().run()
    assert "ci_profile" not in app.session_state and "mi_sensitive_example" not in app.session_state
    assert "account_binding" not in app.session_state
    with pytest.raises(AuthenticationError):
        store.auth.identity(first)
    from ui.account import Binding
    app.session_state["account_binding"] = Binding(store, second)
    app.run()
    assert "ci_profile" not in app.session_state
    stub_groq[0].assert_not_called()


def test_history_ui_loads_saved_interviews_and_deletes_only_confirmed(accounts, monkeypatch, stub_groq):
    store, first, second = accounts
    store.save_interview(first, session([row(1, 7)], identifier="first-session"))
    store.save_interview(second, session([row(2, 9)], identifier="second-session"))
    app = _signed_app(monkeypatch, store, first)
    app.sidebar.radio[0].set_value("Interview History").run()
    assert not app.exception
    assert len(app.get("download_button")) == 2
    assert _button(app, "Delete saved interview").disabled
    app.checkbox(key="history_delete_first-session").check().run()
    _button(app, "Delete saved interview").click().run()
    assert store.interviews(first)[1] == 0 and store.interviews(second)[1] == 1
    assert not app.get("download_button")
    stub_groq[0].assert_not_called()


def test_active_simulation_is_not_persisted_and_completed_session_is_idempotent(accounts, monkeypatch, stub_groq):
    from models.mock_interview import MockConfig, InterviewTurn, Reason, Status
    from services.mock_interview_session import end, initialize

    store, first, _ = accounts
    state = initialize(MockConfig(target_role="Engineer", experience_level="Junior", mode="Simulation"), {}, 0)
    evaluated = row(1, 8)
    state.turns.append(InterviewTurn(question=evaluated.question, evaluation=evaluated.evaluation.model_dump()))
    state.status = Status.AWAITING
    app = _signed_app(monkeypatch, store, first)
    app.session_state["mi_state"] = state
    app.sidebar.radio[0].set_value("Performance Analytics").run()
    assert store.interviews(first)[1] == 0 and not app.get("download_button")
    end(state, Reason.USER, 12)
    app.run()
    app.run()
    assert store.interviews(first)[1] == 1
    assert store.interview(first, state.id).questions[0].evaluation.score == 8
    stub_groq[0].assert_not_called()


def test_check_constraint_and_sanitized_connection_failure(accounts, database, monkeypatch):
    from sqlalchemy.exc import OperationalError
    from database.models import Profile

    store, first, _ = accounts
    owner = store.auth.identity(first).id
    with pytest.raises(Conflict):
        with database.transaction() as db:
            db.add(Profile(owner_id=owner, role="Engineer", level="Junior",
                           experience_months=1200, preferences={}))
    assert store.profile(first) == (None, None)

    def unavailable():
        raise OperationalError("PRIVATE SQL", {"password": "PRIVATE"}, RuntimeError("hidden"))

    monkeypatch.setattr(database.sessions, "begin", unavailable)
    with pytest.raises(StorageError) as caught:
        store.profile(first)
    assert "PRIVATE" not in str(caught.value)
    assert caught.value.__suppress_context__


def test_paginated_history_and_clear_are_owner_scoped(accounts):
    store, first, second = accounts
    store.save_interview(first, session([row(1, 8, legacy=True)], identifier="one"))
    store.save_interview(first, session([row(1, 7, legacy=True)], identifier="two"))
    store.save_interview(second, session([row(1, 9, legacy=True)], identifier="other"))
    values, total = store.interviews(first, limit=1)
    assert total == 2 and len(values) == 1
    assert store.interviews(first, limit=1, offset=1)[0][0].id != values[0].id
    store.clear_interviews(first)
    assert store.interviews(first)[1] == 0 and store.interviews(second)[1] == 1


def test_finalized_practice_retries_failed_save_without_new_ai_request(accounts, monkeypatch, respond, stub_groq):
    from test_practice_studio import generation, launch

    store, first, _ = accounts
    app = _signed_app(monkeypatch, store, first)
    original = store.save_interview
    attempts = []

    def retry_once(token, snapshot):
        attempts.append(snapshot.id)
        if len(attempts) == 1:
            raise StorageError("Synthetic database connection failure")
        return original(token, snapshot)

    monkeypatch.setattr(store, "save_interview", retry_once)
    generation(respond, "First?", "Second?")
    studio = launch(app, 2)
    _button(app, "Finalize for analytics").click().run()
    assert not store.interviews(first)[0]
    assert studio.id in app.session_state["account_pending_interviews"]
    app.run()
    assert store.interview(first, studio.id).questions[0].status == "Unanswered"
    assert attempts == [studio.id, studio.id]
    assert stub_groq[1].call_count == 1
