import json

from conftest import completion
from models.intelligence import CandidateContext
from models.mock_interview import Reason, Status
from test_app import open_app
from test_llm_client import status_error
from test_practice_session import dimension_feedback, draft


def setup_session(monkeypatch, tmp_path):
    app = open_app(monkeypatch, tmp_path)
    app.sidebar.radio[0].set_value("Mock Interview").run()
    assert not app.exception
    return app


def button(app, label):
    return next(item for item in app.button if item.label == label)


def responder(create):
    def respond(**kwargs):
        prompt = kwargs["messages"][1]["content"]
        data = json.loads(prompt.split("Input data JSON:\n")[1])
        if "answer" in data:
            return completion(json.dumps(dimension_feedback(
                score=5, category=data["question"]["category"], missing_concepts=["Private feedback concept"], demonstrated_concepts=["Reasoning"],
            )))
        config = data["configuration"]
        return completion(json.dumps({"questions": [
            draft(f"Unique question {create.call_count}?", config["category"], config["difficulty"]),
        ]}))
    return respond


def test_simulation_end_to_end_hides_feedback_and_exports_on_completion(monkeypatch, tmp_path, stub_groq):
    app = setup_session(monkeypatch, tmp_path)
    create = stub_groq[1]
    create.side_effect = responder(create)
    app.selectbox(key="mi_mode").set_value("Simulation")
    app.number_input(key="mi_count").set_value(3)
    app.selectbox(key="mi_category").set_value("Behavioral")
    button(app, "Start mock interview").click().run()
    state = app.session_state["mi_state"]
    for i in range(3):
        assert state.status == Status.AWAITING
        assert not any("Private feedback concept" in item.value or "Reference for" in item.value for item in app.text)
        app.text_area(key=f"mi_answer_{state.current.question.id}").set_value(f"My answer {i}")
        button(app, "Submit answer").click().run()
        assert not app.exception
    assert state.completion_reason == Reason.QUESTIONS
    assert len(state.turns) == 3 and state.decisions[1].action == "follow_up"
    assert any("Average practice score: 5.0/10" in item.value for item in app.text)
    assert len(app.get("download_button")) == 1
    assert create.call_count == 6


def test_coaching_recovery_pause_retention_and_confirmation(monkeypatch, tmp_path, stub_groq):
    app = setup_session(monkeypatch, tmp_path)
    create = stub_groq[1]
    create.side_effect = responder(create)
    button(app, "Start mock interview").click().run()
    state = app.session_state["mi_state"]
    assert button(app, "Start new mock interview").disabled
    answer_key = f"mi_answer_{state.current.question.id}"
    app.text_area(key=answer_key).set_value("Keep this draft")
    button(app, "Pause interview").click().run()
    assert state.status == Status.PAUSED
    app.sidebar.radio[0].set_value("Interview Practice").run()
    app.sidebar.radio[0].set_value("Mock Interview").run()
    button(app, "Resume interview").click().run()
    assert app.text_area(key=answer_key).value == "Keep this draft"
    create.side_effect = status_error(401)
    button(app, "Submit answer").click().run()
    assert state.status == Status.ERROR and state.current.answer == "Keep this draft"
    create.side_effect = responder(create)
    button(app, "Retry failed operation").click().run()
    assert state.status == Status.SELECTING
    assert any("Private feedback concept" in item.value for item in app.text)
    assert len(state.turns) == 1
    button(app, "Continue interview").click().run()
    assert len(state.turns) == 2
    button(app, "End interview").click().run()
    assert state.completion_reason == Reason.USER
    assert button(app, "Discard interview").disabled
    app.checkbox(key="mi_discard").check().run()
    button(app, "Discard interview").click().run()
    assert "mi_state" not in app.session_state
    assert not app.exception


def test_context_withdrawal_blocks_new_requests_and_retains_transcript(monkeypatch, tmp_path, stub_groq):
    app = setup_session(monkeypatch, tmp_path)
    app.session_state["ci_profile"] = CandidateContext.model_validate({
        "target_role": "Analyst", "experience_level": "Junior",
        "technical_skills": [{"label": "SAP FICO"}], "preferred_interview_topics": ["SAP FICO"],
    })
    app.run()
    assert app.text_area(key="mi_topics").value == "SAP FICO"
    app.checkbox(key="mi_profile").check()
    create = stub_groq[1]
    create.side_effect = responder(create)
    button(app, "Start mock interview").click().run()
    assert "SAP FICO" in create.call_args.kwargs["messages"][1]["content"]
    app.checkbox(key="mi_profile").uncheck().run()
    assert button(app, "Submit answer").disabled
    assert button(app, "Skip question").disabled
    assert create.call_count == 1
    button(app, "End interview").click().run()
    assert len(app.get("download_button")) == 1


def test_confirmed_replacement_only_swaps_after_success(monkeypatch, tmp_path, stub_groq):
    app = setup_session(monkeypatch, tmp_path)
    create = stub_groq[1]
    create.side_effect = responder(create)
    button(app, "Start mock interview").click().run()
    original = app.session_state["mi_state"]
    app.checkbox(key=f"mi_replace_{original.id}").check().run()
    create.side_effect = status_error(401)
    button(app, "Start new mock interview").click().run()
    assert app.session_state["mi_state"].id == original.id
    assert any("API key" in error.value for error in app.error)
    create.side_effect = responder(create)
    button(app, "Start new mock interview").click().run()
    assert app.session_state["mi_state"].id != original.id
    assert button(app, "Start new mock interview").disabled
    assert not app.exception
