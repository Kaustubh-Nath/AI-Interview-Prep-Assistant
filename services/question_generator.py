"""Generate and validate interview questions."""

from core.llm_client import GroqClient
from core.validators import validate_response
from models.schemas import QuestionGenerationResponse
from prompts import interview_prompt


def generate_questions(
    client: GroqClient, role: str, experience: str, interview_type: str, difficulty: str
) -> QuestionGenerationResponse:
    prompt = interview_prompt(role, experience, interview_type, difficulty)
    return validate_response(client.complete(prompt), QuestionGenerationResponse)
