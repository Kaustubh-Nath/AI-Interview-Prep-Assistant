from pathlib import Path

from streamlit.testing.v1 import AppTest


def open_app(monkeypatch, tmp_path):
    from config import settings

    load_settings = settings.load_settings
    monkeypatch.setattr(
        settings, "load_settings",
        lambda secrets: load_settings(secrets, env_file=tmp_path / ".env"),
    )
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15)
    app.secrets["GROQ_API_KEY"] = "mock-app-key"
    return app.run()


def test_question_generation_workflow(monkeypatch, tmp_path, respond, question_payload, stub_groq):
    respond(question_payload)
    app = open_app(monkeypatch, tmp_path)
    next(button for button in app.sidebar.button if "Start Interview" in button.label).click().run()
    assert not app.exception
    assert any("3 Interview Questions" in item.value for item in app.success)
    assert len(app.expander) == 3
    assert len(app.get("download_button")) == 1
    stub_groq[1].assert_called_once()


def test_answer_evaluation_workflow(monkeypatch, tmp_path, respond, feedback_payload, stub_groq):
    respond(feedback_payload)
    app = open_app(monkeypatch, tmp_path)
    app.text_area[0].set_value("Explain a tradeoff.")
    app.text_area[1].set_value("I would compare operational costs.")
    next(button for button in app.button if button.label == "Evaluate Answer").click().run()
    assert not app.exception
    assert any("8/10" in item.value for item in app.markdown)
    assert any(item.value == feedback_payload["improved_answer"] for item in app.info)
    stub_groq[1].assert_called_once()


def test_invalid_model_output_is_not_rendered(monkeypatch, tmp_path, respond):
    respond({"private text": "unexpected output"})
    app = open_app(monkeypatch, tmp_path)
    next(button for button in app.sidebar.button if "Start Interview" in button.label).click().run()
    assert not app.exception
    assert [item.value for item in app.error] == ["The AI returned an invalid response. Try again."]
    assert len(app.text_area) == 2
