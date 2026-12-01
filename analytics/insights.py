"""Sample-aware findings and a deterministic preparation roadmap."""

from collections import defaultdict
from dataclasses import dataclass

from analytics.metrics import breakdown
from models.analytics import AnalyticsSession
from models.intelligence import CandidateContext, JobContext
from services.skill_normalizer import label_key, skill_key


@dataclass(frozen=True)
class InsightPolicy:
    minimum_sample: int = 2
    strength: float = 8
    improvement: float = 6


def findings(session: AnalyticsSession, profile: CandidateContext | None = None,
             job: JobContext | None = None, policy: InsightPolicy = InsightPolicy()) -> list[dict]:
    result = []
    job_topics = {skill_key(item.label): item.label for item in (job.required_skills if job else [])
                  if item.provenance == "documented"}

    def add(topic: str, kind: str, observation: str, count: int) -> None:
        result.append({"topic": topic, "kind": kind, "observation": observation, "evaluations": count,
                       "preliminary": count < policy.minimum_sample and kind not in {"Confirmed gap", "Unassessed"},
                       "job_required": skill_key(topic) in job_topics})

    scores = breakdown(session.questions, "topic")
    for topic in scores:
        score = topic["mean"]
        if score is not None and (score >= policy.strength or score < policy.improvement):
            add(topic["label"], "Strength" if score >= policy.strength else "Improvement area",
                f"Topic mean {score:.2f}/10", topic["evaluations"])
    details = defaultdict(set)
    originals = {}
    for row in session.questions:
        if not row.evaluation:
            continue
        evaluation = row.evaluation
        topic = row.question.topic
        for kind, values in (
            ("Demonstrated concept", evaluation.demonstrated_concepts),
            ("Knowledge gap", evaluation.missing_concepts), ("Factual correction", evaluation.factual_corrections),
            ("Strength", evaluation.strengths), ("Improvement area", evaluation.weaknesses),
        ):
            for value in values:
                key = (skill_key(topic), kind, label_key(value))
                details[key].add(row.number)
                originals.setdefault(key, (topic, value))
        if evaluation.assessment:
            for name, item in evaluation.assessment.dimensions.items():
                if item.score < policy.improvement or item.score >= policy.strength:
                    kind = "Improvement area" if item.score < policy.improvement else "Strength"
                    label = f"{row.question.category} · {name.replace('_', ' ')}"
                    key = (skill_key(topic), kind, label)
                    details[key].add(row.number)
                    originals.setdefault(key, (topic, label))
    for key, numbers in details.items():
        topic, observation = originals[key]
        add(topic, key[1], observation, len(numbers))

    assessed = {skill_key(item["label"]) for item in scores if item["evaluations"]}
    confirmed_gaps = {skill_key(label) for label in (profile.skills_not_held if profile else [])}
    for label in (profile.skills_not_held if profile else []):
        add(label, "Confirmed gap", "Candidate confirmed this skill is not held.", 0)
    skills = dict(job_topics)
    if profile:
        skills.update({skill_key(item.label): item.label for item in profile.technical_skills + profile.interpersonal_skills})
    for key, label in skills.items():
        if key not in assessed and key not in confirmed_gaps:
            add(label, "Unassessed", "No evaluated question on this skill in the selected session.", 0)
    return sorted(result, key=lambda item: (-item["evaluations"], not item["job_required"], item["topic"].casefold()))


def roadmap(session: AnalyticsSession, observations: list[dict]) -> list[dict]:
    by_topic = {}
    risks = {"Knowledge gap", "Factual correction", "Improvement area", "Confirmed gap", "Unassessed"}
    rank = {"High": 0, "Medium": 1, "Maintenance": 2}
    evidence_rank = {"Factual correction": 0, "Knowledge gap": 1, "Confirmed gap": 2,
                     "Improvement area": 3, "Unassessed": 4, "Demonstrated concept": 5, "Strength": 6}

    def priority_key(item):
        return (rank[item["priority"]], -item["evaluations"], not item["job_required"], evidence_rank[item["reason"]])
    activities = {
        "Technical": "Solve a focused exercise and explain your reasoning aloud.",
        "Behavioral": "Rehearse a relevant example and clarify the action and result when applicable.",
        "HR": "Practice a concise response with a specific supporting example.",
        "Situational": "Compare two realistic options and justify your decision.",
        "Project-based": "Explain an implementation decision, your contribution and how you evaluated the result.",
    }
    categories = {skill_key(row.question.topic): row.question.category for row in session.questions}
    for item in observations:
        topic, kind = item["topic"], item["kind"]
        if kind in risks:
            high = (kind != "Unassessed" and not item["preliminary"]) or (kind == "Confirmed gap" and item["job_required"])
            priority = "High" if high and (kind != "Confirmed gap" or item["job_required"]) else "Medium"
        else:
            priority = "Maintenance"
        recommendation = {
            "topic": topic, "priority": priority, "reason": kind, "evidence": item["observation"],
            "evaluations": item["evaluations"], "preliminary": item["preliminary"],
            "job_required": item["job_required"],
            "objective": (f"Explain and apply the missing concept: {item['observation']}" if kind == "Knowledge gap"
                          else f"Review and correct this point: {item['observation']}" if kind == "Factual correction"
                          else f"Explain the key concepts and reasoning for {topic}."),
            "activity": activities.get(categories.get(skill_key(topic)), "Complete a focused practice question on this skill."),
            "criterion": "Complete two focused questions, review the rubric and explain how you addressed the feedback.",
        }
        key = skill_key(topic)
        previous = by_topic.get(key)
        if previous is None or priority_key(recommendation) < priority_key(previous):
            by_topic[key] = recommendation
    return sorted(by_topic.values(), key=lambda item: (*priority_key(item), item["topic"].casefold()))[:12]
