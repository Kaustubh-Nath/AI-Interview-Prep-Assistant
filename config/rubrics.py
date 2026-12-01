"""Versioned, configurable scoring weights for concrete interview categories."""

RUBRIC_VERSION = "v1"
RUBRICS: dict[str, dict[str, int]] = {
    "Technical": {"technical_accuracy": 35, "relevance": 20, "depth_of_knowledge": 20, "clarity": 15, "completeness": 10},
    "Behavioral": {"situation_and_task": 20, "action": 30, "result": 25, "relevance": 15, "clarity": 10},
    "HR": {"relevance": 25, "specificity_and_examples": 25, "clarity": 20, "professional_judgment": 20, "completeness": 10},
    "Situational": {"problem_understanding": 20, "decision_making": 30, "reasoning": 25, "feasibility": 15, "clarity": 10},
    "Project-based": {"technical_understanding": 25, "individual_contribution": 25, "implementation_reasoning": 20,
                      "results_and_evaluation": 20, "clarity": 10},
}


def validate_weights(weights: dict[str, int]) -> None:
    if not weights or any(type(weight) is not int or weight <= 0 for weight in weights.values()) or sum(weights.values()) != 100:
        raise ValueError("Rubric weights must be positive integers totaling 100 percent")


RUBRIC_VERSIONS = {RUBRIC_VERSION: RUBRICS}


for _weights in RUBRICS.values():
    validate_weights(_weights)
