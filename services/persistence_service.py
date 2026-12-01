"""Application persistence boundary. Every operation derives its owner from a live token."""

from contextlib import contextmanager

from pydantic import ValidationError

from auth.service import AuthenticationProvider
from database.engine import Conflict, StorageError
from database.repository import OwnedRepository
from models.analytics import AnalyticsSession
from models.intelligence import CandidateContext, JobContext
from models.persistence import UserPreferences
from services.report_generator import analytics_export


class Persistence:
    def __init__(self, auth: AuthenticationProvider) -> None:
        self.auth = auth

    @contextmanager
    def _scope(self, token: str):
        try:
            with self.auth.db.transaction() as session:
                owner = self.auth.owner(session, token)
                yield OwnedRepository(session, owner.id)
        except (ValidationError, KeyError):
            raise StorageError("Saved data could not be validated. Contact the application administrator.") from None

    def profile(self, token: str):
        with self._scope(token) as repository:
            return repository.profile()

    def save_profile(self, token: str, value: CandidateContext, expected: str | None):
        with self._scope(token) as repository:
            return repository.save_profile(value, expected)

    def delete_profile(self, token: str, expected: str):
        with self._scope(token) as repository:
            repository.delete_profile(expected)

    def jobs(self, token: str, **pagination):
        with self._scope(token) as repository:
            return repository.jobs(**pagination)

    def save_job(self, token: str, description: str, value: JobContext, *, analyzed_at=None):
        with self._scope(token) as repository:
            return repository.save_job(description, value, analyzed_at=analyzed_at)

    def job(self, token: str, record_id: str):
        with self._scope(token) as repository:
            return repository.get_job(record_id)

    def update_job_match(self, token: str, record_id: str):
        with self._scope(token) as repository:
            return repository.update_job_match(record_id)

    def delete_job(self, token: str, record_id: str):
        with self._scope(token) as repository:
            repository.delete_job(record_id)

    def save_interview(self, token: str, value: AnalyticsSession) -> bool:
        try:
            with self._scope(token) as repository:
                return repository.save_interview(value)
        except Conflict as error:
            # A simultaneous save of the same owned session already completed it.
            try:
                self.interview(token, value.id)
            except StorageError:
                raise error from None
            return False

    def interview(self, token: str, record_id: str):
        with self._scope(token) as repository:
            return repository.get_interview(record_id)

    def interviews(self, token: str, **filters):
        with self._scope(token) as repository:
            return repository.interviews(**filters)

    def delete_interview(self, token: str, record_id: str):
        with self._scope(token) as repository:
            repository.delete_interview(record_id)

    def clear_interviews(self, token: str):
        with self._scope(token) as repository:
            repository.clear_interviews()

    def preferences(self, token: str):
        with self._scope(token) as repository:
            return repository.preferences()

    def save_preferences(self, token: str, value: UserPreferences, expected: str | None):
        with self._scope(token) as repository:
            return repository.save_preferences(value, expected)

    def roadmap(self, token: str, record_id: str):
        with self._scope(token) as repository:
            return repository.roadmap(record_id)

    def save_roadmap(self, token: str, record_id: str, *, job_id: str | None = None):
        with self._scope(token) as repository:
            session = repository.get_interview(record_id)
            profile, _ = repository.profile()
            job = repository.get_job(job_id)["analysis"] if job_id else None
            recommendations = analytics_export(session, profile, job)["learning_roadmap"]
            return repository.save_roadmap(record_id, recommendations)

    def update_roadmap_item(self, token: str, record_id: str, item_id: str, status: str, expected: str):
        with self._scope(token) as repository:
            repository.update_roadmap_item(record_id, item_id, status, expected)

    def export_interview(self, token: str, record_id: str, *, include_answers: bool = False) -> dict:
        with self._scope(token) as repository:
            profile, _ = repository.profile()
            return analytics_export(repository.get_interview(record_id), profile, include_answers=include_answers)

    def export_personal_data(self, token: str, *, include_answers: bool = False) -> dict:
        identity = self.auth.identity(token)
        with self._scope(token) as repository:
            profile, _ = repository.profile()
            preferences, _ = repository.preferences()
            jobs, interviews = [], []
            offset = 0
            while batch := repository.jobs(offset=offset):
                for record in batch:
                    value = repository.get_job(record["id"])
                    jobs.append({**value, "analysis": value["analysis"].model_dump(mode="json"),
                                 "match": value["match"].model_dump(mode="json") if value["match"] else None,
                                 "historical_match": value["historical_match"].model_dump(mode="json")
                                 if value["historical_match"] else None,
                                 "analyzed_at": value["analyzed_at"].isoformat()})
                offset += len(batch)
            offset = 0
            while True:
                batch, total = repository.interviews(offset=offset)
                for record in batch:
                    report = analytics_export(record, profile, include_answers=include_answers)
                    report["saved_roadmap"] = [
                        {**item, "created_at": item["created_at"].isoformat(), "updated_at": item["updated_at"].isoformat()}
                        for item in repository.roadmap(record.id)
                    ]
                    interviews.append(report)
                offset += len(batch)
                if not batch or offset >= total:
                    break
        return {
            "schema_version": "1.0", "email": identity.email, "includes_answers": include_answers,
            "candidate_profile": profile.model_dump(mode="json") if profile else None,
            "jobs": jobs, "interviews": interviews, "preferences": preferences.model_dump(mode="json"),
            "privacy": "Generated feedback may contain excerpts even when submitted answers are omitted.",
        }

    def roadmap_ids(self, token: str, **pagination):
        with self._scope(token) as repository:
            return repository.roadmap_ids(**pagination)

    def delete_roadmap(self, token: str, record_id: str):
        with self._scope(token) as repository:
            repository.delete_roadmap(record_id)
