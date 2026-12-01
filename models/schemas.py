"""Validated models for the existing interview workflows."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, RootModel, StringConstraints

NonBlankText = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)]
Score = Annotated[int, Field(strict=True, ge=0, le=10)]


class InterviewQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: NonBlankText
    why: NonBlankText
    ideal_answer: NonBlankText
    tip: NonBlankText


class QuestionGenerationResponse(RootModel):
    root: Annotated[list[InterviewQuestion], Field(min_length=3, max_length=3)]


class Feedback(BaseModel):
    model_config = ConfigDict(extra="forbid")

    technical_accuracy: NonBlankText
    communication: NonBlankText
    confidence: NonBlankText
    strengths: NonBlankText
    weaknesses: NonBlankText
    improved_answer: NonBlankText


class AnswerEvaluation(Feedback):
    score: Score
