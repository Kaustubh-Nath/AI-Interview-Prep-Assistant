"""Calculate explainable compatibility from confirmed evidence."""

from dataclasses import dataclass, fields
from math import isclose
import re
from collections.abc import Callable
from typing import Literal, TypeVar

from models.intelligence import (
    CandidateContext, ComponentScore, FocusTopic, JobContext, MatchResult, SkillCoverage, SkillRequirement, SourceClaim,
)
from services.skill_normalizer import label_key, normalize_skills, skill_key


@dataclass(frozen=True)
class MatchWeights:
    required_skills: float = .40
    experience: float = .25
    preferred_skills: float = .15
    projects: float = .10
    education: float = .10
    minimum_coverage: float = .40

    def __post_init__(self) -> None:
        weights = [getattr(self, field.name) for field in fields(self) if field.name != "minimum_coverage"]
        if any(not 0 <= weight <= 1 for weight in weights) or not isclose(sum(weights), 1):
            raise ValueError("Component weights must be nonnegative and sum to one")
        if not 0 <= self.minimum_coverage <= 1:
            raise ValueError("Minimum coverage must be between zero and one")


PROTECTED_CRITERIA = re.compile(
    r"\b(?:age|citizenship|national origin|nationality|race|ethnicity|religion|gender|sex|"
    r"sexual orientation|disability|pregnancy|marital status|family status|birth date|years old)\b",
    re.I,
)


Claim = TypeVar("Claim", bound=SourceClaim)


def _unique(items: list[Claim], key: Callable[[str], str]) -> list[Claim]:
    results: dict[str, Claim] = {}
    for item in items:
        if PROTECTED_CRITERIA.search(item.label):
            continue
        identifier = key(item.label)
        if identifier not in results or (
            results[identifier].provenance == "inferred" and item.provenance == "documented"
        ):
            results[identifier] = item
    return list(results.values())


def _component(name: str, weight: float, results: list[bool | None]) -> ComponentScore:
    evidenced = [result for result in results if result is not None]
    return ComponentScore(
        name=name, weight=weight, applicable=len(results), evidenced=len(evidenced),
        score=100 * sum(evidenced) / len(evidenced) if evidenced else None,
    )


def _focus(
    candidate: CandidateContext, job: JobContext, gaps: list[str],
    matched: list[str], unknown: list[str],
) -> list[FocusTopic]:
    topics: dict[str, FocusTopic] = {}

    def add(label: str, reason: str, priority: Literal["high", "medium", "low"]) -> None:
        key = skill_key(label)
        if key not in topics and len(topics) < 10 and not PROTECTED_CRITERIA.search(label):
            topics[key] = FocusTopic(topic=label, reason=reason, priority=priority)

    for label in gaps:
        add(label, "Prepare this requirement and identify a concrete example or learning goal.", "high")
    for label in unknown:
        add(label, "Clarify this qualification and prepare supporting examples if available.", "high")
    for label in matched:
        add(label, f"Practice explaining an example at your stated {candidate.experience_level} level.", "medium")
    for item in job.responsibilities:
        if item.provenance == "documented":
            add(item.label, "Prepare an example related to this job responsibility.", "medium")
    for project in candidate.projects:
        add(project.label, "Practice describing your contribution, decisions and project outcome.", "medium")
    for topic in candidate.preferred_interview_topics:
        add(topic, "Included in your preferred interview topics.", "medium")
    for item in job.interview_topics:
        add(item.label, "Potential interview topic suggested by the job description.", "low")
    return list(topics.values())


def match_candidate(
    candidate: CandidateContext, job: JobContext, weights: MatchWeights = MatchWeights(),
) -> MatchResult:
    """Evaluate known criteria. Leave absent or ambiguous evidence unscored."""
    technical = normalize_skills(item.label for item in candidate.technical_skills)
    interpersonal = normalize_skills(item.label for item in candidate.interpersonal_skills)
    absent = normalize_skills(candidate.skills_not_held)
    required = _unique(job.required_skills, skill_key)
    required_keys = {
        skill_key(item.label) for item in required
        if item.provenance == "documented" and item.kind != "ambiguous"
    }
    preferred = [
        item for item in _unique(job.preferred_skills, skill_key)
        if skill_key(item.label) not in required_keys
    ]
    matched: list[str] = []
    missing: list[str] = []
    confirmed_gaps: list[str] = []
    unknown = list(dict.fromkeys(job.unknowns))
    unknown.extend(f"Candidate: {item}" for item in candidate.unknowns)

    def skill_results(items: list[SkillRequirement]) -> list[bool | None]:
        results = []
        for item in items:
            key = skill_key(item.label)
            available = key in (technical if item.kind == "technical" else interpersonal)
            if item.provenance != "documented" or item.kind == "ambiguous":
                unknown.append(item.label)
                results.append(None)
            elif available and key not in absent:
                matched.append(item.label)
                results.append(True)
            elif key in absent and not available:
                confirmed_gaps.append(item.label)
                results.append(False)
            else:
                missing.append(item.label)
                results.append(None)
        return results

    def alignment(items: list[SourceClaim], confirmed: set[str]) -> list[bool | None]:
        results = []
        for item in _unique(items, label_key):
            evidenced = item.provenance == "documented" and label_key(item.label) in confirmed
            results.append(True if evidenced else None)
            if not evidenced:
                unknown.append(item.label)
        return results

    experience = []
    for item in _unique(job.experience, label_key):
        minimum = item.minimum_months
        has_scope = candidate.experience_scope and label_key(candidate.experience_scope) == label_key(item.label)
        if (item.provenance == "documented" and minimum is not None
                and candidate.relevant_experience_months is not None and has_scope):
            experience.append(candidate.relevant_experience_months >= minimum)
        else:
            experience.append(None)
            unknown.append(item.label)

    required_results = skill_results(required)
    preferred_results = skill_results(preferred)

    def coverage_of(results: list[bool | None]) -> SkillCoverage:
        return SkillCoverage(
            matched=results.count(True), listed=len(results),
            evidenced=sum(result is not None for result in results),
        )

    qualifications = {label_key(item.label) for item in candidate.education + candidate.certifications}
    projects = {label_key(item.label) for item in candidate.projects}
    components = [
        _component("Required technical skills", weights.required_skills, [value for item, value in zip(required, required_results, strict=True)
                    if item.kind in {"technical", "ambiguous"}]),
        _component("Relevant experience", weights.experience, experience),
        _component("Preferred skills", weights.preferred_skills, preferred_results),
        _component("Relevant projects", weights.projects, alignment(job.project_expectations, projects)),
        _component("Education and qualifications", weights.education, alignment(job.education, qualifications)),
    ]
    applicable_weight = sum(item.weight for item in components if item.applicable)
    covered_weight = sum(item.weight * item.evidenced / item.applicable for item in components if item.applicable)
    coverage = covered_weight / applicable_weight if applicable_weight else None
    compatibility: float | None = None
    status = "unavailable"
    if covered_weight and coverage >= weights.minimum_coverage:
        compatibility = sum(
            item.weight * item.evidenced / item.applicable * item.score
            for item in components if item.score is not None
        ) / covered_weight
        compatibility = min(100, compatibility)
        status = "scored" if isclose(coverage, 1) and not unknown else "provisional"
    required_labels = {item.label for item in required}
    priority_gaps = [label for label in confirmed_gaps + missing if label in required_labels]
    focus = _focus(candidate, job, priority_gaps, matched, unknown)
    for component in components:
        if not component.applicable:
            unknown.append(f"{component.name}: no applicable requirement provided")
    return MatchResult(
        compatibility=compatibility, evidence_coverage=None if coverage is None else min(100, 100 * coverage),
        status=status, components=components, matched_skills=matched,
        required_coverage=coverage_of(required_results),
        preferred_coverage=coverage_of(preferred_results), skills_not_evidenced=missing,
        confirmed_skill_gaps=confirmed_gaps, unknown_qualifications=list(dict.fromkeys(unknown)), focus=focus,
    )
