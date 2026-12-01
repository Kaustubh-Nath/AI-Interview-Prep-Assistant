import pytest

from models.intelligence import CandidateContext, ConfirmedItem, EducationEntry, JobContext, ProjectEntry
from services.skill_matcher import MatchWeights, match_candidate
from services.skill_normalizer import normalize_skills, skill_key
from test_intelligence_analysis import claim, job_payload


def profile(**fields):
    return CandidateContext(target_role="Developer", experience_level="Junior", **fields)


def job(**fields):
    return JobContext.model_validate(job_payload(**fields))


def skill(label, **fields):
    return claim(label, **({"kind": "technical"} | fields))


def confirmed(*items):
    return [ConfirmedItem(label=item) for item in items]


def test_aliases_preserve_spellings_and_remove_duplicates():
    normalized = normalize_skills([" JS ", "JavaScript", "JS", "JS", "Postgres", "PostgreSQL",
                                   "ML", "Machine  Learning", "sklearn"])
    assert len(normalized) == 4
    assert normalized["javascript"].originals == (" JS ", "JavaScript", "JS")
    assert normalized["scikit-learn"].canonical == "scikit-learn"


@pytest.mark.parametrize(("first", "second"), [
    ("Java", "JavaScript"), ("SQL", "MySQL"), ("Python", "Pandas"),
])
def test_related_skills_are_not_equivalent(first, second):
    assert skill_key(first) != skill_key(second)


def test_weighted_score_uses_all_five_components():
    candidate = profile(technical_skills=confirmed("JS"), skills_not_held=["SQL"],
                        relevant_experience_months=12, experience_scope="JavaScript",
                        projects=[ProjectEntry(label="Dashboard")], education=[EducationEntry(label="BSc")])
    context = job(
        required_skills=[skill("JavaScript"), skill("JS"), skill("SQL")],
        preferred_skills=[skill("JS"), skill("PostgreSQL")],
        experience=[claim("JavaScript", "Minimum 2 years in JavaScript", minimum_months=24)],
        project_expectations=[claim("Dashboard")], education=[claim("BSc")],
    )
    result = match_candidate(candidate, context)
    assert result.evidence_coverage == pytest.approx(85)
    assert result.compatibility == pytest.approx(40 / .85)
    assert result.status == "provisional"
    assert result.required_coverage.matched == 1
    assert result.required_coverage.listed == 2
    assert result.preferred_coverage.listed == 1
    assert result.skills_not_evidenced == ["PostgreSQL"]
    assert result.confirmed_skill_gaps == ["SQL"]
    assert result.matched_skills == ["JavaScript"]
    assert result.focus[0].topic == "SQL"


def test_missing_evidence_is_not_a_negative_and_can_suppress_score():
    candidate = profile(technical_skills=confirmed("Python"), experience_scope="Developer")
    context = job(required_skills=[skill("Python"), skill("SQL"), skill("Java")],
                  experience=[claim("Developer", "2 years Developer", minimum_months=24)])
    result = match_candidate(candidate, context)
    assert result.status == "unavailable"
    assert result.compatibility is None
    assert result.components[0].score == 100
    assert result.skills_not_evidenced == ["SQL", "Java"]
    assert result.confirmed_skill_gaps == []
    assert "Developer" in result.unknown_qualifications


def test_ambiguous_and_inferred_requirements_are_not_scored():
    context = job(required_skills=[skill("Python", provenance="inferred"), skill("SQL", kind="ambiguous")])
    result = match_candidate(profile(technical_skills=confirmed("Python", "SQL")), context)
    assert result.compatibility is None
    assert result.evidence_coverage == 0
    assert {"Python", "SQL"} <= set(result.unknown_qualifications)


def test_inapplicable_criteria_and_protected_fields_do_not_affect_score():
    context = job(required_skills=[skill("Python")])
    first = profile(target_company="Synthetic Company", technical_skills=confirmed("Python"))
    second = first.model_copy(update={"target_company": "Different Company"})
    result = match_candidate(first, context)
    assert result == match_candidate(second, context)
    assert result.compatibility == 100
    assert result.evidence_coverage == 100
    assert result.status == "scored"


def test_match_weights_must_sum_to_one():
    with pytest.raises(ValueError):
        MatchWeights(required_skills=.1)


def test_mislabeled_protected_characteristic_is_excluded():
    context = job(required_skills=[skill("Age 30"), skill("Python")])
    candidate = profile(technical_skills=confirmed("Python"), skills_not_held=["Age 30"])
    result = match_candidate(candidate, context)
    assert result.required_coverage.listed == 1
    assert result.compatibility == 100
    assert all("Age" not in topic.topic for topic in result.focus)
