"""Owned profiles, jobs, history, analytics and reports."""
from fastapi import APIRouter, Query, Response

from analytics.metrics import breakdown, compare_sessions, performance, readiness
from api.contracts import (
    Breakdown, CatalogEntry, HistoryPage, JobInput, JobSummary, JobView, Preferences, ProfileEdit,
    ProfileView, ReportView, RoadmapCreate, RoadmapEdit, RoadmapItem, Summary,
)
from api.dependencies import State, Token
from config.skill_catalog import SKILL_CATALOG
from core.exceptions import InputError
from core.text import normalize_text, redact_contacts
from database.engine import NotFound
from services.job_analyzer import analyze_job
from services.report_generator import performance_pdf
from services.skill_selection import role_suggestions, search_catalog

router = APIRouter(tags=["Candidate records and analytics"])


@router.get("/profile", response_model=ProfileView)
def profile(state: State, token: Token):
    value, revision = state.store.profile(token)
    return ProfileView(profile=value, revision=revision)


@router.put("/profile", response_model=ProfileView)
def update_profile(body: ProfileEdit, state: State, token: Token):
    state.store.save_profile(token, body.profile, body.revision)
    return profile(state, token)


@router.delete("/profile", status_code=204)
def delete_profile(state: State, token: Token, revision: str = Query(min_length=1, max_length=64)):
    state.store.delete_profile(token, revision)
    return Response(status_code=204)


@router.get("/skills", response_model=list[CatalogEntry])
def skills(query: str = Query("", max_length=240), category: str | None = Query(None, max_length=100)):
    categories = [category] if category else SKILL_CATALOG
    return [CatalogEntry(category=group, skill=skill) for group in categories
            for result in search_catalog(group, query) for skill in result]


@router.get("/skills/categories", response_model=list[str])
def categories():
    return list(SKILL_CATALOG)


@router.get("/skills/suggestions", response_model=list[str])
def suggested_skills(role: str = Query(min_length=1, max_length=240)):
    return role_suggestions(role)


@router.post("/jobs/analyze", response_model=JobView, status_code=201)
def analyze(body: JobInput, state: State, token: Token):
    safe = redact_contacts(normalize_text(body.description))
    if not safe.strip():
        raise InputError("Enter a job description with usable text.")
    state.interviews.consume_ai(token)
    with state.interviews.client_factory() as client:
        analysis = analyze_job(client, safe)
    identity = state.store.save_job(token, body.description, analysis)
    return state.store.job(token, identity)


@router.get("/jobs", response_model=list[JobSummary])
def jobs(state: State, token: Token, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    return state.store.jobs(token, offset=offset, limit=limit)


@router.get("/jobs/{id}", response_model=JobView)
def job(id: str, state: State, token: Token):
    return state.store.job(token, id)


@router.post("/jobs/{id}/compatibility", response_model=JobView)
def compatibility(id: str, state: State, token: Token):
    state.store.update_job_match(token, id)
    return state.store.job(token, id)


@router.delete("/jobs/{id}", status_code=204)
def delete_job(id: str, state: State, token: Token):
    state.store.delete_job(token, id)
    return Response(status_code=204)


@router.get("/history", response_model=HistoryPage)
def history(state: State, token: Token, search: str = Query("", max_length=240),
            session_type: str | None = Query(None, max_length=40), category: str | None = Query(None, max_length=30),
            difficulty: str | None = Query(None, max_length=30), newest: bool = True,
            offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    rows, total = state.store.interviews(token, search=search, session_type=session_type, category=category,
                                       difficulty=difficulty, newest=newest, offset=offset, limit=limit)
    items = []
    for row in rows:
        metrics = performance(row)
        items.append(dict(id=row.id, role=row.role, category=row.category, session_type=row.session_type,
                          recorded_at=row.recorded_at, difficulty=row.configuration.difficulty,
                          completion_status=row.completion_status, completion_reason=row.completion_reason,
                          score=metrics["overall_score"], assessment_coverage=metrics["assessment_coverage"]))
    return HistoryPage(items=items, total=total, offset=offset, limit=limit)


@router.get("/history/{id}", response_model=ReportView)
def history_detail(id: str, state: State, token: Token):
    return state.store.export_interview(token, id)


@router.delete("/history/{id}", status_code=204)
def delete_history_item(id: str, state: State, token: Token):
    state.store.delete_interview(token, id)
    return Response(status_code=204)


@router.delete("/history", status_code=204)
def delete_history(state: State, token: Token, confirmed: bool = False):
    if not confirmed:
        raise InputError("Confirm clearing all saved interview history.")
    state.store.clear_interviews(token)
    return Response(status_code=204)


@router.get("/analytics/summary", response_model=Summary)
def summary(state: State, token: Token, session_id: str = Query(min_length=1, max_length=64)):
    row = state.store.interview(token, session_id)
    metrics = performance(row)
    return {**metrics, "preparation_indicator": readiness(metrics)}


def grouping(field):
    def endpoint(state: State, token: Token, session_id: str = Query(min_length=1, max_length=64)):
        return breakdown(state.store.interview(token, session_id).questions, field)
    return endpoint


for path, field in {"topics": "topic", "skills": "skill", "categories": "category"}.items():
    router.add_api_route(f"/analytics/{path}", grouping(field), methods=["GET"],
                         response_model=list[Breakdown], name=f"analytics_{path}")


@router.get("/analytics/compare", response_model=dict)
def compare(state: State, token: Token, first: str = Query(min_length=1, max_length=64),
            second: str = Query(min_length=1, max_length=64)):
    return compare_sessions(state.store.interview(token, first), state.store.interview(token, second))


@router.get("/analytics/trends", response_model=dict)
def trends(state: State, token: Token, limit: int = Query(20, ge=1, le=50)):
    rows, total = state.store.interviews(token, limit=limit)
    rows.reverse()
    return {"total": total,
            "points": [{"id": row.id, "date": row.recorded_at, **performance(row)} for row in rows],
            "comparisons": [compare_sessions(a, b) for a, b in zip(rows, rows[1:])]}


@router.get("/roadmaps", response_model=list[str])
def roadmaps(state: State, token: Token, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    return state.store.roadmap_ids(token, offset=offset, limit=limit)


@router.post("/roadmaps", response_model=list[RoadmapItem])
def create_roadmap(body: RoadmapCreate, state: State, token: Token):
    state.store.save_roadmap(token, body.session_id, job_id=body.job_id)
    return roadmap(body.session_id, state, token)


@router.get("/roadmaps/{id}", response_model=list[RoadmapItem])
def roadmap(id: str, state: State, token: Token):
    if items := state.store.roadmap(token, id):
        return items
    raise NotFound("Saved roadmap is unavailable.")


@router.patch("/roadmaps/{id}/items/{item_id}", response_model=list[RoadmapItem])
def update_roadmap(id: str, item_id: str, body: RoadmapEdit, state: State, token: Token):
    state.store.update_roadmap_item(token, id, item_id, body.status, body.revision)
    return roadmap(id, state, token)


@router.delete("/roadmaps/{id}", status_code=204)
def delete_roadmap(id: str, state: State, token: Token):
    state.store.delete_roadmap(token, id)
    return Response(status_code=204)


@router.get("/reports/{session_id}/json", response_model=ReportView)
def report_json(session_id: str, response: Response, state: State, token: Token, include_answers: bool = False):
    response.headers["Content-Disposition"] = 'attachment; filename="interview-report.json"'
    return state.store.export_interview(token, session_id, include_answers=include_answers)


@router.get("/reports/{session_id}/pdf", response_class=Response,
            responses={200: {"content": {"application/pdf": {}}}})
def report_pdf(session_id: str, state: State, token: Token, include_answers: bool = False):
    data = state.store.export_interview(token, session_id, include_answers=include_answers)
    return Response(performance_pdf(data), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="interview-report.pdf"'})


@router.get("/preferences", response_model=Preferences)
def preferences(state: State, token: Token):
    value, revision = state.store.preferences(token)
    return Preferences(preferences=value, revision=revision)


@router.put("/preferences", response_model=Preferences)
def update_preferences(body: Preferences, state: State, token: Token):
    state.store.save_preferences(token, body.preferences, body.revision)
    return preferences(state, token)
