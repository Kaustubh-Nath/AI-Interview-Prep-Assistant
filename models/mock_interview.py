"""Validated configuration, decisions and in-memory interview records."""

from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import Field, field_validator

from core.text import normalize_text
from models.intelligence import Label, Record
from models.practice import Difficulty, FeedbackItems, PracticeConfig, PracticeEvaluation, PracticeQuestion, QuestionCategory

DURATIONS = (None, 5, 10, 15, 20, 30)
MODES = ("Coaching", "Simulation")


class MockConfig(PracticeConfig):
    question_count: int = Field(default=10, strict=True, ge=3, le=15)
    preferred_topics: Annotated[list[Label], Field(max_length=8)] = Field(default_factory=list)
    duration_minutes: Literal[5, 10, 15, 20, 30] | None = None
    mode: Literal["Coaching", "Simulation"] = "Coaching"

    @field_validator("preferred_topics", mode="before")
    @classmethod
    def normalize_topics(cls, value: object) -> object:
        if isinstance(value, list):
            return [" ".join(normalize_text(topic).split()) if isinstance(topic, str) else topic for topic in value]
        return value


class Status(StrEnum):
    INITIALIZING = "Initializing"
    GENERATING = "Generating question"
    AWAITING = "Awaiting answer"
    EVALUATING = "Evaluating answer"
    SELECTING = "Selecting next question"
    PAUSED = "Paused"
    COMPLETED = "Completed"
    ERROR = "Recoverable error"


class Reason(StrEnum):
    QUESTIONS = "Question budget exhausted"
    TIME = "Time limit reached"
    USER = "User ended interview"


class Decision(Record):
    action: Literal["initial", "foundational", "follow_up", "reduce", "maintain", "increase", "change_topic", "complete"]
    topic: Label
    category: QuestionCategory
    difficulty: Difficulty
    reason: Label
    focus: Label | None = None


class MockEvaluation(PracticeEvaluation):
    demonstrated_concepts: FeedbackItems


class InterviewTurn(Record):
    question: PracticeQuestion
    answer: str | None = None
    evaluation: MockEvaluation | None = None
    skipped: bool = False
    evaluation_failed: bool = False


class InterviewState(Record):
    id: str = Field(default_factory=lambda: uuid4().hex)
    config: MockConfig
    context_fingerprint: str
    topics: list[Label] = Field(min_length=1, max_length=8)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: float
    active_since: float | None
    accumulated_seconds: float = 0
    status: Status = Status.INITIALIZING
    turns: list[InterviewTurn] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    follow_up_count: int = Field(default=0, ge=0)
    pending: Literal["question", "evaluation"] | None = None
    plan: Decision | None = None
    resume_status: Status | None = None
    completion_reason: Reason | None = None
    error: str | None = None

    @property
    def current(self) -> InterviewTurn | None:
        return self.turns[-1] if self.turns else None

    @property
    def difficulty(self) -> Difficulty:
        return self.current.question.difficulty if self.current else self.config.difficulty

    @property
    def remaining(self) -> int:
        return self.config.question_count - len(self.turns)

    @property
    def topic_coverage(self) -> dict[str, dict[str, int]]:
        coverage: dict[str, dict[str, int]] = {}
        for turn in self.turns:
            counts = coverage.setdefault(turn.question.topic, {"asked": 0, "evaluated": 0, "skipped": 0})
            counts["asked"] += 1
            counts["evaluated"] += int(turn.evaluation is not None)
            counts["skipped"] += int(turn.skipped)
        return coverage
