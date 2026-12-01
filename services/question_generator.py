"""Generate and validate interview questions."""

from uuid import uuid4

from core.exceptions import InputError, ResponseError
from core.llm_client import GroqClient
from core.text import normalize_text, redact_contacts
from core.validators import validate_response
from models.practice import MAX_QUESTIONS, PracticeConfig, PracticeQuestion, PracticeQuestionResponse
from models.schemas import QuestionGenerationResponse
from prompts import interview_prompt, practice_questions_prompt


def generate_questions(
    client: GroqClient, role: str, experience: str, interview_type: str, difficulty: str
) -> QuestionGenerationResponse:
    prompt = interview_prompt(role, experience, interview_type, difficulty)
    return validate_response(client.complete(prompt), QuestionGenerationResponse)


def question_key(text: str) -> str:
    """Normalize case, whitespace and sentence punctuation while preserving + and #."""
    return "".join(char for char in normalize_text(text).casefold() if char.isalnum() or char in "+#")


def generate_practice_questions(
    client: GroqClient, config: PracticeConfig, context: dict[str, object],
    *, count: int | None = None, excluded: tuple[str, ...] = (), strategy: dict[str, object] | None = None,
) -> list[PracticeQuestion]:
    """Generate the requested number or retry once on invalid model output."""
    count = config.question_count if count is None else count
    if not 1 <= count <= MAX_QUESTIONS:
        raise InputError(f"Choose between 1 and {MAX_QUESTIONS} questions.")
    configuration = config.model_dump(exclude={"use_profile", "use_job", "question_count"})
    for key in ("target_role", "target_company", "preferred_topic"):
        if configuration[key]:
            configuration[key] = redact_contacts(configuration[key]) or None
    if not configuration["target_role"]:
        raise InputError("Enter a job role without personal contact details.")
    blocked = {question_key(text) for text in excluded}
    prompt = practice_questions_prompt(configuration, context, list(excluded[-20:]), count, strategy=strategy)
    for attempt in range(2):
        try:
            result = validate_response(client.complete(prompt), PracticeQuestionResponse)
            if len(result.questions) != count:
                raise ResponseError(f"The AI returned the wrong number of questions. Retry for {count}.")
            keys = [question_key(item.question) for item in result.questions]
            if not all(keys) or len(set(keys)) != len(keys) or blocked.intersection(keys):
                raise ResponseError("The AI returned duplicate or unusable questions. Try another generation.")
            if any(item.difficulty != config.difficulty or (
                config.category != "Mixed" and item.category != config.category
            ) for item in result.questions):
                raise ResponseError("The AI returned questions outside your category or difficulty. Try again.")
        except ResponseError:
            if attempt:
                raise
            prompt = (
                "Regenerate a complete set. Check the exact count, category, difficulty, JSON fields "
                "and duplicate exclusions before responding.\n" + prompt
            )
        else:
            return [PracticeQuestion(id=uuid4().hex, **item.model_dump()) for item in result.questions]
    raise AssertionError("Question generation attempts exhausted")
