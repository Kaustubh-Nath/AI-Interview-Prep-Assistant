"""HTTP tests use migrated, disposable SQLite files and synthetic Groq replies."""
from contextlib import nullcontext
from datetime import timedelta
from threading import Event
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.security import ApiSettings, COOKIE, MAX_BODY
from core.exceptions import ProviderError
from database.models import ActiveInterview, utc_now
from test_phase6_storage import PASSWORD, database, posting, profile
from test_practice_session import draft, dimension_feedback

BASE = "/api/v1"
ORIGIN = "http://localhost:5173"
HEADERS = {"X-Interview-CSRF": "1", "Origin": ORIGIN}


class SyntheticAI:
    def __init__(self):
        self.calls = 0
        self.failure = False
        self.started = Event()
        self.release = Event()
        self.block = False

    def questions(self, client, config, context, *, count=None, excluded=(), strategy=None):
        from models.practice import PracticeQuestion
        self.calls += 1
        if self.failure:
            raise ProviderError("SENSITIVE UPSTREAM BODY", "timeout")
        if self.block:
            self.started.set()
            assert self.release.wait(8)
        return [PracticeQuestion(id=uuid4().hex, **draft(
            f"Question {self.calls}.{position}?", config.category if config.category != "Mixed" else "Technical",
            config.difficulty)) for position in range(count or config.question_count)]

    def evaluation(self, client, question, answer):
        from models.practice import PracticeEvaluation
        from models.mock_interview import MockEvaluation
        self.calls += 1
        return (MockEvaluation if hasattr(self, "mock") else PracticeEvaluation)(
            score=5, demonstrated_concepts=["Demonstrated knowledge"],
            strengths=["A strength"], weaknesses=["A weakness"], missing_concepts=["Private concept"],
            factual_corrections=[], clarity_and_relevance="Clear", recommendations=["Practice"],
            improved_answer="Synthetic improved answer")


@pytest.fixture
def web(database, monkeypatch):
    ai = SyntheticAI()
    monkeypatch.setattr("services.active_interviews.generate_practice_questions", ai.questions)
    monkeypatch.setattr("services.active_interviews.evaluate_practice_answer", ai.evaluation)
    monkeypatch.setattr("services.mock_interview_session.generate_practice_questions", ai.questions)
    monkeypatch.setattr("services.mock_interview_session.evaluate_mock_answer", ai.evaluation)
    app = create_app(ApiSettings((ORIGIN,), False, True), database.engine.url, client_factory=lambda: nullcontext(object()))
    with TestClient(app, headers=HEADERS) as browser:
        yield browser, ai


def sign_in(browser, address="first@example.test"):
    payload = {"email": address, "password": PASSWORD}
    assert browser.post(BASE + "/auth/register", json=payload).status_code == 204
    response = browser.post(BASE + "/auth/login", json=payload)
    assert response.status_code == 200, response.text
    assert response.json() == {"email": address}
    assert "HttpOnly" in response.headers["set-cookie"]


def start(browser, kind="practice", **changes):
    config = {"target_role": "Analyst", "experience_level": "Junior", "category": "Technical",
              "question_count": 3, **changes}
    return browser.post(f"{BASE}/{kind}/sessions", json={
        "configuration": config, "consent": True, "operation_id": str(uuid4())})


def mutate(browser, state, action, *, operation=None, **fields):
    prefix = f'{BASE}/{state["kind"]}/sessions/{state["id"]}/{action}'
    return browser.request("PATCH" if action == "draft" else "POST", prefix, json={
        "revision": state["revision"], "operation_id": operation or str(uuid4()), **fields})


def test_health_readiness_openapi_and_browser_contract(web):
    browser, _ = web
    assert browser.get("/health").json() == {"status": "ok"}
    assert browser.get("/ready").status_code == 200
    assert browser.get("/docs").status_code == 200
    spec = browser.get("/openapi.json").json()
    assert spec["paths"][BASE + "/profile"]["get"]["security"]
    assert browser.get(BASE + "/profile").status_code == 401
    assert browser.post(BASE + "/auth/register", headers={"X-Interview-CSRF": ""}, json={}).status_code == 403
    assert browser.post(BASE + "/auth/register", headers={"Origin": "https://untrusted.example"}, json={}).status_code == 403
    assert browser.options(BASE + "/profile", headers={"Access-Control-Request-Method": "PUT",
        "Access-Control-Request-Headers": "x-interview-csrf"}).headers["access-control-allow-origin"] == ORIGIN
    assert browser.post(BASE + "/auth/register", content=b"x" * (MAX_BODY + 1)).status_code == 413
    invalid = browser.post(BASE + "/auth/register", json={"email": "SECRET"})
    assert invalid.status_code == 422 and "SECRET" not in invalid.text


def test_readiness_requires_current_schema(tmp_path):
    from database.engine import database_url
    app = create_app(ApiSettings(), database_url(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}"))
    with TestClient(app) as browser:
        assert browser.get("/health").status_code == 200
        assert browser.get("/ready").status_code == 503


def test_auth_revocation_and_account_deletion(web):
    browser, _ = web
    sign_in(browser)
    token = browser.cookies.get(COOKIE)
    assert browser.get(BASE + "/auth/me").status_code == 200
    assert browser.post(BASE + "/auth/logout").status_code == 204
    browser.cookies.set(COOKIE, token)
    assert browser.get(BASE + "/auth/me").status_code == 401
    browser.cookies.clear()
    sign_in(browser)
    assert browser.request("DELETE", BASE + "/account", json={"password": PASSWORD, "confirmed": True}).status_code == 204
    assert browser.get(BASE + "/account/export").status_code == 401


def test_auth_session_expiry(web):
    browser, _ = web
    sign_in(browser)
    auth = browser.app.state.store.auth
    auth.clock = lambda: utc_now() + timedelta(hours=9)
    assert browser.get(BASE + "/auth/me").status_code == 401


def test_profile_skills_job_staleness_and_cross_user_access(web, monkeypatch):
    browser, ai = web
    sign_in(browser)
    candidate = profile("JS", "Python").model_dump(mode="json")
    saved = browser.put(BASE + "/profile", json={"profile": candidate})
    assert saved.json()["profile"]["technical_skills"][0]["label"] == "JavaScript"
    assert browser.get(BASE + "/skills", params={"query": "JS"}).status_code == 200
    assert browser.get(BASE + "/skills/suggestions", params={"role": "Data Engineer"}).json()
    remote = []
    monkeypatch.setattr("api.records.analyze_job", lambda client, text: remote.append(text) or posting())
    job = browser.post(BASE + "/jobs/analyze", json={"description": "Engineer JavaScript Python", "consent": True})
    assert job.status_code == 201, job.text
    job_id = job.json()["id"]
    candidate["technical_skills"][0]["label"] = "Go"
    assert browser.put(BASE + "/profile", json={"profile": candidate, "revision": saved.json()["revision"]}).status_code == 200
    assert browser.get(f"{BASE}/jobs/{job_id}").json()["stale"]
    assert browser.post(f"{BASE}/jobs/{job_id}/compatibility").json()["stale"] is False
    assert len(remote) == 1 and ai.calls == 0
    sign_in(browser, "second@example.test")
    assert browser.get(f"{BASE}/jobs/{job_id}").status_code == 404
    assert browser.get(BASE + "/jobs").json() == []


def test_practice_lifecycle_archives_and_reports_without_extra_ai(web):
    browser, ai = web
    sign_in(browser)
    created = start(browser)
    assert created.status_code == 201, created.text
    initial = created.json()
    assert len(initial["questions"]) == 1 and "reference_answer" not in initial["questions"][0]
    next_turn = mutate(browser, initial, "draft", position=1, answer="Draft").json()
    assert next_turn["position"] == 1
    assert mutate(browser, initial, "reveal").status_code == 409
    question = next_turn["questions"][-1]["question"]
    after = mutate(browser, next_turn, "answer", question_id=question["id"], answer="Synthetic answer",
                   consent=True).json()
    assert after["questions"][-1]["evaluation"]["score"] == 5
    operation = str(uuid4())
    finish = mutate(browser, after, "finalize", operation=operation)
    assert finish.status_code == 200 and finish.json()["status"] == "Finalized"
    assert mutate(browser, after, "finalize", operation=operation).status_code == 200
    case = initial["id"]
    assert browser.get(BASE + "/history").json()["total"] == 1
    assert browser.get(BASE + "/analytics/summary", params={"session_id": case}).json()["overall_score"] == 5
    assert browser.get(f"{BASE}/reports/{case}/pdf").content.startswith(b"%PDF")
    report = browser.get(f"{BASE}/reports/{case}/json").json()
    assert report["includes_answers"] is False and "answer" not in report["questions"][-1]
    assert browser.get(f"{BASE}/reports/{case}/json?include_answers=true").json()["questions"][-1]["answer"] == "Synthetic answer"
    saved = browser.post(BASE + "/roadmaps", json={"session_id": case})
    assert saved.status_code == 200, saved.text
    item = saved.json()[0]
    assert browser.patch(f'{BASE}/roadmaps/{case}/items/{item["id"]}', json={
        "status": "Completed", "revision": item["revision"]}).status_code == 200
    assert browser.delete(f"{BASE}/roadmaps/{case}").status_code == 204
    assert ai.calls == 2
    sign_in(browser, "second@example.test")
    assert browser.get(f"{BASE}/reports/{case}/json").status_code == 404
    assert browser.get(f"{BASE}/practice/sessions/{case}").status_code == 404


def test_mock_recovery_simulation_hide_feedback_and_adaptive_archive(web):
    browser, ai = web
    sign_in(browser)
    ai.mock = True
    state = start(browser, "mock", mode="Simulation").json()
    assert browser.get(f'{BASE}/mock/sessions/{state["id"]}/results').status_code == 409
    ai.failure = True
    response = mutate(browser, state, "answer", question_id=state["questions"][0]["question"]["id"],
                      answer="Answer without contact details", consent=True)
    assert response.status_code == 200
    state = response.json()
    assert state["status"] == "Recoverable error" and "SENSITIVE" not in response.text
    assert "evaluation" not in state["questions"][0] and "reference_answer" not in state["questions"][0]
    ai.failure = False
    state = mutate(browser, state, "retry").json()
    assert len(state["questions"]) == 2 and "evaluation" not in state["questions"][0]
    state = mutate(browser, state, "end").json()
    result = browser.get(f'{BASE}/mock/sessions/{state["id"]}/results').json()
    assert result["session"]["strategy"][1]["action"] == "follow_up"
    assert result["metrics"]["evaluations"] == 1


def test_active_expiration_and_withdrawal(web, database):
    browser, ai = web
    sign_in(browser)
    state = start(browser).json()
    changed = mutate(browser, state, "withdraw").json()
    assert mutate(browser, changed, "answer", question_id=state["questions"][0]["question"]["id"],
                  answer="Synthetic", consent=True).status_code == 409
    assert ai.calls == 1
    with database.transaction() as db:
        db.get(ActiveInterview, state["id"]).expires_at = utc_now() - timedelta(seconds=1)
    assert browser.get(f'{BASE}/practice/sessions/{state["id"]}').status_code == 404


def test_simultaneous_generation_is_rejected_without_duplicate_ai(web):
    browser, ai = web
    sign_in(browser)
    state = start(browser).json()
    ai.block = True
    with ThreadPoolExecutor() as pool:
        active = pool.submit(mutate, browser, state, "regenerate")
        try:
            assert ai.started.wait(5)
            assert mutate(browser, state, "regenerate").status_code == 409
        finally:
            ai.release.set()
        assert active.result().status_code == 200
    assert ai.calls == 2

def test_completed_history_deletion_removes_active_copy(web):
    browser, ai = web
    sign_in(browser)
    state = start(browser).json()
    done = mutate(browser, state, "finalize").json()
    assert browser.get(f'{BASE}/practice/sessions/{done["id"]}').status_code == 200
    assert mutate(browser, done, "withdraw").status_code == 409
    assert browser.delete(BASE + "/history").status_code == 400
    assert browser.delete(BASE + "/history?confirmed=true").status_code == 204
    assert browser.get(f'{BASE}/practice/sessions/{done["id"]}').status_code == 404
    assert browser.get(BASE + "/history").json()["total"] == 0
    assert ai.calls == 1


def test_failed_practice_creation_can_recover_with_same_id(web):
    browser, ai = web
    sign_in(browser)
    create = {"configuration": {"target_role": "Analyst", "experience_level": "Junior",
                                 "category": "Technical", "question_count": 1},
              "operation_id": str(uuid4()), "consent": True}
    ai.failure = True
    first = browser.post(f"{BASE}/practice/sessions", json=create)
    assert first.status_code == 504 and "SENSITIVE" not in first.text
    state = browser.post(f"{BASE}/practice/sessions", json=create).json()
    assert state["retry_operation"] == "question" and ai.calls == 1
    ai.failure = False
    recovered = mutate(browser, state, "retry").json()
    assert recovered["id"] == state["id"] and len(recovered["questions"]) == 1 and ai.calls == 2


def test_mock_pause_resume_deadline_and_restore(web):
    browser, ai = web
    sign_in(browser)
    clock = [1000.0]
    browser.app.state.interviews.clock = lambda: clock[0]
    state = start(browser, "mock", duration_minutes=5).json()
    clock[0] += 60
    paused = mutate(browser, state, "pause").json()
    assert paused["elapsed_seconds"] == 60
    clock[0] += 360
    path = f'{BASE}/mock/sessions/{state["id"]}'
    restored = browser.get(path).json()
    assert restored["status"] == "Paused" and restored["elapsed_seconds"] == 60
    resumed = mutate(browser, restored, "resume").json()
    assert resumed["status"] == "Awaiting answer"
    clock[0] += 240
    completed = browser.get(path).json()
    assert completed["completion_reason"] == "Time limit reached"
    assert browser.get(BASE + "/history").json()["total"] == 1
    assert ai.calls == 1


def test_database_ai_quota_interrupts_before_provider(web):
    browser, ai = web
    sign_in(browser)
    state = start(browser).json()
    for _ in range(19):
        state = mutate(browser, state, "regenerate").json()
    rejected = mutate(browser, state, "regenerate")
    assert rejected.status_code == 429
    assert ai.calls == 20

def test_withdrawal_invalidates_in_flight_result(web):
    browser, ai = web
    sign_in(browser)
    state = start(browser).json()
    ai.block = True
    with ThreadPoolExecutor() as pool:
        active = pool.submit(mutate, browser, state, "regenerate")
        try:
            assert ai.started.wait(5)
            withdrawn = mutate(browser, state, "withdraw")
            assert withdrawn.status_code == 200 and withdrawn.json()["consent_withdrawn"]
        finally:
            ai.release.set()
        assert active.result().status_code == 409
    assert withdrawn.json()["questions"] == state["questions"]
    assert mutate(browser, withdrawn.json(), "regenerate").status_code == 409
    assert ai.calls == 2

def test_archive_failure_rolls_back_and_allows_finalize_retry(web, monkeypatch):
    from database.engine import StorageError
    from database.repository import OwnedRepository

    browser, ai = web
    sign_in(browser)
    state = start(browser).json()
    original = OwnedRepository.save_interview

    def fail_after_writing(repository, snapshot):
        original(repository, snapshot)
        repository.session.flush()
        raise StorageError("Synthetic failure before commit.")

    monkeypatch.setattr(OwnedRepository, "save_interview", fail_after_writing)
    failed = mutate(browser, state, "finalize")
    assert failed.status_code == 503
    assert browser.get(BASE + "/history").json()["total"] == 0
    active = browser.get(f'{BASE}/practice/sessions/{state["id"]}').json()
    assert active["revision"] == state["revision"] and not active["operation_in_progress"]
    monkeypatch.setattr(OwnedRepository, "save_interview", original)
    assert mutate(browser, active, "finalize").json()["status"] == "Finalized"
    assert browser.get(BASE + "/history").json()["total"] == 1
    assert ai.calls == 1


def test_production_mode_fails_closed_without_managed_identity(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_AUTH_MODE", "local")
    with pytest.raises(ValueError, match="managed identity"):
        create_app()


def test_insecure_cookie_configuration_requires_loopback():
    with pytest.raises(ValueError, match="loopback"):
        ApiSettings.from_values({
            "API_ALLOWED_ORIGINS": "https://frontend.example.invalid",
            "API_SECURE_COOKIE": "false",
        })
    assert ApiSettings.from_values({"API_SECURE_COOKIE": "false"}).secure_cookie is False
    assert ApiSettings.from_values({}).secure_cookie is True


def test_private_response_headers_apply_to_success_and_rejections(web):
    browser, _ = web
    for result in (
        browser.get("/health"),
        browser.get(BASE + "/profile"),
        browser.post(BASE + "/auth/register", headers={"X-Interview-CSRF": ""}, json={}),
        browser.post(BASE + "/auth/register", content=b"x" * (MAX_BODY + 1)),
    ):
        assert result.headers["cache-control"] == "no-store"
        assert result.headers["x-content-type-options"] == "nosniff"
        assert result.headers["x-frame-options"] == "DENY"
        assert result.headers["referrer-policy"] == "no-referrer"
        assert "frame-ancestors 'none'" in result.headers["content-security-policy"]
    assert "content-security-policy" not in browser.get("/docs").headers

def test_secure_session_cookie_attributes(database):
    app = create_app(ApiSettings(local_auth=True), database.engine.url)
    with TestClient(app, base_url="https://testserver", headers={"X-Interview-CSRF": "1"}) as browser:
        credentials = {"email": "cookie@example.test", "password": PASSWORD}
        assert browser.post(BASE + "/auth/register", json=credentials).status_code == 204
        result = browser.post(BASE + "/auth/login", json=credentials)
        assert result.status_code == 200
        attributes = result.headers["set-cookie"].lower().split("; ")
        assert {"secure", "httponly", "samesite=lax", "path=/api/v1"} <= set(attributes)
        assert browser.get(BASE + "/auth/me").status_code == 200
        assert browser.get("http://testserver" + BASE + "/auth/me").status_code == 401
