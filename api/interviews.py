"""Practice and mock interview routes with explicit public projections."""
from uuid import uuid4

from fastapi import APIRouter, Query, Response

from api.contracts import Answer, Draft, MockStart, Mutation, PracticeStart, Regenerate, ReportView, SessionView, SimulationView
from api.dependencies import State, Token
from database.engine import Conflict, NotFound
from database.models import utc_now
from models.mock_interview import Status
from services.active_interviews import decode
from services.mock_interview_session import elapsed

router = APIRouter(tags=["Active interviews"])
PUBLIC_QUESTION = {"id", "question", "category", "topic", "difficulty"}
VIEW = {"response_model": SessionView | SimulationView, "response_model_exclude_none": True}


def view(row, now):
    state = decode(row.kind, row.payload)
    simulation = row.kind == "mock" and state.config.mode == "Simulation" and state.status != Status.COMPLETED
    if row.kind == "mock":
        status, configuration, turns = state.status.value, state.config, state.turns
        position, remaining = max(0, len(turns) - 1), state.remaining
        duration = elapsed(state, now)
        retry = state.pending if state.status == Status.ERROR else "question" if not turns and state.status == Status.INITIALIZING else None
        reason = state.completion_reason
    else:
        status = "Finalized" if state.finalized else "Awaiting answer" if state.turns else "Initializing"
        configuration, turns = state.configuration, state.turns
        position, remaining = state.current, sum(not (turn.evaluation or turn.skipped) for turn in turns)
        duration, retry, reason = None, "question" if not state.turns and not state.finalized else None, state.completion_reason or None
    values = []
    for i, turn in enumerate(turns):
        if row.kind == "practice" and i != position and turn.question.id not in state.presented_turns:
            continue
        item = {"position": i, "question": turn.question.model_dump(include=PUBLIC_QUESTION), "answer": turn.answer or None,
                "skipped": turn.skipped}
        if not simulation:
            item.update(evaluation=turn.evaluation, evaluation_failed=turn.evaluation_failed)
            if (getattr(turn, "revealed", False) or turn.evaluation
                    or (row.kind == "mock" and state.status == Status.COMPLETED)):
                item["reference_answer"] = turn.question.reference_answer
        values.append(item)
    response_model = SimulationView if simulation else SessionView
    return response_model(id=row.id, kind=row.kind, revision=row.revision, status=status,
                       configuration=configuration, position=position, remaining=remaining, expires_at=row.expires_at,
                       operation_in_progress=bool(row.lease_until and row.lease_until > utc_now()),
                       consent_withdrawn=row.payload.get("withdrawn", False),
                       elapsed_seconds=duration, questions=values, retry_operation=retry, completion_reason=reason)


def show(state, row):
    return view(row, state.interviews.clock())


@router.post("/practice/sessions", status_code=201, **VIEW)
def create_practice(body: PracticeStart, state: State, token: Token):
    return show(state, state.interviews.start(token, "practice", body.configuration, body.job_id, body.operation_id))


@router.post("/mock/sessions", status_code=201, **VIEW)
def create_mock(body: MockStart, state: State, token: Token):
    return show(state, state.interviews.start(token, "mock", body.configuration, body.job_id, body.operation_id))


def reader(kind):
    def endpoint(id: str, state: State, token: Token):
        row = state.interviews.get(token, kind, id)
        if kind == "mock":
            current = decode(kind, row.payload)
            budget = current.config.duration_minutes
            now = state.interviews.clock()
            if budget and current.status != Status.COMPLETED and elapsed(current, now) >= budget * 60:
                try:
                    row = state.interviews.apply(token, kind, id, row.revision, uuid4(), "tick")
                except Conflict:
                    row = state.interviews.get(token, kind, id)
        return show(state, row)
    return endpoint


def mutate(kind, action, model):
    def endpoint(id: str, body: Mutation, state: State, token: Token):
        args = body.model_dump(exclude={"operation_id", "revision", "consent"})
        return show(state, state.interviews.apply(token, kind, id, body.revision, body.operation_id, action, **args))
    endpoint.__annotations__["body"] = model
    return endpoint


for kind, operations in (
    ("practice", {"draft": Draft, "answer": Answer, "skip": Mutation, "reveal": Mutation,
                  "regenerate": Regenerate, "finalize": Mutation, "retry": Mutation, "withdraw": Mutation}),
    ("mock", {"answer": Answer, "skip": Mutation, "pause": Mutation, "resume": Mutation,
              "end": Mutation, "next": Mutation, "retry": Mutation, "withdraw": Mutation}),
):
    prefix = f"/{kind}/sessions/{{id}}"
    router.add_api_route(prefix, reader(kind), methods=["GET"], name=f"get_{kind}_session", **VIEW)
    for action, model in operations.items():
        router.add_api_route(f"{prefix}/{action}", mutate(kind, action, model),
                             methods=["PATCH" if action == "draft" else "POST"], name=f"{kind}_{action}", **VIEW)


@router.get("/mock/sessions/{id}/results", response_model=ReportView)
def mock_results(id: str, state: State, token: Token, include_answers: bool = Query(False)):
    try:
        row = state.interviews.get(token, "mock", id)
    except NotFound:
        saved = state.store.interview(token, id)
        if saved.session_type != "Mock Interview":
            raise NotFound("Mock interview results are unavailable.") from None
    else:
        if decode("mock", row.payload).status != Status.COMPLETED:
            raise Conflict("Results are available after the interview ends.")
    return state.store.export_interview(token, id, include_answers=include_answers)


@router.delete("/practice/sessions/{id}", status_code=204)
def discard_practice(id: str, state: State, token: Token):
    state.interviews.discard(token, "practice", id)
    return Response(status_code=204)
