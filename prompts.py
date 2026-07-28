def interview_prompt(role, experience, interview_type, difficulty):

    return f"""
You are a Senior Technical Interviewer with over 15 years of interviewing experience at Google, Microsoft, and Amazon.

Generate EXACTLY 3 interview questions.

Role: {role}
Experience: {experience}
Interview Type: {interview_type}
Difficulty: {difficulty}

Return ONLY valid JSON.

Each object MUST contain:

[
  {{
    "question": "",

    "why": "Write 2-3 sentences explaining why interviewers ask this question and what skills they are evaluating.",

    "ideal_answer": "Write a detailed interview-quality answer between 80 and 100 words. Explain the concept clearly, include one practical example where appropriate, and mention one best practice.",

    "tip": "Provide exactly 2 practical interview tips and 1 common mistake candidates should avoid."
  }}
]

IMPORTANT:
- Return ONLY valid JSON.
- Do NOT use Markdown.
- Do NOT use code fences.
- Do NOT include any text before or after the JSON.
"""
def evaluate_prompt(question, answer):

    return f"""
You are an expert technical interviewer.

Evaluate the candidate's answer.

Interview Question:
{question}

Candidate Answer:
{answer}

Return ONLY valid JSON.

Use this exact format:

{{
  "score": 8,
  "technical_accuracy": "...",
  "communication": "...",
  "confidence": "...",
  "strengths": "...",
  "weaknesses": "...",
  "improved_answer": "..."
}}

Do NOT return markdown.

Do NOT wrap the response in ```.

Return ONLY JSON.
"""