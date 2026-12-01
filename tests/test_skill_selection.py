import pytest

from config.skill_catalog import ROLE_SKILLS, SKILL_CATALOG
from core.exceptions import InputError
from models.intelligence import CandidateContext, JobContext
from models.practice import PracticeConfig
from services.practice_session import practice_context
from services.skill_matcher import match_candidate
from services.skill_normalizer import skill_key
from services.skill_selection import (
    ALL_CATEGORIES, PEOPLE_CATEGORY, ROLE_SUGGESTIONS, merge_selection, parse_custom_skills,
    role_suggestions, search_catalog,
)
from test_candidate_workspace import button, workspace
from test_intelligence_analysis import claim, job_payload


def test_catalog_integrity_and_role_entries():
    labels = [skill for category in SKILL_CATALOG.values() for skill in category]
    assert len(SKILL_CATALOG) == 23
    assert len(set(map(skill_key, labels))) == len(labels) >= 150
    assert len(ROLE_SKILLS) == 15
    assert set().union(*map(set, ROLE_SKILLS.values())) <= set(labels)


def test_category_search_and_aliases():
    assert search_catalog("Databases", "postgres") == (["PostgreSQL"], [])
    assert search_catalog("Frontend Development", "Postgres") == ([], [])
    assert search_catalog(PEOPLE_CATEGORY, "listening") == ([], ["Active Listening"])
    assert "JavaScript" in search_catalog(ALL_CATEGORIES, "  ＪＳ ")[0]
    assert search_catalog("missing category", "") == ([], [])


def test_deterministic_role_suggestions_and_unknown_role():
    assert role_suggestions("  DATA  ANALYST ")[0] == "SQL"
    assert search_catalog(ROLE_SUGGESTIONS, "", "HR Professional") == (
        ["Talent Acquisition", "Onboarding", "Employee Relations"], ["Empathy"],
    )
    assert not role_suggestions("Space florist")
    assert search_catalog(ROLE_SUGGESTIONS, "", "Space florist") == ([], [])


def test_custom_bulk_aliases_and_distinct_names():
    additions = parse_custom_skills("python, JS, JavaScript\nC, C++, C#, .NET, Node.js\nJava, SQL, MySQL, SAP FICO")
    technical, interpersonal = merge_selection(
        ["Python"], ["Communication"], additions, interpersonal_default=False,
    )
    assert technical == ["Python", "JavaScript", "C", "C++", "C#", ".NET", "Node.js",
                         "Java", "SQL", "MySQL", "SAP FICO"]
    assert interpersonal == ["Communication"]
    _, people = merge_selection([], [], ["Active Listening", "Mentoring teams"], interpersonal_default=True)
    assert people == ["Active Listening", "Mentoring teams"]


@pytest.mark.parametrize("text", [" ,\n ", "x" * 4_097, ",".join(["x"] * 41)])
def test_custom_batch_limits(text):
    with pytest.raises(InputError):
        parse_custom_skills(text)


def test_selection_length_and_total_limits():
    with pytest.raises(InputError, match="240"):
        merge_selection([], [], ["X" * 241], interpersonal_default=False)
    with pytest.raises(InputError, match="100"):
        merge_selection([f"Skill {i}" for i in range(100)], [], ["One more"], interpersonal_default=True)


def test_ui_filter_role_bulk_remove_and_confirmed_clear(monkeypatch, tmp_path, stub_groq):
    app = workspace(monkeypatch, tmp_path)
    app.text_input(key="ci_role").set_value("Data Analyst")
    app.selectbox(key="ci_skill_category").set_value(ROLE_SUGGESTIONS).run()
    assert "SQL" in app.multiselect(key="ci_skills").options
    assert app.multiselect(key="ci_skills").value == []
    app.multiselect(key="ci_skills").set_value(["SQL"]).run()
    app.selectbox(key="ci_skill_category").set_value("Frontend Development").run()
    app.text_input(key="ci_skill_query").set_value("React").run()
    assert app.multiselect(key="ci_skills").value == ["SQL"]
    assert app.multiselect(key="ci_skills").options == ["SQL", "React"]
    app.multiselect(key="ci_skills").set_value(["SQL", "React"]).run()
    app.text_area(key="ci_skill_custom").set_value("SAP FICO, sql\nC++")
    button(app, "Add Skill").click().run()
    assert app.multiselect(key="ci_skills").value == ["SQL", "React", "SAP FICO", "C++"]
    app.multiselect(key="ci_skills").set_value(["SQL", "SAP FICO", "C++"]).run()
    assert app.multiselect(key="ci_skills").value == ["SQL", "SAP FICO", "C++"]
    app.sidebar.radio[0].set_value("Interview Practice").run()
    app.sidebar.radio[0].set_value("Candidate Intelligence").run()
    assert app.multiselect(key="ci_skills").value == ["SQL", "SAP FICO", "C++"]
    assert button(app, "Clear all skills").disabled
    app.checkbox(key="ci_skill_clear_confirm").check().run()
    button(app, "Clear all skills").click().run()
    assert app.multiselect(key="ci_skills").value == []
    assert not app.exception
    stub_groq[0].assert_not_called()


def test_ui_custom_interpersonal_and_unknown_role(monkeypatch, tmp_path, stub_groq):
    app = workspace(monkeypatch, tmp_path)
    app.text_input(key="ci_role").set_value("Space florist")
    app.selectbox(key="ci_level").set_value("Student")
    app.selectbox(key="ci_skill_category").set_value(ROLE_SUGGESTIONS).run()
    button(app, "Add Skill").click().run()
    assert any("Enter at least one" in error.value for error in app.error)
    app.text_area(key="ci_skill_custom").set_value("Tally Prime")
    button(app, "Add Skill").click().run()
    app.selectbox(key="ci_skill_kind").set_value(PEOPLE_CATEGORY)
    app.text_area(key="ci_skill_custom").set_value("Meeting moderation")
    button(app, "Add Skill").click().run()
    button(app, "Save and confirm profile").click().run()
    profile = app.session_state["ci_profile"]
    assert [item.label for item in profile.technical_skills] == ["Tally Prime"]
    assert [item.label for item in profile.interpersonal_skills] == ["Meeting moderation"]
    assert not app.exception
    stub_groq[0].assert_not_called()


def test_custom_skill_matching_and_preferred_topic_personalization():
    profile = CandidateContext.model_validate({
        "target_role": "Analyst", "experience_level": "Junior",
        "technical_skills": [{"label": f"Skill {i}"} for i in range(8)] + [{"label": "SAP FICO"}],
    })
    job = JobContext.model_validate(job_payload(
        required_skills=[claim("sap fico", kind="technical")],
    ))
    result = match_candidate(profile, job)
    assert result.matched_skills == ["sap fico"]
    assert result.compatibility == 100
    assert result.focus[0].topic == "sap fico"
    config = PracticeConfig(target_role="Analyst", experience_level="Junior", preferred_topic="sap fico", use_profile=True)
    context = practice_context(config, profile, job)
    assert context["candidate"]["technical_skills"][0] == "SAP FICO"
    assert len(context["candidate"]["technical_skills"]) == 8
