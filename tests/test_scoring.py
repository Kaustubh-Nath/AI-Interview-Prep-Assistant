import json
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from config.rubrics import RUBRICS, validate_weights
from models.assessment import Assessment, Dimension
from models.mock_interview import InterviewTurn, MockConfig, MockEvaluation
from models.practice import PracticeQuestion
from services.answer_evaluator import evaluate_practice_answer
from services.interview_policy import select_question
from services.mock_interview_session import initialize
from test_practice_session import dimension_feedback, draft, feedback


@pytest.mark.parametrize("weights", [{"test": 99}, {"test": 101}, {"a": 100, "b": 0}, {"test": True}, {}])
def test_bad_rubric_weights(weights):
    with pytest.raises(ValueError):
        validate_weights(weights)


@pytest.mark.parametrize("value", [-0.1, 10.1, float("inf"), float("nan"), "5", True])
def test_invalid_dimensions(value):
    with pytest.raises(ValidationError):
        Dimension(score=value, explanation="Reason")


@pytest.mark.parametrize("category", list(RUBRICS))
def test_concrete_question_category_controls_mixed_interview_rubric(category):
    config = MockConfig(target_role="Engineer", experience_level="Junior", category="Mixed")
    question = PracticeQuestion(id="q", **draft("Example?", category=category))
    client = Mock()
    client.complete.return_value = json.dumps(dimension_feedback(7.1, category=category))
    result = evaluate_practice_answer(client, question, "Synthetic response.")
    assert config.category == "Mixed"
    assert result.assessment.weights == RUBRICS[category]
    assert result.assessment.question_id == "q" and result.assessment.rubric_version == "v1"
    assert result.score == 7.1
    client.complete.assert_called_once()


def test_deterministic_weighted_score_ignores_model_total():
    questions = PracticeQuestion(id="q", **draft("Example?"))
    payload = dimension_feedback()
    for name, value in zip(RUBRICS["Technical"], (8, 7, 6, 9, 10), strict=True):
        payload["dimensions"][name]["score"] = value
    payload["score"] = 2
    client = Mock()
    client.complete.return_value = json.dumps(payload)
    result = evaluate_practice_answer(client, questions, "Example answer.")
    assert result.score == 7.75
    assert result.assessment.evaluation_id
    assert result.assessment.weighted_score == 7.75
    client.complete.assert_called_once()


def test_missing_rubric_dimension_requires_bounded_retry():
    question = PracticeQuestion(id="q", **draft("Example?"))
    payload = dimension_feedback()
    del payload["dimensions"]["clarity"]
    client = Mock()
    client.complete.side_effect = [json.dumps(payload), json.dumps(dimension_feedback())]
    assert evaluate_practice_answer(client, question, "Example answer.").score == 8
    assert client.complete.call_count == 2


@pytest.mark.parametrize(("score", "action"), [(3, "reduce"), (3.01, "follow_up"), (6, "follow_up"),
                                              (6.01, "maintain"), (8, "maintain"), (8.01, "increase")])
def test_adaptive_thresholds_have_no_decimal_gaps(score, action):
    cfg = MockConfig(target_role="Engineer", experience_level="Junior", category="Technical",
                     difficulty="Intermediate", preferred_topics=["Interfaces"])
    state = initialize(cfg, {}, 0)
    state.turns.append(InterviewTurn(
        question=PracticeQuestion(id="q", **draft("Example?", difficulty="Intermediate")),
        evaluation=MockEvaluation.model_validate(feedback(
            score=score, demonstrated_concepts=["Examples"], missing_concepts=["Constraints"],
        )),
    ))
    assert select_question(state).action == action
