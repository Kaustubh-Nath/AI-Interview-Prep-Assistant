"""Portable SQLAlchemy entities for owned application records."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid4().hex


class UTCDateTime(TypeDecorator):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("UTC timestamp must be timezone-aware")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class Base(DeclarativeBase):
    pass


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, onupdate=utc_now)


class Identifier:
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)


class Owned:
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)


class User(Identifier, Timestamped, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    managed_subject: Mapped[str | None] = mapped_column(String(36), unique=True, index=True)


class AuthSession(Timestamped, Owned, Base):
    __tablename__ = "auth_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    provider_session: Mapped[str | None] = mapped_column(Text)


class AttemptBucket(Base):
    __tablename__ = "auth_attempt_buckets"
    __table_args__ = (CheckConstraint("attempts > 0", name="ck_attempts_positive"),)
    key: Mapped[str] = mapped_column(String(96), primary_key=True)
    window: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    attempts: Mapped[int] = mapped_column(Integer)


class Profile(Timestamped, Base):
    __tablename__ = "candidate_profiles"
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    revision: Mapped[str] = mapped_column(String(64), default=new_id)
    role: Mapped[str] = mapped_column(String(240))
    level: Mapped[str] = mapped_column(String(32))
    company: Mapped[str | None] = mapped_column(String(240))
    experience_scope: Mapped[str | None] = mapped_column(String(240))
    experience_months: Mapped[int | None] = mapped_column(Integer)
    preferences: Mapped[dict] = mapped_column(JSON)
    schema_version: Mapped[int] = mapped_column(default=1)
    details: Mapped[list["ProfileDetail"]] = relationship(passive_deletes="all", order_by="ProfileDetail.position")
    __table_args__ = (CheckConstraint("experience_months BETWEEN 0 AND 960", name="ck_profile_months"),)


class ProfileDetail(Identifier, Timestamped, Base):
    __tablename__ = "profile_details"
    profile_id: Mapped[str] = mapped_column(ForeignKey("candidate_profiles.owner_id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))
    position: Mapped[int]
    label: Mapped[str] = mapped_column(String(240))
    details: Mapped[dict] = mapped_column(JSON)
    __table_args__ = (
        UniqueConstraint("profile_id", "kind", "position"),
        CheckConstraint("position >= 0", name="ck_profile_detail_position"),
    )


class Job(Identifier, Owned, Timestamped, Base):
    __tablename__ = "jobs"
    description: Mapped[str] = mapped_column(Text)
    role: Mapped[str | None] = mapped_column(String(240))
    company: Mapped[str | None] = mapped_column(String(240))
    analysis: Mapped[dict] = mapped_column(JSON)
    analyzed_at: Mapped[datetime] = mapped_column(UTCDateTime())
    schema_version: Mapped[int] = mapped_column(default=1)
    requirements: Mapped[list["JobSkill"]] = relationship(passive_deletes="all", order_by="JobSkill.position")
    compatibility: Mapped["Compatibility | None"] = relationship(passive_deletes="all")


class JobSkill(Identifier, Timestamped, Base):
    __tablename__ = "job_skills"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    required: Mapped[bool] = mapped_column(Boolean)
    position: Mapped[int]
    label: Mapped[str] = mapped_column(String(240))
    kind: Mapped[str] = mapped_column(String(20))
    provenance: Mapped[str] = mapped_column(String(20))
    quote: Mapped[str] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("job_id", "required", "position"),)


class Compatibility(Timestamped, Base):
    __tablename__ = "compatibility_assessments"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    profile_revision: Mapped[str] = mapped_column(String(64))
    score: Mapped[float | None] = mapped_column(Float)
    coverage: Mapped[float | None] = mapped_column(Float)
    findings: Mapped[dict] = mapped_column(JSON)
    schema_version: Mapped[int] = mapped_column(default=1)
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_compatibility_score"),
        CheckConstraint("coverage BETWEEN 0 AND 100", name="ck_compatibility_coverage"),
    )


class Interview(Identifier, Owned, Timestamped, Base):
    __tablename__ = "interviews"
    session_type: Mapped[str] = mapped_column(String(32))
    role: Mapped[str] = mapped_column(String(240))
    category: Mapped[str] = mapped_column(String(32))
    difficulty: Mapped[str] = mapped_column(String(32))
    configuration: Mapped[dict] = mapped_column(JSON)
    completed_at: Mapped[datetime] = mapped_column(UTCDateTime())
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    completion_status: Mapped[str] = mapped_column(String(24))
    completion_reason: Mapped[str] = mapped_column(String(240))
    active_seconds: Mapped[float | None] = mapped_column(Float)
    configured_questions: Mapped[int]
    strategy: Mapped[list] = mapped_column(JSON, default=list)
    context_fingerprint: Mapped[str | None] = mapped_column(String(64))
    schema_version: Mapped[int] = mapped_column(default=1)
    questions: Mapped[list["Question"]] = relationship(passive_deletes="all", order_by="Question.position")
    __table_args__ = (
        Index("ix_interviews_owner_completed", "owner_id", "completed_at", "id"),
        CheckConstraint("completion_status IN ('Completed','Finalized')", name="ck_interview_finished"),
        CheckConstraint("active_seconds >= 0 AND configured_questions > 0 OR active_seconds IS NULL AND configured_questions > 0",
                        name="ck_interview_limits"),
    )


class Question(Identifier, Timestamped, Base):
    __tablename__ = "interview_questions"
    interview_id: Mapped[str] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"))
    position: Mapped[int]
    question_key: Mapped[str] = mapped_column(String(240))
    category: Mapped[str] = mapped_column(String(32))
    topic: Mapped[str] = mapped_column(String(240))
    difficulty: Mapped[str] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(Text)
    rubric: Mapped[dict] = mapped_column(JSON)
    answer: Mapped["Answer"] = relationship(passive_deletes="all")
    __table_args__ = (UniqueConstraint("interview_id", "position"), UniqueConstraint("interview_id", "question_key"))


class Answer(Timestamped, Base):
    __tablename__ = "candidate_answers"
    question_id: Mapped[str] = mapped_column(ForeignKey("interview_questions.id", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(String(24))
    text: Mapped[str | None] = mapped_column(Text)
    evaluation: Mapped["Evaluation | None"] = relationship(passive_deletes="all")
    __table_args__ = (CheckConstraint(
        "status IN ('Evaluated','Skipped','Unanswered','Failed','Unevaluated')", name="ck_answer_status",
    ),)


class Evaluation(Identifier, Timestamped, Base):
    __tablename__ = "evaluations"
    answer_id: Mapped[str] = mapped_column(ForeignKey("candidate_answers.question_id", ondelete="CASCADE"), unique=True)
    category: Mapped[str] = mapped_column(String(32))
    rubric_version: Mapped[str | None] = mapped_column(String(32))
    score: Mapped[float] = mapped_column(Float)
    feedback: Mapped[dict] = mapped_column(JSON)
    evaluated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    schema_version: Mapped[int] = mapped_column(default=1)
    dimensions: Mapped[list["DimensionRecord"]] = relationship(passive_deletes="all")
    __table_args__ = (CheckConstraint("score BETWEEN 0 AND 10", name="ck_evaluation_score"),)


class DimensionRecord(Timestamped, Base):
    __tablename__ = "evaluation_dimensions"
    evaluation_id: Mapped[str] = mapped_column(ForeignKey("evaluations.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), primary_key=True)
    score: Mapped[float] = mapped_column(Float)
    weight: Mapped[int]
    explanation: Mapped[str] = mapped_column(Text)
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 10", name="ck_dimension_score"),
        CheckConstraint("weight > 0 AND weight <= 100", name="ck_dimension_weight"),
    )


class Roadmap(Identifier, Timestamped, Base):
    __tablename__ = "roadmaps"
    interview_id: Mapped[str] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), unique=True)
    schema_version: Mapped[int] = mapped_column(default=1)
    items: Mapped[list["Recommendation"]] = relationship(passive_deletes="all", order_by="Recommendation.position")


class Recommendation(Identifier, Timestamped, Base):
    __tablename__ = "roadmap_items"
    roadmap_id: Mapped[str] = mapped_column(ForeignKey("roadmaps.id", ondelete="CASCADE"))
    position: Mapped[int]
    topic: Mapped[str] = mapped_column(String(240))
    priority: Mapped[str] = mapped_column(String(16))
    evidence: Mapped[str] = mapped_column(Text)
    objective: Mapped[str] = mapped_column(Text)
    activity: Mapped[str] = mapped_column(Text)
    criterion: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="Not started")
    revision: Mapped[str] = mapped_column(String(64), default=new_id)
    __table_args__ = (
        UniqueConstraint("roadmap_id", "position"),
        CheckConstraint("status IN ('Not started','In progress','Completed')", name="ck_roadmap_status"),
        CheckConstraint("priority IN ('High','Medium','Maintenance')", name="ck_roadmap_priority"),
    )


class Preferences(Timestamped, Base):
    __tablename__ = "user_preferences"
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    revision: Mapped[str] = mapped_column(String(64), default=new_id)
    values: Mapped[dict] = mapped_column(JSON)
    schema_version: Mapped[int] = mapped_column(default=1)

class ActiveInterview(Identifier, Owned, Timestamped, Base):
    __tablename__ = "active_interviews"
    __table_args__ = (
        CheckConstraint("kind IN ('practice','mock')", name="ck_active_kind"),
        CheckConstraint("revision >= 1", name="ck_active_revision"),
    )

    kind: Mapped[str] = mapped_column(String(12))
    revision: Mapped[int] = mapped_column(Integer)
    payload: Mapped[dict] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    lease_until: Mapped[datetime | None] = mapped_column(UTCDateTime())
    operation: Mapped[str | None] = mapped_column(String(64))
    last_operation: Mapped[str | None] = mapped_column(String(64))
