"""Session history snapshots independent of active workspaces."""

from datetime import datetime
from typing import Literal

from pydantic import Field, model_validator

from models.intelligence import Record
from models.mock_interview import MockConfig
from models.practice import PracticeConfig, PracticeEvaluation, PracticeQuestion


class AnalyticsQuestion(Record):
    number: int = Field(ge=1)
    question: PracticeQuestion
    status: Literal["Evaluated", "Skipped", "Unanswered", "Failed", "Unevaluated"]
    answer: str | None = None
    evaluation: PracticeEvaluation | None = None

    @model_validator(mode="after")
    def validate_evaluation(self) -> "AnalyticsQuestion":
        if (self.status == "Evaluated") != (self.evaluation is not None):
            raise ValueError("Only evaluated questions may have a score")
        assessment = self.evaluation.assessment if self.evaluation else None
        if assessment and (
            assessment.question_id != self.question.id or assessment.category != self.question.category
            or assessment.topic != self.question.topic or assessment.difficulty != self.question.difficulty
        ):
            raise ValueError("Assessment must belong to this question and rubric")
        return self


class AnalyticsSession(Record):
    id: str
    session_type: Literal["Mock Interview", "Practice Studio"]
    role: str
    category: str
    configuration: MockConfig | PracticeConfig
    recorded_at: datetime
    completion_reason: str
    completion_status: Literal["Completed", "Finalized"]
    configured_questions: int = Field(ge=1)
    active_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    started_at: datetime | None = None
    strategy: list[dict] = Field(default_factory=list)
    context_fingerprint: str | None = Field(default=None, repr=False)
    questions: list[AnalyticsQuestion]
