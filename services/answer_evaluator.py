"""Evaluate a candidate answer and validate the returned feedback."""

from datetime import datetime, timezone
from typing import TypeVar
from uuid import uuid4

from config.rubrics import RUBRICS
from models.assessment import Assessment

from core.exceptions import InputError, ResponseError
from core.llm_client import GroqClient
from core.text import redact_contacts
from core.validators import validate_response
from models.mock_interview import MockEvaluation
from models.practice import MAX_ANSWER_CHARS, DimensionEvaluationResponse, PracticeEvaluation, PracticeQuestion
from models.schemas import AnswerEvaluation
from prompts import evaluate_prompt, practice_evaluation_prompt


def evaluate_answer(client: GroqClient, question: str, answer: str) -> AnswerEvaluation:
    prompt = evaluate_prompt(question, answer)
    return validate_response(client.complete(prompt), AnswerEvaluation)


def evaluate_practice_answer(client: GroqClient, question: PracticeQuestion, answer: str) -> PracticeEvaluation:
    """Evaluate a submitted answer against the question's validated rubric."""
    return _evaluate(client, question, answer, PracticeEvaluation)


def evaluate_mock_answer(client: GroqClient, question: PracticeQuestion, answer: str) -> MockEvaluation:
    return _evaluate(client, question, answer, MockEvaluation)


Evaluation = TypeVar("Evaluation", bound=PracticeEvaluation)


def _evaluate(
    client: GroqClient, question: PracticeQuestion, answer: str, schema: type[Evaluation],
) -> Evaluation:
    if len(answer) > MAX_ANSWER_CHARS:
        raise InputError(f"Keep your answer within {MAX_ANSWER_CHARS:,} characters.")
    safe_answer = redact_contacts(answer)
    if not safe_answer:
        raise InputError("Enter an answer before requesting feedback.")
    rubric = question.model_dump(exclude={"id", "relevance"})
    prompt = practice_evaluation_prompt(rubric, safe_answer, weights=RUBRICS[question.category])
    for attempt in range(2):
        try:
            result = validate_response(client.complete(prompt), DimensionEvaluationResponse)
            weights = RUBRICS[question.category]
            if result.dimensions.keys() != weights.keys():
                raise ResponseError("The AI did not assess the exact rubric dimensions.")
            assessment = Assessment(
                evaluation_id=uuid4().hex, question_id=question.id, category=question.category,
                topic=question.topic, difficulty=question.difficulty, dimensions=result.dimensions, weights=weights,
            )
            return schema(
                **result.model_dump(exclude={"dimensions", "score"}),
                score=assessment.weighted_score, assessment=assessment, evaluated_at=datetime.now(timezone.utc),
            )
        except ResponseError:
            if attempt:
                raise ResponseError("The AI returned incomplete feedback. Your answer is saved. Try evaluating again.") from None
            prompt = "Return a complete JSON evaluation with every required field and a valid score.\n" + prompt
    raise AssertionError("Answer evaluation attempts exhausted")
