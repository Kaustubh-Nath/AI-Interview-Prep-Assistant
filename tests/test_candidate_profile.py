import pytest
from pydantic import ValidationError

from models.intelligence import CandidateContext, EXPERIENCE_LEVELS


def candidate(**updates):
    data = {"target_role": "  Developer  ", "experience_level": "Junior",
            "technical_skills": [{"label": " Python "}]}
    return CandidateContext.model_validate(data | updates)


@pytest.mark.parametrize("level", EXPERIENCE_LEVELS)
def test_manual_profile_supports_all_experience_levels(level):
    profile = candidate(experience_level=level)
    assert profile.target_role == "Developer"
    assert profile.experience_level == level
    assert profile.technical_skills[0].model_dump() == {
        "label": "Python", "provenance": "candidate_confirmed",
    }


@pytest.mark.parametrize("updates", [
    {"target_role": " "}, {"experience_level": "Expert"}, {"technical_skills": []},
    {"technical_skills": [{"label": "\u200b"}]},
    {"education": [{"label": "", "institution": "Example University"}]},
])
def test_manual_profile_rejects_invalid_and_empty_data(updates):
    with pytest.raises(ValidationError):
        candidate(**updates)


def test_manual_profile_normalizes_aliases_and_rejects_conflicting_gaps():
    profile = candidate(technical_skills=[
        {"label": "ＪＳ"}, {"label": "JavaScript"}, {"label": "SQL"}, {"label": "MySQL"},
    ], skills_not_held=["Postgres", "PostgreSQL"])
    assert [item.label for item in profile.technical_skills] == ["JavaScript", "SQL", "MySQL"]
    assert profile.skills_not_held == ["PostgreSQL"]
    with pytest.raises(ValidationError, match="both held and not held"):
        candidate(technical_skills=[{"label": "JavaScript"}], skills_not_held=["JS"])


def test_optional_structured_entries_round_trip_as_candidate_confirmed():
    profile = candidate(
        education=[{"label": "BSc", "institution": "Example University", "period": "2021–2024"}],
        employment=[{"label": "Intern", "organization": "Example Studio", "period": "Summer 2023"}],
        projects=[{"label": "Portal", "technologies": ["Postgres", "PostgreSQL", "CSS"]}],
        certifications=[{"label": "Cloud Fundamentals", "issuer": "Example Academy", "year": "2024"}],
        interpersonal_skills=[{"label": "Communication"}], achievements=[{"label": "Reduced latency by 18%"}],
        target_company="Example Company", preferred_interview_topics=["Cloud deployment"],
    )
    restored = CandidateContext.model_validate_json(profile.model_dump_json())
    assert restored == profile
    assert restored.projects[0].technologies == ["PostgreSQL", "CSS"]
    assert restored.certifications[0].provenance == "candidate_confirmed"
