"""Deterministic aliases and stable deduplication for skills and labels."""

from collections.abc import Iterable
from dataclasses import dataclass

from core.text import normalize_text

_ALIAS_GROUPS = {
    "JavaScript": ("js", "javascript"),
    "PostgreSQL": ("postgres", "postgresql"),
    "Machine Learning": ("ml", "machine learning"),
    "scikit-learn": ("sklearn", "scikit-learn"),
    "Python": ("python",),
    "Java": ("java",),
    "SQL": ("sql",),
    "MySQL": ("mysql",),
    "Pandas": ("pandas",),
}
_ALIASES = {alias: canonical for canonical, aliases in _ALIAS_GROUPS.items() for alias in aliases}


@dataclass(frozen=True)
class NormalizedSkill:
    canonical: str
    originals: tuple[str, ...]


def label_key(label: str) -> str:
    return " ".join(normalize_text(label).casefold().split())


def skill_key(label: str) -> str:
    key = label_key(label)
    return _ALIASES.get(key, key).casefold()


def normalize_skills(labels: Iterable[str]) -> dict[str, NormalizedSkill]:
    """Preserve all distinct input labels while deduplicating by canonical key."""
    skills: dict[str, NormalizedSkill] = {}
    for original in labels:
        key = skill_key(original)
        if not key:
            continue
        old = skills.get(key)
        if old is None:
            skills[key] = NormalizedSkill(_ALIASES.get(label_key(original), original.strip()), (original,))
        elif original not in old.originals:
            skills[key] = NormalizedSkill(old.canonical, (*old.originals, original))
    return skills
