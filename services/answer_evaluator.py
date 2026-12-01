"""Evaluate a candidate answer and validate the returned feedback."""

from core.llm_client import GroqClient
from core.validators import validate_response
from models.schemas import AnswerEvaluation
from prompts import evaluate_prompt


def evaluate_answer(client: GroqClient, question: str, answer: str) -> AnswerEvaluation:
    prompt = evaluate_prompt(question, answer)
    return validate_response(client.complete(prompt), AnswerEvaluation)
