from pathlib import Path

from streamlit.testing.v1 import AppTest

from test_intelligence_analysis import claim, job_payload


def workspace(monkeypatch, tmp_path):
    from config import settings

    load_settings = settings.load_settings
    isolated_env = tmp_path / ".env"
    monkeypatch.setattr(settings, "load_settings",
                        lambda secrets: load_settings(secrets, env_file=isolated_env))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15)
    app.secrets["GROQ_API_KEY"] = "mock-candidate-key"
    app.run()
    app.sidebar.radio[0].set_value("Candidate Intelligence").run()
    assert not app.exception
    return app


def button(app, text):
    return next(item for item in app.button if item.label == text)


def confirm_profile(app, skills="Python"):
    app.text_input(key="ci_role").set_value("Developer")
    app.selectbox(key="ci_level").set_value("Junior")
    app.multiselect(key="ci_skills").set_value(skills.split("\n"))
    button(app, "Save and confirm profile").click().run()
    assert not app.exception


def analyze_posting(app, respond):
    text = "Required: Python. Preferred: SQL."
    respond(job_payload(required_skills=[claim("Python", "Required: Python.", kind="technical")],
                        preferred_skills=[claim("SQL", "Preferred: SQL.", kind="technical")]))
    app.text_area(key="ci_job_text").set_value(text)
    app.checkbox(key="ci_job_consent").check().run()
    button(app, "Analyze job description").click().run()
    assert not app.exception


def test_manual_profile_and_job_analysis_survive_reruns_and_navigation(
    monkeypatch, tmp_path, respond, stub_groq,
):
    app = workspace(monkeypatch, tmp_path)
    confirm_profile(app)
    analyze_posting(app, respond)
    button(app, "Calculate compatibility").click().run()
    assert app.session_state["ci_match"].matched_skills == ["Python"]
    assert app.session_state["ci_match"].skills_not_evidenced == ["SQL"]
    app.sidebar.radio[0].set_value("Interview Practice").run()
    app.sidebar.radio[0].set_value("Candidate Intelligence").run()
    assert app.session_state["ci_profile"].target_role == "Developer"
    assert app.session_state["ci_match"].matched_skills == ["Python"]
    assert app.text_area(key="ci_job_text").value == "Required: Python. Preferred: SQL."
    button(app, "Analyze job description").click().run()
    assert not app.exception
    stub_groq[1].assert_called_once()


def test_editing_profile_or_job_invalidates_match(monkeypatch, tmp_path, respond):
    app = workspace(monkeypatch, tmp_path)
    confirm_profile(app)
    analyze_posting(app, respond)
    button(app, "Calculate compatibility").click().run()
    confirm_profile(app, "SQL")
    assert "ci_match" not in app.session_state
    button(app, "Calculate compatibility").click().run()
    app.text_area(key="ci_job_text").set_value("Different posting").run()
    assert "ci_match" not in app.session_state
    assert "ci_job" not in app.session_state
    assert not app.exception


def test_manual_profile_requires_role_level_and_skills_without_calling_groq(monkeypatch, tmp_path, stub_groq):
    app = workspace(monkeypatch, tmp_path)
    button(app, "Save and confirm profile").click().run()
    assert len(app.error) == 1
    assert "ci_profile" not in app.session_state
    app.text_input(key="ci_role").set_value("Developer")
    app.selectbox(key="ci_level").set_value("Student")
    button(app, "Save and confirm profile").click().run()
    assert "ci_profile" not in app.session_state
    app.multiselect(key="ci_skills").set_value(["Python"])
    button(app, "Save and confirm profile").click().run()
    assert app.session_state["ci_profile"].experience_level == "Student"
    assert not app.session_state["ci_profile"].education
    assert not app.get("file_uploader")
    assert not any("resume" in tab.label.casefold() for tab in app.tabs)
    stub_groq[0].assert_not_called()


def test_custom_skills_and_repeatable_entries_are_editable_and_clearable(monkeypatch, tmp_path, stub_groq):
    app = workspace(monkeypatch, tmp_path)
    confirm_profile(app, "Python\nJS\nJavaScript\nCustom engine")
    app.text_input(key="ci_company").set_value("Example Technologies")
    app.text_area(key="ci_topics").set_value("Distributed caches")
    button(app, "Add role").click().run()
    app.text_input(key="ci_entry_employment_0_label").set_value("Developer intern")
    app.text_input(key="ci_entry_employment_0_organization").set_value("Example Studio")
    button(app, "Add project").click().run()
    app.text_input(key="ci_entry_projects_1_label").set_value("Inventory dashboard")
    app.text_input(key="ci_entry_projects_1_technologies").set_value("Postgres, SQL, PostgreSQL")
    button(app, "Save and confirm profile").click().run()
    profile = app.session_state["ci_profile"]
    assert [item.label for item in profile.technical_skills] == ["Python", "JavaScript", "Custom engine"]
    assert profile.target_company == "Example Technologies"
    assert profile.preferred_interview_topics == ["Distributed caches"]
    assert profile.employment[0].organization == "Example Studio"
    assert profile.projects[0].technologies == ["PostgreSQL", "SQL"]
    assert profile.employment[0].provenance == "candidate_confirmed"
    assert "source" not in profile.employment[0].model_dump()

    app.button(key="ci_remove_employment_0").click().run()
    app.multiselect(key="ci_skills").set_value(["Python", "Custom engine"])
    button(app, "Save and confirm profile").click().run()
    assert not app.session_state["ci_profile"].employment
    assert [item.label for item in app.session_state["ci_profile"].technical_skills] == ["Python", "Custom engine"]
    assert app.session_state["ci_profile"].projects[0].label == "Inventory dashboard"
    button(app, "Clear candidate and job session").click().run()
    assert "ci_profile" not in app.session_state
    assert "ci_rows_projects" not in app.session_state
    assert app.multiselect(key="ci_skills").value == []
    assert app.text_input(key="ci_company").value == ""
    stub_groq[0].assert_not_called()


def test_job_analysis_only_transmits_posting_and_clear_removes_job_results(monkeypatch, tmp_path, respond, stub_groq):
    app = workspace(monkeypatch, tmp_path)
    confirm_profile(app)
    app.text_input(key="ci_company").set_value("Private target company")
    app.text_area(key="ci_absent").set_value("SQL")
    button(app, "Save and confirm profile").click().run()
    analyze_posting(app, respond)
    button(app, "Calculate compatibility").click().run()
    result = app.session_state["ci_match"]
    assert result.confirmed_skill_gaps == ["SQL"]
    assert result.skills_not_evidenced == []
    assert "Private target company" not in stub_groq[1].call_args.kwargs["messages"][1]["content"]
    button(app, "Clear candidate and job session").click().run()
    assert all(key not in app.session_state for key in ("ci_profile", "ci_job", "ci_match"))
    assert app.text_area(key="ci_job_text").value == ""
