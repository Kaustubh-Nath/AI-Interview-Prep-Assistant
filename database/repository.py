"""Authentication-scoped queries and serialization for relational records."""

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, selectinload

from database.engine import Conflict, NotFound, StorageError
from database.models import (
    ActiveInterview, Answer, Compatibility, DimensionRecord, Evaluation, Interview, Job, JobSkill, Preferences, Profile,
    ProfileDetail, Question, Recommendation, Roadmap, new_id, utc_now,
)
from models.analytics import AnalyticsQuestion, AnalyticsSession
from models.assessment import Assessment
from models.intelligence import CandidateContext, JobContext, MatchResult
from models.mock_interview import MockConfig
from models.persistence import UserPreferences
from models.practice import PracticeConfig, PracticeEvaluation, PracticeQuestion
from services.skill_matcher import match_candidate

_PROFILE_GROUPS = ("technical_skills", "interpersonal_skills", "education", "employment",
                   "projects", "certifications", "achievements")
_JOB_GROUPS = ("required_skills", "preferred_skills")
_TREE = selectinload(Interview.questions).selectinload(Question.answer).selectinload(
    Answer.evaluation,
).selectinload(Evaluation.dimensions)


def _version(record) -> None:
    if record.schema_version != 1:
        raise StorageError("This saved record uses an unsupported data version.")


class OwnedRepository:
    """Internal repository constructed only after the service authenticates the owner."""

    def __init__(self, session: Session, owner_id: str) -> None:
        self.session, self.owner_id = session, owner_id

    def profile(self) -> tuple[CandidateContext | None, str | None]:
        row = self.session.scalar(select(Profile).where(Profile.owner_id == self.owner_id)
                                  .options(selectinload(Profile.details)))
        if row is None:
            return None, None
        _version(row)
        groups = {name: [] for name in _PROFILE_GROUPS}
        for item in row.details:
            groups[item.kind].append({"label": item.label, **item.details})
        value = CandidateContext.model_validate({
            "target_role": row.role, "experience_level": row.level, "target_company": row.company,
            "experience_scope": row.experience_scope, "relevant_experience_months": row.experience_months,
            **row.preferences, **groups,
        })
        return value, row.revision

    def save_profile(self, value: CandidateContext, expected: str | None) -> str:
        revision = new_id()
        data = value.model_dump(mode="json")
        attributes = dict(
            revision=revision, role=data.pop("target_role"), level=data.pop("experience_level"),
            company=data.pop("target_company"), experience_scope=data.pop("experience_scope"),
            experience_months=data.pop("relevant_experience_months"),
        )
        details = [
            ProfileDetail(profile_id=self.owner_id, kind=kind, position=position,
                          label=entry["label"], details={key: item for key, item in entry.items() if key != "label"})
            for kind in _PROFILE_GROUPS for position, entry in enumerate(data.pop(kind))
        ]
        attributes["preferences"] = data
        if expected is None:
            self.session.add(Profile(owner_id=self.owner_id, **attributes))
            self.session.flush()
        else:
            changed = self.session.execute(update(Profile).where(
                Profile.owner_id == self.owner_id, Profile.revision == expected,
            ).values(**attributes)).rowcount
            if not changed:
                raise Conflict("The saved profile changed. Reload it before editing.")
            self.session.execute(delete(ProfileDetail).where(ProfileDetail.profile_id == self.owner_id))
        self.session.add_all(details)
        return revision

    def delete_profile(self, expected: str) -> None:
        if not self.session.execute(delete(Profile).where(
            Profile.owner_id == self.owner_id, Profile.revision == expected,
        )).rowcount:
            raise Conflict("The saved profile changed. Reload it before deleting.")

    def _owned_job(self, record_id: str) -> Job:
        row = self.session.scalar(select(Job).where(Job.owner_id == self.owner_id, Job.id == record_id))
        if row is None:
            raise NotFound("Saved job analysis is unavailable.")
        _version(row)
        return row

    def jobs(self, *, offset: int = 0, limit: int = 50) -> list[dict]:
        rows = self.session.execute(select(Job.id, Job.role, Job.company, Job.analyzed_at).where(
            Job.owner_id == self.owner_id,
        ).order_by(Job.analyzed_at.desc(), Job.id).offset(max(0, offset)).limit(max(1, min(limit, 100))))
        return [dict(item._mapping) for item in rows]

    def _job_context(self, row: Job) -> JobContext:
        data = dict(row.analysis)
        for group, required in zip(_JOB_GROUPS, (True, False), strict=True):
            data[group] = [{"label": item.label, "provenance": item.provenance, "kind": item.kind, "quote": item.quote}
                           for item in row.requirements if item.required == required]
        return JobContext.model_validate(data)

    def save_job(self, description: str, value: JobContext, *, analyzed_at=None) -> str:
        if not description.strip() or len(description) > 20_000:
            raise StorageError("Keep the saved job description between 1 and 20,000 characters.")
        data = value.model_dump(mode="json")
        requirements = [
            JobSkill(required=required, position=position, **item)
            for field, required in zip(_JOB_GROUPS, (True, False), strict=True)
            for position, item in enumerate(data.pop(field))
        ]
        row = Job(owner_id=self.owner_id, description=description, analysis=data,
                  role=value.title.label if value.title else None, company=value.company.label if value.company else None,
                  analyzed_at=analyzed_at or utc_now(), requirements=requirements)
        self.session.add(row)
        self.session.flush()
        self._match(row, value)
        return row.id

    def get_job(self, record_id: str) -> dict:
        row = self._owned_job(record_id)
        revision = self.session.scalar(select(Profile.revision).where(Profile.owner_id == self.owner_id))
        stored = row.compatibility
        stale = stored is not None and stored.profile_revision != revision
        if stored is not None:
            _version(stored)
        match = (MatchResult.model_validate({"compatibility": stored.score, "evidence_coverage": stored.coverage,
                                            **stored.findings}) if stored is not None else None)
        return {"id": row.id, "description": row.description, "analysis": self._job_context(row),
                "match": None if stale else match, "historical_match": match if stale else None,
                "match_profile_revision": stored.profile_revision if stored else None,
                "stale": stale, "analyzed_at": row.analyzed_at}

    def _match(self, row: Job, value: JobContext) -> MatchResult | None:
        profile, revision = self.profile()
        if not profile:
            return None
        match = match_candidate(profile, value)
        data = match.model_dump(mode="json")
        score, coverage = data.pop("compatibility"), data.pop("evidence_coverage")
        current = row.compatibility
        if current is None:
            row.compatibility = Compatibility(profile_revision=revision, score=score, coverage=coverage, findings=data)
        else:
            current.profile_revision, current.score, current.coverage, current.findings = revision, score, coverage, data
        return match

    def update_job_match(self, record_id: str) -> MatchResult | None:
        row = self._owned_job(record_id)
        return self._match(row, self._job_context(row))

    def delete_job(self, record_id: str) -> None:
        self.session.delete(self._owned_job(record_id))

    def save_interview(self, value: AnalyticsSession) -> bool:
        if not value.id or len(value.id) > 64:
            raise StorageError("The interview identifier is invalid.")
        if self.session.scalar(select(Interview.id).where(
            Interview.owner_id == self.owner_id, Interview.id == value.id,
        )):
            return False
        if (value.session_type == "Mock Interview" and value.completion_status != "Completed") or (
            value.session_type == "Practice Studio" and value.completion_status != "Finalized"
        ):
            raise StorageError("Finish the session before saving it.")
        row = Interview(
            id=value.id, owner_id=self.owner_id, session_type=value.session_type, role=value.role,
            category=value.category, difficulty=value.configuration.difficulty,
            configuration=value.configuration.model_dump(mode="json"), completed_at=value.recorded_at,
            started_at=value.started_at, completion_status=value.completion_status, completion_reason=value.completion_reason,
            active_seconds=value.active_seconds, configured_questions=value.configured_questions,
            strategy=value.strategy, context_fingerprint=value.context_fingerprint,
        )
        for item in value.questions:
            question = item.question
            answer = Answer(status=item.status, text=item.answer)
            row.questions.append(Question(
                position=item.number, question_key=question.id, category=question.category, topic=question.topic,
                difficulty=question.difficulty, text=question.question, answer=answer,
                rubric=question.model_dump(mode="json", exclude={"id", "category", "topic", "difficulty", "question"}),
            ))
            evaluation = item.evaluation
            if evaluation is not None:
                assessment = evaluation.assessment
                answer.evaluation = Evaluation(
                    id=assessment.evaluation_id if assessment else new_id(), score=evaluation.score,
                    category=question.category, rubric_version=assessment.rubric_version if assessment else None,
                    evaluated_at=evaluation.evaluated_at,
                    feedback=evaluation.model_dump(mode="json", exclude={"score", "assessment", "evaluated_at"}),
                    dimensions=[DimensionRecord(name=key, score=dimension.score, weight=assessment.weights[key],
                                                explanation=dimension.explanation)
                                for key, dimension in assessment.dimensions.items()] if assessment else [],
                )
        self.session.add(row)
        return True

    def _interview_query(self):
        return select(Interview).where(Interview.owner_id == self.owner_id)

    def _owned_session(self, record_id: str, *, tree: bool = False) -> Interview:
        statement = self._interview_query().where(Interview.id == record_id)
        row = self.session.scalar(statement.options(_TREE) if tree else statement)
        if row is None:
            raise NotFound("Saved interview is unavailable.")
        return row

    def _unpack(self, row: Interview) -> AnalyticsSession:
        _version(row)
        questions = []
        for item in row.questions:
            question = PracticeQuestion.model_validate({
                "id": item.question_key, "category": item.category, "difficulty": item.difficulty,
                "topic": item.topic, "question": item.text, **item.rubric,
            })
            evaluation = item.answer.evaluation
            result = None
            if evaluation is not None:
                _version(evaluation)
                assessment = None
                if evaluation.rubric_version:
                    assessment = Assessment.model_validate({
                        "evaluation_id": evaluation.id, "question_id": question.id, "category": evaluation.category,
                        "topic": question.topic, "difficulty": question.difficulty, "rubric_version": evaluation.rubric_version,
                        "weights": {dim.name: dim.weight for dim in evaluation.dimensions},
                        "dimensions": {dim.name: {"score": dim.score, "explanation": dim.explanation}
                                       for dim in evaluation.dimensions},
                    })
                result = PracticeEvaluation.model_validate({
                    "score": evaluation.score, "assessment": assessment, "evaluated_at": evaluation.evaluated_at,
                    **evaluation.feedback,
                })
            questions.append(AnalyticsQuestion(number=item.position, question=question, status=item.answer.status,
                                               answer=item.answer.text, evaluation=result))
        config = MockConfig if row.session_type == "Mock Interview" else PracticeConfig
        return AnalyticsSession(
            id=row.id, session_type=row.session_type, role=row.role, category=row.category,
            configuration=config.model_validate(row.configuration), recorded_at=row.completed_at,
            started_at=row.started_at, context_fingerprint=row.context_fingerprint, strategy=row.strategy,
            completion_status=row.completion_status, completion_reason=row.completion_reason,
            active_seconds=row.active_seconds, configured_questions=row.configured_questions, questions=questions,
        )

    def get_interview(self, record_id: str) -> AnalyticsSession:
        return self._unpack(self._owned_session(record_id, tree=True))

    def interviews(self, *, search="", session_type=None, category=None, difficulty=None,
                   newest=True, offset=0, limit=20) -> tuple[list[AnalyticsSession], int]:
        query = self._interview_query()
        if search.strip():
            query = query.where(func.lower(Interview.role).contains(search.strip().lower()[:240], autoescape=True))
        for column, value in ((Interview.session_type, session_type), (Interview.category, category),
                              (Interview.difficulty, difficulty)):
            if value:
                query = query.where(column == value)
        total = self.session.scalar(select(func.count()).select_from(query.subquery()))
        order = Interview.completed_at.desc() if newest else Interview.completed_at.asc()
        query = query.options(_TREE).order_by(order, Interview.id).offset(max(0, offset)).limit(max(1, min(limit, 100)))
        return [self._unpack(row) for row in self.session.scalars(query)], total

    def delete_interview(self, record_id: str) -> None:
        self.session.delete(self._owned_session(record_id))
        self.session.execute(delete(ActiveInterview).where(ActiveInterview.owner_id == self.owner_id,
                                                          ActiveInterview.id == record_id))

    def clear_interviews(self) -> None:
        self.session.execute(delete(ActiveInterview).where(ActiveInterview.owner_id == self.owner_id,
            ActiveInterview.id.in_(select(Interview.id).where(Interview.owner_id == self.owner_id))))
        self.session.execute(delete(Interview).where(Interview.owner_id == self.owner_id))

    def preferences(self) -> tuple[UserPreferences, str | None]:
        row = self.session.get(Preferences, self.owner_id)
        if row is None:
            return UserPreferences(), None
        _version(row)
        return UserPreferences.model_validate(row.values), row.revision

    def save_preferences(self, value: UserPreferences, expected: str | None) -> str:
        revision = new_id()
        values = value.model_dump(mode="json")
        if expected is None:
            self.session.add(Preferences(owner_id=self.owner_id, revision=revision, values=values))
        elif not self.session.execute(update(Preferences).where(
            Preferences.owner_id == self.owner_id, Preferences.revision == expected,
        ).values(revision=revision, values=values)).rowcount:
            raise Conflict("Preferences changed. Reload and try again.")
        return revision

    def roadmap(self, record_id: str) -> list[dict]:
        interview = self._owned_session(record_id)
        row = self.session.scalar(select(Roadmap).where(Roadmap.interview_id == interview.id)
                                  .options(selectinload(Roadmap.items)))
        if row is None:
            return []
        _version(row)
        keys = ("id", "topic", "priority", "evidence", "objective", "activity", "criterion", "status",
                "revision", "created_at", "updated_at")
        return [{key: getattr(item, key) for key in keys} for item in row.items]

    def save_roadmap(self, record_id: str, recommendations: list[dict]) -> bool:
        interview = self._owned_session(record_id)
        existing = self.session.scalar(select(Roadmap.id).where(Roadmap.interview_id == interview.id))
        if existing:
            return False
        if not recommendations:
            raise StorageError("There are no learning recommendations to save.")
        items = [Recommendation(position=position, **{key: entry[key] for key in
                 ("topic", "priority", "evidence", "objective", "activity", "criterion")})
                 for position, entry in enumerate(recommendations)]
        self.session.add(Roadmap(interview_id=interview.id, items=items))
        return True

    def update_roadmap_item(self, record_id: str, item_id: str, status: str, expected: str) -> None:
        if status not in {"Not started", "In progress", "Completed"}:
            raise StorageError("Select a valid roadmap progress status.")
        interview = self._owned_session(record_id)
        roadmap_ids = select(Roadmap.id).where(Roadmap.interview_id == interview.id)
        changed = self.session.execute(update(Recommendation).where(
            Recommendation.id == item_id, Recommendation.roadmap_id.in_(roadmap_ids),
            Recommendation.revision == expected,
        ).values(status=status, revision=new_id())).rowcount
        if not changed:
            raise Conflict("The recommendation is unavailable or has changed. Reload and try again.")

    def roadmap_ids(self, *, offset: int, limit: int) -> list[str]:
        return list(self.session.scalars(select(Roadmap.interview_id).join(Interview).where(
            Interview.owner_id == self.owner_id,
        ).order_by(Roadmap.created_at.desc(), Roadmap.interview_id).offset(offset).limit(limit)))

    def delete_roadmap(self, record_id: str) -> None:
        interview = self._owned_session(record_id)
        if not self.session.execute(delete(Roadmap).where(Roadmap.interview_id == interview.id)).rowcount:
            raise NotFound("Saved roadmap is unavailable.")
