import json

import pytest

from core.exceptions import ResponseError
from core.validators import validate_response
from models.schemas import AnswerEvaluation, QuestionGenerationResponse


def test_accepts_fenced_json_and_preserves_embedded_backticks(question_payload):
    question_payload[0]["ideal_answer"] = "Use ``` in this example"
    raw = "```json\n" + json.dumps(question_payload) + "\n```"
    parsed = validate_response(raw, QuestionGenerationResponse)
    assert len(parsed.root) == 3
    assert parsed.root[0].ideal_answer == question_payload[0]["ideal_answer"]
    assert json.loads(parsed.model_dump_json()) == question_payload


@pytest.mark.parametrize("raw", ["", " ", "{broken", "null", "{}", "[]", "prefix []", "[] trailing"])
def test_rejects_malformed_or_wrong_shape(raw):
    with pytest.raises(ResponseError):
        validate_response(raw, QuestionGenerationResponse)


@pytest.mark.parametrize(("field", "value"), [
    ("score", -1), ("score", 11), ("score", "8"), ("score", 8.0),
    ("score", True), ("communication", []), ("improved_answer", " "),
])
def test_rejects_incorrect_types_and_scores(feedback_payload, field, value):
    feedback_payload[field] = value
    with pytest.raises(ResponseError):
        validate_response(json.dumps(feedback_payload), AnswerEvaluation)


def test_missing_fields_and_extra_fields_are_rejected(question_payload, feedback_payload):
    del question_payload[0]["tip"]
    feedback_payload["unexpected"] = "extra"
    with pytest.raises(ResponseError):
        validate_response(json.dumps(question_payload), QuestionGenerationResponse)
    with pytest.raises(ResponseError):
        validate_response(json.dumps(feedback_payload), AnswerEvaluation)


@pytest.mark.parametrize("score", [0, 10])
def test_accepts_score_bounds(feedback_payload, score):
    feedback_payload["score"] = score
    assert validate_response(json.dumps(feedback_payload), AnswerEvaluation).score == score
