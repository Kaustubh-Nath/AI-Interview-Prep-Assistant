"""Deterministic adaptive strategy for the mock interview."""

from collections import Counter
from dataclasses import dataclass

from core.text import redact_contacts
from models.mock_interview import Decision, InterviewState
from models.practice import CATEGORIES, DIFFICULTIES
from services.skill_normalizer import skill_key


@dataclass(frozen=True)
class Policy:
    foundational_max: int = 3
    follow_up_max: int = 6
    increase_above: int = 8
    coverage_min: int = 7
    max_follow_ups: int = 2


def select_question(state: InterviewState, policy: Policy = Policy()) -> Decision:
    """Choose the next policy action from rubric outcomes and coverage."""
    turns = state.turns
    current = state.current
    category = state.config.category
    if category == "Mixed":
        category_counts = Counter(turn.question.category for turn in turns)
        category = min(CATEGORIES[:-1], key=category_counts.__getitem__)
    topic_counts = Counter(skill_key(turn.question.topic) for turn in turns)
    demonstrated = {
        skill_key(turn.question.topic) for turn in turns
        if turn.evaluation and turn.evaluation.score >= policy.coverage_min and turn.evaluation.demonstrated_concepts
    }
    topic = min(state.topics, key=lambda item: (skill_key(item) in demonstrated, topic_counts[skill_key(item)]))
    difficulty = state.difficulty
    default = dict(topic=topic, category=category, difficulty=difficulty)
    if state.remaining <= 0:
        return Decision(action="complete", reason="Question budget exhausted.", **default)
    if not current:
        return Decision(action="initial", reason="Start with the selected difficulty and first topic.", **default)
    feedback = current.evaluation
    if feedback is None:
        return Decision(action="change_topic", reason="No evaluated answer; rotate coverage.", **default)
    index = DIFFICULTIES.index(difficulty)
    if feedback.score <= policy.foundational_max:
        last_action = state.decisions[-1].action if state.decisions else None
        if (last_action in {"reduce", "foundational"} and index == 0
                and (category != current.question.category or skill_key(topic) != skill_key(current.question.topic))):
            return Decision(action="change_topic", reason="Keep Beginner and broaden coverage after a foundation question.", **default)
        return Decision(
            action="reduce" if index else "foundational", topic=current.question.topic,
            category=current.question.category, difficulty=DIFFICULTIES[max(0, index - 1)],
            reason="Assess foundations after a low practice score.",
        )
    if feedback.score <= policy.follow_up_max and state.follow_up_count < policy.max_follow_ups:
        focus = next(
            (" ".join(redact_contacts(item).split())[:240] for item in feedback.missing_concepts
             if redact_contacts(item)), None,
        )
        if focus:
            return Decision(
                action="follow_up", topic=current.question.topic, category=current.question.category,
                difficulty=difficulty, focus=focus, reason="Probe a missing concept within the follow-up limit.",
            )
    if feedback.score > policy.increase_above and index < len(DIFFICULTIES) - 1:
        return Decision(action="increase", topic=topic, category=category, difficulty=DIFFICULTIES[index + 1],
                        reason="Raise difficulty after a strong evaluated answer.")
    if skill_key(topic) != skill_key(current.question.topic) or category != current.question.category:
        return Decision(action="change_topic", reason="Broaden topic or category coverage.", **default)
    return Decision(action="maintain", reason="Keep the current difficulty and ask a distinct question.", **default)
