"""Explicit HTTP request and response contracts."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, UUID4

from models.intelligence import CandidateContext, JobContext, MatchResult
from models.mock_interview import MockConfig
from models.persistence import UserPreferences
from models.practice import PracticeConfig, PracticeEvaluation

class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Credentials(Body):
    email: str = Field(min_length=3, max_length=254, examples=["candidate@example.invalid"])
    password: str = Field(min_length=1, max_length=512, repr=False)

class AccountDelete(Body):
    password: str = Field(min_length=1, max_length=512, repr=False)
    confirmed: Literal[True]

class IdentityView(BaseModel):
    email: str

class ErrorDetail(BaseModel):
    code: str
    message: str

class ErrorView(BaseModel):
    error: ErrorDetail

class ProfileView(Body):
    profile: CandidateContext | None
    revision: str | None = Field(default=None, max_length=64)

class ProfileEdit(ProfileView):
    profile: CandidateContext

class Preferences(Body):
    preferences: UserPreferences
    revision: str | None = Field(default=None, max_length=64)

class JobInput(Body):
    description: str = Field(min_length=1, max_length=20_000)
    consent: Literal[True]

class JobView(BaseModel):
    id: str
    description: str
    analysis: JobContext
    analyzed_at: datetime
    match: MatchResult | None = None
    stale: bool = False

class PracticeStart(Body):
    configuration: PracticeConfig
    consent: Literal[True]
    job_id: str | None = Field(default=None, max_length=64)
    operation_id: UUID4

class MockStart(PracticeStart):
    configuration: MockConfig

class Mutation(Body):
    revision: int = Field(strict=True, ge=1)
    operation_id: UUID4

class Draft(Mutation):
    position: int = Field(ge=0, le=7)
    answer: str | None = Field(default=None, max_length=8000)

class Answer(Mutation):
    question_id: str = Field(min_length=1, max_length=64)
    answer: str = Field(min_length=1, max_length=8000)
    consent: Literal[True]

class Regenerate(Mutation):
    single: bool = True

class QuestionView(BaseModel):
    id: str
    question: str
    category: str
    topic: str
    difficulty: str

class HiddenTurnView(BaseModel):
    position: int
    question: QuestionView
    answer: str | None = None
    skipped: bool = False


class TurnView(HiddenTurnView):
    reference_answer: str | None = None
    evaluation: PracticeEvaluation | None = None
    evaluation_failed: bool | None = None

class SessionMetadata(BaseModel):
    id: str
    kind: Literal["practice", "mock"]
    revision: int
    status: str
    configuration: MockConfig | PracticeConfig
    expires_at: datetime
    operation_in_progress: bool
    consent_withdrawn: bool
    position: int
    remaining: int
    elapsed_seconds: float | None = None
    retry_operation: str | None = None
    completion_reason: str | None = None

class SessionView(SessionMetadata):
    feedback_visible: Literal[True] = True
    questions: list[TurnView]


class SimulationView(SessionMetadata):
    feedback_visible: Literal[False] = False
    questions: list[HiddenTurnView]


class RoadmapCreate(Body):
    session_id: str = Field(min_length=1, max_length=64)
    job_id: str | None = Field(default=None, max_length=64)

class RoadmapEdit(Body):
    status: Literal["Not started", "In progress", "Completed"]
    revision: str = Field(min_length=1, max_length=64)

class RoadmapItem(BaseModel):
    id: str
    topic: str
    priority: str
    evidence: str
    objective: str
    activity: str
    criterion: str
    status: str
    revision: str
    created_at: datetime
    updated_at: datetime

class CatalogEntry(BaseModel):
    category: str
    skill: str

class HistoryItem(BaseModel):
    id: str
    recorded_at: datetime
    session_type: str
    role: str
    category: str
    difficulty: str
    completion_status: str
    completion_reason: str
    score: float | None
    assessment_coverage: float | None

class HistoryPage(BaseModel):
    items: list[HistoryItem]
    total: int
    offset: int
    limit: int

class JobSummary(BaseModel):
    id: str
    role: str | None
    company: str | None
    analyzed_at: datetime


class Statistics(BaseModel):
    evaluations: int
    mean: float | None
    median: float | None
    minimum: float | None
    maximum: float | None
    variability: float | None


class Breakdown(Statistics):
    label: str


class Performance(Statistics):
    overall_score: float | None
    questions_presented: int
    questions_skipped: int
    assessment_coverage: float | None
    completion_rate: float | None
    active_seconds: float | None


class Summary(Performance):
    preparation_indicator: str


class ReportView(BaseModel):
    schema_version: str
    session: dict
    rubric_versions: list[str]
    metric_definitions: dict[str, str]
    metrics: Performance
    preparation_indicator: str
    breakdowns: dict[str, list[Breakdown]]
    dimensions: list[dict]
    findings: list[dict]
    learning_roadmap: list[dict]
    questions: list[dict]
    limitations: list[str]
    includes_answers: bool


class RecoveryRequest(Body):
    email: str = Field(min_length=3, max_length=254)


class VerificationRequest(Body):
    token_hash: str = Field(min_length=12, max_length=512, repr=False)
    kind: Literal["email", "recovery"]
    password: str | None = Field(default=None, min_length=12, max_length=512, repr=False)
