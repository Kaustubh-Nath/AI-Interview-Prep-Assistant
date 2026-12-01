"""Validated contracts for guided interview practice."""

from datetime import datetime
from typing import Annotated, Literal, get_args

from pydantic import Field, field_validator, model_validator

from core.text import normalize_text
from models.assessment import Assessment, Dimension, DimensionScore
from models.intelligence import ExperienceLevel, Label, Record
from models.schemas import NonBlankText

PracticeCategory = Literal["Technical", "Behavioral", "HR", "Situational", "Project-based", "Mixed"]
QuestionCategory = Literal["Technical", "Behavioral", "HR", "Situational", "Project-based"]
Difficulty = Literal["Beginner", "Intermediate", "Advanced"]
CATEGORIES = get_args(PracticeCategory)
DIFFICULTIES = get_args(Difficulty)
MAX_QUESTIONS = 8
MAX_ANSWER_CHARS = 8_000

QuestionText = Annotated[NonBlankText, Field(max_length=650)]
FeedbackText = Annotated[NonBlankText, Field(max_length=2_500)]
Rubric = Annotated[list[Label], Field(min_length=1, max_length=6)]
FeedbackItems = Annotated[list[FeedbackText], Field(max_length=8)]


class PracticeConfig(Record):
    target_role: Label
    experience_level: ExperienceLevel
    target_company: Label | None = None
    category: PracticeCategory = "Mixed"
    difficulty: Difficulty = "Beginner"
    preferred_topic: Label | None = None
    question_count: int = Field(default=5, strict=True, ge=1, le=MAX_QUESTIONS)
    use_profile: bool = False
    use_job: bool = False

    @field_validator("target_role", "target_company", "preferred_topic", mode="before")
    @classmethod
    def normalize_configuration_text(cls, value: object) -> object:
        return " ".join(normalize_text(value).split()) if isinstance(value, str) else value


class PracticeQuestionDraft(Record):
    question: QuestionText
    category: QuestionCategory
    topic: Label
    difficulty: Difficulty
    expected_concepts: Rubric
    reference_answer: FeedbackText
    evaluation_criteria: Rubric
    relevance: FeedbackText


class PracticeQuestion(PracticeQuestionDraft):
    id: NonBlankText


class PracticeQuestionResponse(Record):
    questions: list[PracticeQuestionDraft] = Field(min_length=1, max_length=MAX_QUESTIONS)


class EvaluationFeedback(Record):
    demonstrated_concepts: FeedbackItems = Field(default_factory=list)
    strengths: FeedbackItems
    weaknesses: FeedbackItems
    missing_concepts: FeedbackItems
    factual_corrections: FeedbackItems
    clarity_and_relevance: FeedbackText
    recommendations: Annotated[list[FeedbackText], Field(min_length=1, max_length=8)]
    improved_answer: FeedbackText


class PracticeEvaluation(EvaluationFeedback):
    score: DimensionScore
    assessment: Assessment | None = None
    evaluated_at: datetime | None = None

    @model_validator(mode="after")
    def apply_weighted_total(self) -> "PracticeEvaluation":
        if self.assessment is not None:
            self.score = self.assessment.weighted_score
        return self


class DimensionEvaluationResponse(EvaluationFeedback):
    demonstrated_concepts: FeedbackItems
    dimensions: dict[str, Dimension]
    score: DimensionScore | None = None
