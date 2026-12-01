import json
from unittest.mock import Mock

from core.llm_client import GroqClient
from services.question_generator import generate_questions


def test_question_service_preserves_prompt_and_returns_objects(question_payload):
    client = Mock(spec=GroqClient)
    client.complete.return_value = json.dumps(question_payload)
    result = generate_questions(client, "Engineer", "Fresher", "Technical", "Easy")
    prompt = client.complete.call_args.args[0]
    assert "EXACTLY 3" in prompt
    assert json.loads(prompt.split("Input data JSON:\n")[1].splitlines()[0]) == {
        "role": "Engineer", "experience": "Fresher", "interview_type": "Technical",
        "difficulty": "Easy",
    }
    assert result.root[2].question == "Question 3?"
