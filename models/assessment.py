"""Dimension-level evaluation metadata and deterministic scoring."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, model_validator

from config.rubrics import RUBRIC_VERSIONS, RUBRIC_VERSION, validate_weights
from models.intelligence import Record
from models.schemas import NonBlankText

DimensionScore = Annotated[float, Field(ge=0, le=10, strict=True, allow_inf_nan=False)]


class Dimension(Record):
    score: DimensionScore
    explanation: Annotated[NonBlankText, Field(max_length=1_000)]


class Assessment(Record):
    evaluation_id: NonBlankText
    question_id: NonBlankText
    category: Literal["Technical", "Behavioral", "HR", "Situational", "Project-based"]
    topic: NonBlankText
    difficulty: Literal["Beginner", "Intermediate", "Advanced"]
    rubric_version: NonBlankText = RUBRIC_VERSION
    dimensions: dict[str, Dimension]
    weights: dict[str, int]

    @model_validator(mode="after")
    def compatible_rubric(self) -> "Assessment":
        validate_weights(self.weights)
        if self.weights != RUBRIC_VERSIONS.get(self.rubric_version, {}).get(self.category) or self.dimensions.keys() != self.weights.keys():
            raise ValueError("Dimensions and weights must match the question category rubric")
        return self

    @property
    def weighted_score(self) -> float:
        return float(sum(
            Decimal(self.weights[name]) * Decimal(str(value.score))
            for name, value in self.dimensions.items()
        ) / sum(self.weights.values()))
