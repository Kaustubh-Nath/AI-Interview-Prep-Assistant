import json

from conftest import completion
from models.intelligence import CandidateContext
from test_app import open_app
from test_llm_client import status_error
from test_practice_session import dimension_feedback, draft


def button(app, label):
    return next(item for item in app.button if item.label == label)


def generation(respond, *texts, category="Technical"):
    respond({"questions": [draft(text, category=category) for text in texts]})


def launch(app, count):
    app.number_input(key="ps_count").set_value(count)
    button(app, "Start practice session").click().run()
    assert not app.exception
    return app.session_state["ps_session"]


def answer_box(app, turn):
    return app.text_area(key=f"ps_answer_{turn.question.id}")


def test_studio_navigation_evaluation_visibility_and_duplicate_request_prevention(
    monkeypatch, tmp_path, respond, stub_groq,
):
    app = open_app(monkeypatch, tmp_path)
    assert app.number_input(key="ps_count").value == 5
    assert not any("Your practice answer" == row.label for row in app.text_area)
    generation(respond, "First?", "Second?")
    session = launch(app, 2)
    assert not any("Reference for" in value.value for value in app.text)
    assert any(item.value == "First?" for item in app.text)
    assert all(item.value != "Second?" for item in app.text)

    answer_box(app, session.turns[0]).set_value("My first answer.")
    respond(dimension_feedback())
    button(app, "Evaluate practice answer").click().run()
    assert session.turns[0].evaluation.score == 8
    assert any(item.value == "Reference for First?" for item in app.text)
    button(app, "Evaluate practice answer").click().run()
    assert stub_groq[1].call_count == 2

    button(app, "Next question").click().run()
    assert not any("Reference for" in value.value for value in app.text)
    button(app, "Reveal reference answer").click().run()
    assert any(item.value == "Reference for Second?" for item in app.text)
    button(app, "Previous question").click().run()
    assert answer_box(app, session.turns[0]).value == "My first answer."
    app.sidebar.radio[0].set_value("Candidate Intelligence").run()
    app.sidebar.radio[0].set_value("Interview Practice").run()
    assert answer_box(app, session.turns[0]).value == "My first answer."
    assert not app.exception
    assert stub_groq[1].call_count == 2


def test_regeneration_preserves_answers_and_failed_new_session_keeps_existing_state(
    monkeypatch, tmp_path, respond, stub_groq,
):
    app = open_app(monkeypatch, tmp_path)
    generation(respond, "First?", "Second?", "Third?")
    session = launch(app, 3)
    answer_box(app, session.turns[0]).set_value("Keep this draft.")
    button(app, "Next question").click().run()
    generation(respond, "New second?")
    button(app, "Regenerate this question").click().run()
    assert session.turns[1].question.question == "New second?"
    generation(respond, "New A?", "New B?")
    button(app, "Regenerate unanswered set").click().run()
    assert [turn.question.question for turn in session.turns] == ["First?", "New A?", "New B?"]
    assert session.turns[0].answer == "Keep this draft."
    app.selectbox(key="ps_difficulty").set_value("Advanced").run()
    assert session.configuration.difficulty == "Beginner"
    assert any("Start a new session" in message.value for message in app.info)

    create = stub_groq[1]
    create.side_effect = status_error(401)
    button(app, "Start new practice session").click().run()
    assert app.session_state["ps_session"] is session
    assert any("API key" in message.value for message in app.error)
    assert session.turns[0].answer == "Keep this draft."
    create.side_effect = None
    button(app, "Clear practice session").click().run()
    assert "ps_session" not in app.session_state
    assert app.number_input(key="ps_count").value == 5
    assert not app.exception


def test_confirmed_profile_prefills_untouched_settings_and_explicit_opt_in(
    monkeypatch, tmp_path, respond, stub_groq,
):
    app = open_app(monkeypatch, tmp_path)
    app.session_state["ci_profile"] = CandidateContext.model_validate({
        "target_role": "Data Engineer", "experience_level": "Senior", "target_company": "Example Labs",
        "technical_skills": [{"label": "Python"}], "preferred_interview_topics": ["Data quality"],
    })
    app.run()
    assert app.text_input(key="ps_role").value == "Data Engineer"
    assert app.selectbox(key="ps_level").value == "Senior"
    assert app.text_input(key="ps_company").value == "Example Labs"
    assert app.text_input(key="ps_topic").value == "Data quality"
    app.checkbox(key="ps_use_profile").check()
    generation(respond, "How do you validate data?")
    launch(app, 1)
    prompt = stub_groq[1].call_args.kwargs["messages"][1]["content"]
    payload = json.loads(prompt.split("Input data JSON:\n")[1])
    assert payload["confirmed_context"]["candidate"]["technical_skills"] == ["Python"]


def test_skip_and_evaluation_failure_keep_answer_draft(monkeypatch, tmp_path, respond, stub_groq):
    app = open_app(monkeypatch, tmp_path)
    generation(respond, "First?", "Second?")
    session = launch(app, 2)
    answer_box(app, session.turns[0]).set_value("My draft is retained.")
    create = stub_groq[1]
    create.side_effect = status_error(401)
    button(app, "Evaluate practice answer").click().run()
    assert session.turns[0].answer == "My draft is retained."
    assert session.turns[0].evaluation is None
    assert not session.turns[0].revealed
    button(app, "Skip question").click().run()
    assert session.current == 1 and session.turns[0].skipped
    assert session.turns[0].answer == "My draft is retained."
    assert not app.exception


def test_cleared_job_context_cannot_be_sent_again_and_explicit_restart_replaces_session(
    monkeypatch, tmp_path, respond, stub_groq,
):
    from models.intelligence import JobContext
    from test_intelligence_analysis import claim, job_payload

    app = open_app(monkeypatch, tmp_path)
    app.session_state["ci_job"] = JobContext.model_validate(job_payload(
        required_skills=[claim("Python", "Python required.", kind="technical")],
    ))
    app.run()
    app.checkbox(key="ps_use_job").check()
    generation(respond, "Original?")
    original = launch(app, 1)
    prompt = stub_groq[1].call_args.kwargs["messages"][1]["content"]
    assert json.loads(prompt.split("Input data JSON:\n")[1])["confirmed_context"]["job_requirements"]["required_skills"] == ["Python"]
    assert not hasattr(original, "context")

    app.sidebar.radio[0].set_value("Candidate Intelligence").run()
    button(app, "Clear candidate and job session").click().run()
    app.sidebar.radio[0].set_value("Interview Practice").run()
    assert button(app, "Regenerate this question").disabled
    assert button(app, "Regenerate unanswered set").disabled
    assert original.turns[0].question.question == "Original?"
    assert stub_groq[1].call_count == 1

    generation(respond, "New session?")
    button(app, "Start new practice session").click().run()
    assert app.session_state["ps_session"].turns[0].question.question == "New session?"
    assert stub_groq[1].call_count == 2
    assert not app.exception


def test_guided_download_excludes_unrevealed_reference_and_rubric():
    from models.practice import PracticeConfig, PracticeQuestion
    from services.practice_session import PracticeSession
    from ui.practice_studio import _download

    session = PracticeSession.start(
        PracticeConfig(target_role="Engineer", experience_level="Junior", question_count=1),
        {}, [PracticeQuestion(id="one", **draft("Explain the tradeoff?"))],
    )
    public = json.loads(_download(session))[0]
    assert public["question"] == "Explain the tradeoff?"
    assert {"reference_answer", "expected_concepts", "evaluation_criteria"}.isdisjoint(public)
