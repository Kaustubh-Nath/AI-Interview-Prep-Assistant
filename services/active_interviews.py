"""Server-owned interview state with a short transaction on each side of AI work."""

from dataclasses import fields
from datetime import datetime, timedelta
from hashlib import sha256
from time import time
from uuid import uuid4

from pydantic import TypeAdapter
from sqlalchemy import delete, select, update

from auth.service import LocalAuthentication
from core.exceptions import InputError, InterviewError
from core.text import redact_contacts
from database.engine import Conflict, NotFound, StorageError
from database.models import ActiveInterview, AttemptBucket, utc_now
from database.repository import OwnedRepository
from models.mock_interview import InterviewState, Reason, Status
from models.practice import PracticeConfig
from services import mock_interview_session as mock
from services.analytics_history import completed_snapshots
from services.answer_evaluator import evaluate_practice_answer
from services.practice_session import PracticeSession, PracticeTurn, practice_context
from services.question_generator import generate_practice_questions

TURN = TypeAdapter(PracticeTurn)
LIFETIME = timedelta(hours=24)
LEASE = timedelta(hours=1)


def pack_practice(state):
    data = {item.name: getattr(state, item.name) for item in fields(state)
            if item.name not in {"turns", "presented_turns", "context_fingerprint", "configuration", "created_at"}}
    return {**data, "turns": [TURN.dump_python(turn, mode="json") for turn in state.turns],
            "presented_turns": [TURN.dump_python(turn, mode="json") for turn in state.presented_turns.values()],
            "context_fingerprint": state.context_fingerprint.hex(), "created_at": state.created_at.isoformat(),
            "configuration": state.configuration.model_dump(mode="json")}


def unpack_practice(data):
    turns = [TURN.validate_python(turn) for turn in data["turns"]]
    lookup = {turn.question.id: turn for turn in turns}
    presented = [TURN.validate_python(turn) for turn in data["presented_turns"]]
    return PracticeSession(**{**data, "turns": turns,
        "presented_turns": {turn.question.id: lookup.get(turn.question.id, turn) for turn in presented},
        "created_at": datetime.fromisoformat(data["created_at"]),
        "configuration": PracticeConfig.model_validate(data["configuration"]),
        "context_fingerprint": bytes.fromhex(data["context_fingerprint"])})


class ActiveInterviews:
    def __init__(self, auth, client_factory, *, clock=time):
        self.auth = auth
        self.client_factory = client_factory
        self.clock = clock

    @staticmethod
    def _row(db, owner, kind, ident):
        row = db.scalar(select(ActiveInterview).where(
            ActiveInterview.id == ident, ActiveInterview.owner_id == owner, ActiveInterview.kind == kind,
            ActiveInterview.expires_at > utc_now()))
        if row is None:
            raise NotFound("The interview is unavailable or expired.")
        return row

    @staticmethod
    def _context(repo, config, kind, job_id):
        profile, revision = repo.profile() if config.use_profile else (None, None)
        if config.use_profile and profile is None:
            raise Conflict("Confirm a candidate profile first.")
        if config.use_job and not job_id:
            raise InputError("Select a saved job for personalization.")
        job = repo.get_job(job_id)["analysis"] if config.use_job else None
        context = mock.context_for(config, profile, job) if kind == "mock" else practice_context(config, profile, job)
        return context, revision

    def consume_ai(self, token):
        with self.auth.db.transaction() as db:
            owner = self.auth.owner(db, token).id
            self._quota(db, owner, utc_now())

    @staticmethod
    def _quota(db, owner, now):
        window = int(now.timestamp()) // 300
        db.execute(delete(AttemptBucket).where(AttemptBucket.key == "api-ai:" + owner, AttemptBucket.window < window - 1))
        if not LocalAuthentication._bucket(db, "api-ai:" + owner, window, 20):
            raise RateLimited("Too many AI requests. Try again in a few minutes.")

    def start(self, token, kind, config, job_id, operation):
        try:
            row, created = self._initialize(token, kind, config, job_id, operation)
        except Conflict:
            owner = self.auth.identity(token).id
            ident = self._id(owner, kind, operation)
            try:
                return self.get(token, kind, ident)
            except NotFound:
                raise Conflict("Could not reserve an interview. Retry with the same operation ID.") from None
        return self.apply(token, kind, row.id, 1, operation, "generate") if created else row

    @staticmethod
    def _id(owner, kind, operation):
        return sha256(f"{owner}:{kind}:{operation}".encode()).hexdigest()

    def _initialize(self, token, kind, config, job_id, operation):
        with self.auth.db.transaction() as db:
            owner = self.auth.owner(db, token).id
            ident = self._id(owner, kind, operation)
            existing = db.get(ActiveInterview, ident)
            if existing is not None:
                return self._row(db, owner, kind, ident), False
            db.execute(delete(ActiveInterview).where(
                ActiveInterview.owner_id == owner, ActiveInterview.expires_at <= utc_now()))
            context, profile_revision = self._context(OwnedRepository(db, owner), config, kind, job_id)
            state = mock.initialize(config, context, self.clock()) if kind == "mock" else PracticeSession.start(config, context, [])
            state.id = ident
            payload = {"version": 1, "state": state.model_dump(mode="json") if kind == "mock" else pack_practice(state),
                       "job_id": job_id if config.use_job else None, "profile_revision": profile_revision}
            row = ActiveInterview(id=ident, owner_id=owner, kind=kind, revision=1,
                                  expires_at=utc_now() + LIFETIME, payload=payload)
            db.add(row)
        return row, True

    def get(self, token, kind, ident):
        with self.auth.db.transaction() as db:
            owner = self.auth.owner(db, token).id
            return self._row(db, owner, kind, ident)

    def discard(self, token, kind, ident):
        with self.auth.db.transaction() as db:
            owner = self.auth.owner(db, token).id
            row = self._row(db, owner, kind, ident)
            if row.lease_until and row.lease_until > utc_now():
                raise Conflict("Wait until the current interview operation finishes.")
            removed = db.execute(delete(ActiveInterview).where(
                ActiveInterview.id == ident, ActiveInterview.owner_id == owner,
                ActiveInterview.revision == row.revision,
                (ActiveInterview.lease_until.is_(None) | (ActiveInterview.lease_until <= utc_now())),
            )).rowcount
            if not removed:
                raise Conflict("The interview changed before it could be discarded.")

    def apply(self, token, kind, ident, revision, operation, action, **arguments):
        operation = str(operation)
        if action == "withdraw":
            return self._withdraw(token, kind, ident, revision, operation)
        reservation = uuid4().hex
        with self.auth.db.transaction() as db:
            owner = self.auth.owner(db, token).id
            row = self._row(db, owner, kind, ident)
            if row.last_operation == operation:
                return row
            now = utc_now()
            if row.revision != revision or (row.lease_until and row.lease_until > now):
                raise Conflict("The interview changed or is busy. Reload its current revision.")
            payload = dict(row.payload)
            state = decode(kind, payload)
            was_done = state.status == Status.COMPLETED if kind == "mock" else state.finalized
            if was_done:
                raise Conflict("This interview has already been finalized.")
            config = state.config if kind == "mock" else state.configuration
            uses_ai = action in {"generate", "answer", "regenerate", "next", "retry"} or (kind == "mock" and action == "skip")
            context = {}
            if uses_ai:
                if payload.get("withdrawn"):
                    raise Conflict("AI consent was withdrawn. End this interview or start a new one.")
                repo = OwnedRepository(db, owner)
                context, current_revision = self._context(repo, config, kind, payload["job_id"])
                if current_revision != payload["profile_revision"] or not (
                    mock.context_matches(state, context) if kind == "mock" else state.matches_context(context)
                ):
                    raise Conflict("Personalization changed. Start a new interview to use the updated context.")
                self._quota(db, owner, now)
            claimed = db.execute(update(ActiveInterview).where(
                ActiveInterview.id == ident, ActiveInterview.owner_id == owner, ActiveInterview.revision == revision,
                (ActiveInterview.lease_until.is_(None) | (ActiveInterview.lease_until <= now)),
            ).values(operation=reservation, lease_until=now + LEASE)).rowcount
            if not claimed:
                raise Conflict("Another operation is in progress.")
        failure = None
        try:
            if kind == "mock":
                self._mock(state, action, context, **arguments)
            else:
                self._practice(state, action, context, **arguments)
        except ValueError:
            failure = InputError("This operation is not valid for the current interview state.")
        except InterviewError as error:
            failure = error
        except Exception:
            self._release(token, owner, ident, reservation)
            raise StorageError("The interview operation could not be completed.") from None
        try:
            return self._commit(token, kind, ident, revision, operation, reservation,
                                payload, state, config, context, uses_ai, failure)
        except StorageError:
            self._release(token, owner, ident, reservation)
            raise

    def _release(self, token, owner, ident, reservation):
        try:
            with self.auth.db.transaction() as db:
                self.auth.owner(db, token)
                db.execute(update(ActiveInterview).where(
                    ActiveInterview.id == ident, ActiveInterview.owner_id == owner,
                    ActiveInterview.operation == reservation,
                ).values(operation=None, lease_until=None))
        except StorageError:
            # An unavailable database or revoked token leaves the lease to expire.
            pass

    def _commit(self, token, kind, ident, revision, operation, reservation,
                payload, state, config, context, uses_ai, failure):
        with self.auth.db.transaction() as db:
            owner = self.auth.owner(db, token).id
            guarded = db.execute(update(ActiveInterview).where(
                ActiveInterview.id == ident, ActiveInterview.owner_id == owner,
                ActiveInterview.revision == revision, ActiveInterview.operation == reservation,
            ).values(updated_at=utc_now())).rowcount
            row = self._row(db, owner, kind, ident)
            if not guarded:
                raise Conflict("The interview changed before the operation finished.")
            if uses_ai:
                # Consent and source revisions must still match before committing returned data.
                try:
                    latest, latest_revision = self._context(OwnedRepository(db, owner), config, kind, payload["job_id"])
                    if latest != context or latest_revision != payload["profile_revision"]:
                        failure = Conflict("Personalization changed during the request. Start a new interview.")
                except (Conflict, NotFound):
                    failure = Conflict("Personalization changed during the request. Start a new interview.")
                if isinstance(failure, Conflict):
                    state = decode(kind, payload)
            row.operation = row.lease_until = None
            if failure is None or (uses_ai and not isinstance(failure, (InputError, Conflict))):
                row.payload = {**payload, "state": state.model_dump(mode="json") if kind == "mock" else pack_practice(state)}
                row.revision += 1
                row.last_operation = operation
                archive = completed_snapshots(state if kind == "mock" else None, state if kind == "practice" else None)
                if snapshot := next(archive, None):
                    OwnedRepository(db, owner).save_interview(snapshot)
        if failure:
            raise failure
        return row

    def _withdraw(self, token, kind, ident, revision, operation):
        with self.auth.db.transaction() as db:
            owner = self.auth.owner(db, token).id
            row = self._row(db, owner, kind, ident)
            if row.last_operation == operation:
                return row
            state = decode(kind, row.payload)
            completed = state.status == Status.COMPLETED if kind == "mock" else state.finalized
            if completed or row.revision != revision:
                raise Conflict("The interview changed or is already complete.")
            changed = db.execute(update(ActiveInterview).where(
                ActiveInterview.id == ident, ActiveInterview.owner_id == owner, ActiveInterview.revision == revision,
            ).values(payload={**row.payload, "withdrawn": True}, revision=revision + 1, last_operation=operation,
                     operation=None, lease_until=None)).rowcount
            if not changed:
                raise Conflict("The interview changed before consent could be withdrawn.")
            return row

    def _practice(self, state, action, context, **args):
        if state.finalized:
            raise ValueError()
        if not state.turns and action not in {"retry", "generate", "finalize"}:
            raise ValueError()
        if action in {"generate", "retry"}:
            if state.turns:
                raise ValueError()
            with self.client_factory() as client:
                questions = generate_practice_questions(client, state.configuration, context)
            state.turns = [PracticeTurn(question) for question in questions]
        elif action == "finalize":
            state.finalize("User finalized practice")
            return
        else:
            turn = state.turns[state.current]
            if action == "draft":
                state.current = args["position"]
                turn = state.turns[state.current] if state.current < len(state.turns) else None
                if turn is None:
                    raise ValueError()
                if args["answer"] is not None:
                    turn.answer = args["answer"]
            elif action == "skip":
                state.skip()
            elif action == "reveal":
                turn.revealed = True
            elif action == "answer":
                answer = args["answer"].strip()
                if turn.question.id != args["question_id"] or not redact_contacts(answer) or turn.evaluated_answer == answer:
                    raise ValueError()
                turn.answer = answer
                try:
                    with self.client_factory() as client:
                        turn.evaluation = evaluate_practice_answer(client, turn.question, answer)
                except InterviewError:
                    turn.evaluation_failed = True
                    raise
                turn.evaluated_answer = answer
                turn.evaluation_failed = turn.skipped = False
                turn.revealed = True
            elif action == "regenerate":
                positions = state.replaceable(single=args["single"])
                if not positions:
                    raise ValueError()
                with self.client_factory() as client:
                    questions = generate_practice_questions(client, state.configuration, context,
                        count=len(positions), excluded=tuple(state.exclusion_questions()))
                state.replace(positions, questions)
            else:
                raise ValueError()
        turn = state.turns[state.current]
        state.presented_turns.setdefault(turn.question.id, turn)

    def _mock(self, state, action, context, **args):
        if state.status == Status.COMPLETED:
            raise ValueError()
        if mock.check_time(state, self.clock()):
            return
        if action == "tick":
            return
        if action == "pause":
            mock.pause(state, self.clock())
        elif action == "resume":
            mock.resume(state, self.clock())
        elif action == "end":
            mock.end(state, Reason.USER, self.clock())
        elif action in {"generate", "next"}:
            mock.generate_next(state, context, self.client_factory, self.clock)
        elif action == "retry":
            if state.status == Status.INITIALIZING:
                mock.generate_next(state, context, self.client_factory, self.clock)
            else:
                mock.retry(state, context, self.client_factory, self.clock)
        elif action == "skip":
            mock.skip(state, context, self.client_factory, self.clock)
        elif action == "answer":
            if not mock.submit(state, args["question_id"], args["answer"], context, self.client_factory, self.clock):
                raise ValueError()
        else:
            raise ValueError()


class RateLimited(InterviewError):
    """A bounded application quota was exhausted."""


def decode(kind, payload):
    if payload.get("version") != 1:
        raise Conflict("This interview uses an unsupported state version.")
    if kind == "mock":
        return InterviewState.model_validate(payload["state"])
    return unpack_practice(payload["state"])
