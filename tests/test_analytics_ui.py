from models.mock_interview import InterviewTurn, MockConfig, MockEvaluation, Reason, Status
from services.mock_interview_session import end, initialize
from test_analytics import row, session
from test_app import open_app
from test_practice_studio import launch
from test_practice_studio import generation


def button(app, label):
    return next(item for item in app.button if item.label == label)


def test_dashboard_filters_exports_clear_and_zero_requests(monkeypatch, tmp_path, stub_groq):
    app = open_app(monkeypatch, tmp_path)
    sample = session([row(1, 7, topic="SQL"), row(2, status="Skipped", topic="Git")])
    app.session_state["analytics_history"] = {"one": sample}
    app.sidebar.radio[0].set_value("Performance Analytics").run()
    assert not app.exception
    assert any(item.label == "Assessment coverage" and item.value == "50.00%" for item in app.metric)
    app.multiselect(key="an_filter_status_one").set_value(["Skipped"]).run()
    assert any(hasattr(frame.value, "columns") and list(frame.value.columns)[:1] == ["number"]
               and frame.value.iloc[0]["topic"] == "Git" for frame in app.dataframe)
    assert len(app.get("download_button")) == 2
    app.checkbox(key="an_confirm_clear").check().run()
    button(app, "Clear analytics history").click().run()
    assert app.session_state["analytics_history"] == {}
    assert not app.get("download_button")
    stub_groq[0].assert_not_called()


def test_active_simulation_hidden_then_archived_once(monkeypatch, tmp_path, stub_groq):
    app = open_app(monkeypatch, tmp_path)
    config = MockConfig(target_role="Engineer", experience_level="Junior", mode="Simulation")
    mock = initialize(config, {}, 0)
    sensitive = row(1, 7, answer="Private simulation answer")
    mock.turns.append(InterviewTurn(question=sensitive.question, answer=sensitive.answer,
                                    evaluation=MockEvaluation.model_validate(sensitive.evaluation.model_dump())))
    mock.status = Status.SELECTING
    app.session_state["mi_state"] = mock
    app.sidebar.radio[0].set_value("Performance Analytics").run()
    assert not app.session_state["analytics_history"]
    assert not app.metric and not app.get("download_button")
    end(mock, Reason.USER, 4)
    assert mock.status == Status.COMPLETED
    app.run()
    app.run()
    assert list(app.session_state["analytics_history"]) == [mock.id]
    app.checkbox(key="an_confirm_clear").check().run()
    button(app, "Clear analytics history").click().run()
    app.run()
    assert app.session_state["analytics_history"] == {}
    stub_groq[0].assert_not_called()


def test_practice_finalization_archives_presented_turn_and_survives_clear(monkeypatch, tmp_path, respond, stub_groq):
    app = open_app(monkeypatch, tmp_path)
    generation(respond, "First?", "Second?")
    active = launch(app, 2)
    button(app, "Finalize for analytics").click().run()
    assert active.finalized
    button(app, "Clear practice session").click().run()
    app.sidebar.radio[0].set_value("Performance Analytics").run()
    captured = app.session_state["analytics_history"][active.id]
    assert len(captured.questions) == 1 and captured.questions[0].status == "Unanswered"
    assert stub_groq[1].call_count == 1
