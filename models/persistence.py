"""Transfer models for saved accounts and their preferences."""

from typing import Literal
from pydantic import Field

from models.intelligence import ExperienceLevel, Label, Record
from models.practice import Difficulty, PracticeCategory


class UserPreferences(Record):
    target_role: Label | None = None
    experience_level: ExperienceLevel = "Fresher"
    category: PracticeCategory = "Mixed"
    difficulty: Difficulty = "Beginner"
    question_count: int = Field(default=10, strict=True, ge=3, le=15)
    mode: Literal["Coaching", "Simulation"] = "Coaching"
    report_privacy: Literal["Summary only", "Offer explicit appendix opt-in"] = "Offer explicit appendix opt-in"
