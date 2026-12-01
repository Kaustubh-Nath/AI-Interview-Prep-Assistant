"""Source-aware records exchanged by the Phase 2 workflows."""

import re
from typing import Annotated, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from core.text import normalize_text
from models.schemas import NonBlankText
from services.skill_normalizer import normalize_skills, skill_key

Months = Annotated[int, Field(strict=True, ge=0, le=960)]
Label = Annotated[NonBlankText, Field(max_length=240)]
Quote = Annotated[NonBlankText, Field(max_length=800)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class SourceClaim(Record):
    label: Label
    quote: Quote
    provenance: Literal["documented", "inferred"]

    @model_validator(mode="after")
    def documented_label_must_appear(self) -> "SourceClaim":
        if self.provenance == "documented":
            label = " ".join(normalize_text(self.label).casefold().split())
            quote = " ".join(normalize_text(self.quote).casefold().split())
            if not re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", quote):
                raise PydanticCustomError(
                    "documented_label_not_in_quote", "Documented labels must appear in their source quote",
                )
        return self


class SkillRequirement(SourceClaim):
    kind: Literal["technical", "interpersonal", "ambiguous"]


class ExperienceRequirement(SourceClaim):
    minimum_months: Months | None


class JobContext(Record):
    title: SourceClaim | None
    company: SourceClaim | None
    seniority: SourceClaim | None
    required_skills: list[SkillRequirement]
    preferred_skills: list[SkillRequirement]
    responsibilities: list[SourceClaim]
    experience: list[ExperienceRequirement]
    education: list[SourceClaim]
    project_expectations: list[SourceClaim]
    interview_topics: list[SourceClaim]
    unknowns: list[Label]

    @model_validator(mode="after")
    def company_must_be_explicit(self) -> "JobContext":
        if self.company and self.company.provenance != "documented":
            raise ValueError("Company must be explicitly documented")
        return self


ExperienceLevel = Literal["Student", "Fresher", "Junior", "Intermediate", "Senior"]
EXPERIENCE_LEVELS = get_args(ExperienceLevel)


class ConfirmedItem(Record):
    label: Label
    provenance: Literal["candidate_confirmed"] = "candidate_confirmed"

    @field_validator("label", mode="before")
    @classmethod
    def normalize_label(cls, value: object) -> object:
        return " ".join(normalize_text(value).split()) if isinstance(value, str) else value


class EducationEntry(ConfirmedItem):
    institution: Label | None = None
    period: Label | None = None


class EmploymentEntry(ConfirmedItem):
    organization: Label | None = None
    period: Label | None = None


class ProjectEntry(ConfirmedItem):
    technologies: list[Label] = Field(default_factory=list)

    @field_validator("technologies")
    @classmethod
    def normalize_technologies(cls, values: list[str]) -> list[str]:
        return [item.canonical for item in normalize_skills(values).values()]


class CertificationEntry(ConfirmedItem):
    issuer: Label | None = None
    year: Label | None = None


class CandidateContext(Record):
    target_role: Label
    experience_level: ExperienceLevel
    technical_skills: list[ConfirmedItem] = Field(min_length=1)
    target_company: Label | None = None
    preferred_interview_topics: list[Label] = Field(default_factory=list)
    interpersonal_skills: list[ConfirmedItem] = Field(default_factory=list)
    education: list[EducationEntry] = Field(default_factory=list)
    employment: list[EmploymentEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    certifications: list[CertificationEntry] = Field(default_factory=list)
    achievements: list[ConfirmedItem] = Field(default_factory=list)
    unknowns: list[Label] = Field(default_factory=list)
    skills_not_held: list[Label] = Field(default_factory=list)
    relevant_experience_months: Months | None = None
    experience_scope: Label | None = None

    @field_validator("target_role", "target_company", "experience_scope", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        return " ".join(normalize_text(value).split()) if isinstance(value, str) else value

    @field_validator("technical_skills", "interpersonal_skills")
    @classmethod
    def normalize_reported_skills(cls, values: list[ConfirmedItem]) -> list[ConfirmedItem]:
        return [ConfirmedItem(label=item.canonical)
                for item in normalize_skills(skill.label for skill in values).values()]

    @field_validator("skills_not_held")
    @classmethod
    def normalize_gaps(cls, values: list[str]) -> list[str]:
        return [item.canonical for item in normalize_skills(values).values()]

    @model_validator(mode="after")
    def skills_and_gaps_do_not_overlap(self) -> "CandidateContext":
        held = {skill_key(item.label) for item in self.technical_skills + self.interpersonal_skills}
        if held.intersection(map(skill_key, self.skills_not_held)):
            raise PydanticCustomError("conflicting_skills", "Remove skills listed as both held and not held")
        return self


class FocusTopic(Record):
    topic: NonBlankText
    reason: NonBlankText
    priority: Literal["high", "medium", "low"]


class ComponentScore(Record):
    name: str
    weight: float
    applicable: int
    evidenced: int
    score: Annotated[float, Field(ge=0, le=100)] | None


class SkillCoverage(Record):
    matched: int
    listed: int
    evidenced: int


class MatchResult(Record):
    compatibility: Annotated[float, Field(ge=0, le=100)] | None
    evidence_coverage: Annotated[float, Field(ge=0, le=100)] | None
    status: Literal["unavailable", "provisional", "scored"]
    components: list[ComponentScore]
    required_coverage: SkillCoverage
    preferred_coverage: SkillCoverage
    matched_skills: list[str]
    skills_not_evidenced: list[str]
    confirmed_skill_gaps: list[str]
    unknown_qualifications: list[str]
    focus: list[FocusTopic]
