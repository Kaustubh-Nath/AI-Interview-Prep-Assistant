"""Local practice state and minimal, opt-in personalization."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import json
from uuid import uuid4

from core.text import redact_contacts
from models.intelligence import CandidateContext, JobContext
from models.practice import PracticeConfig, PracticeEvaluation, PracticeQuestion
from services.skill_matcher import match_candidate
from services.skill_normalizer import skill_key


def _excerpt(value: str) -> str:
    return " ".join(redact_contacts(value).split())[:240]


def _excerpts(values: list[str]) -> list[str]:
    selected = [_excerpt(value) for value in values[:8]]
    return list(dict.fromkeys(value for value in selected if value))


def practice_context(
    config: PracticeConfig, profile: CandidateContext | None, job: JobContext | None,
) -> dict[str, object]:
    """Build a bounded snapshot from confirmed inputs without raw postings or quotes."""
    context = {}
    if config.use_profile and profile:
        skills = [item.label for item in profile.technical_skills]
        if config.preferred_topic:
            target = skill_key(config.preferred_topic)
            skills.sort(key=lambda label: skill_key(label) != target)
        context["candidate"] = {
            "technical_skills": _excerpts(skills),
            "interpersonal_skills": _excerpts([item.label for item in profile.interpersonal_skills]),
            "projects": [
                {"project": _excerpt(item.label), "technologies": _excerpts(item.technologies)}
                for item in profile.projects[:4] if _excerpt(item.label)
            ],
            "employment_roles": _excerpts([item.label for item in profile.employment]),
            "preferred_topics": _excerpts(profile.preferred_interview_topics),
        }
    if config.use_job and job:
        context["job_requirements"] = {
            "required_skills": _excerpts([item.label for item in job.required_skills if item.provenance == "documented"]),
            "preferred_skills": _excerpts([item.label for item in job.preferred_skills if item.provenance == "documented"]),
            "responsibilities": _excerpts([item.label for item in job.responsibilities if item.provenance == "documented"]),
        }
        if config.use_profile and profile:
            match = match_candidate(profile, job)
            context["confirmed_skill_gaps"] = _excerpts(match.confirmed_skill_gaps)
            context["skills_to_check"] = _excerpts(match.skills_not_evidenced)
    return context


@dataclass
class PracticeTurn:
    question: PracticeQuestion
    answer: str = ""
    evaluation: PracticeEvaluation | None = None
    evaluated_answer: str | None = None
    revealed: bool = False
    skipped: bool = False
    evaluation_failed: bool = False

    @property
    def can_replace(self) -> bool:
        return not self.answer.strip() and self.evaluation is None


@dataclass
class PracticeSession:
    configuration: PracticeConfig
    context_fingerprint: bytes
    turns: list[PracticeTurn]
    current: int = 0
    previous_questions: list[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: uuid4().hex)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    presented_turns: dict[str, PracticeTurn] = field(default_factory=dict)
    finalized: bool = False
    completion_reason: str = ""

    def finalize(self, reason: str) -> None:
        self.finalized = True
        self.completion_reason = reason

    @classmethod
    def start(cls, configuration: PracticeConfig, context: dict[str, object], questions: list[PracticeQuestion]) -> "PracticeSession":
        return cls(configuration, cls._fingerprint(context), [PracticeTurn(question) for question in questions])

    @staticmethod
    def _fingerprint(context: dict[str, object]) -> bytes:
        return sha256(json.dumps(context, sort_keys=True).encode()).digest()

    def matches_context(self, context: dict[str, object]) -> bool:
        return self.context_fingerprint == self._fingerprint(context)

    def move(self, step: int) -> None:
        self.current = max(0, min(self.current + step, len(self.turns) - 1))

    def skip(self) -> None:
        if self.turns[self.current].evaluation is None:
            self.turns[self.current].skipped = True
        self.move(1)

    def replaceable(self, *, single: bool) -> list[int]:
        positions = [self.current] if single else range(len(self.turns))
        return [index for index in positions if self.turns[index].can_replace]

    def exclusion_questions(self) -> list[str]:
        return [*self.previous_questions, *(turn.question.question for turn in self.turns)]

    def replace(self, positions: list[int], questions: list[PracticeQuestion]) -> None:
        if (len(positions) != len(questions) or len(set(positions)) != len(positions)
                or any(not 0 <= index < len(self.turns) or not self.turns[index].can_replace for index in positions)):
            raise ValueError("Only unanswered questions can be replaced")
        for position, question in zip(positions, questions, strict=True):
            self.previous_questions.append(self.turns[position].question.question)
            self.turns[position] = PracticeTurn(question)
