"""Search and merge candidate skill selections without external requests."""

from collections.abc import Iterable
import re

from config.skill_catalog import ROLE_SKILLS, SKILL_CATALOG
from core.exceptions import InputError
from core.text import normalize_text
from services.skill_normalizer import label_key, normalize_skills, skill_key

ALL_CATEGORIES = "All categories"
ROLE_SUGGESTIONS = "Role suggestions"
PEOPLE_CATEGORY = "Interpersonal Skills"
MAX_SELECTED_SKILLS = 100
MAX_CUSTOM_ITEMS = 40
MAX_CUSTOM_CHARS = 4_096
MAX_SKILL_CHARS = 240

_CATALOG_LABELS = {skill_key(label): label for labels in SKILL_CATALOG.values() for label in labels}
_PEOPLE_KEYS = {skill_key(label) for label in SKILL_CATALOG[PEOPLE_CATEGORY]}
_ROLE_KEYS = {label_key(role): skills for role, skills in ROLE_SKILLS.items()}


def role_suggestions(role: str) -> tuple[str, ...]:
    return _ROLE_KEYS.get(label_key(role), ())


def search_catalog(category: str, query: str, role: str = "") -> tuple[list[str], list[str]]:
    """Return matching catalog labels in technical/domain and interpersonal groups."""
    if category == ALL_CATEGORIES:
        candidates = _CATALOG_LABELS.values()
    elif category == ROLE_SUGGESTIONS:
        candidates = role_suggestions(role)
    else:
        candidates = SKILL_CATALOG.get(category, ())
    needle = label_key(query)
    technical, interpersonal = [], []
    for label in candidates:
        key = skill_key(label)
        if needle in label_key(label) or skill_key(needle) == key:
            (interpersonal if key in _PEOPLE_KEYS else technical).append(label)
    return technical, interpersonal


def parse_custom_skills(text: str) -> list[str]:
    if len(text) > MAX_CUSTOM_CHARS:
        raise InputError(f"Enter at most {MAX_CUSTOM_CHARS:,} characters at a time.")
    entries = [value.strip() for value in re.split(r"[,，\r\n]", text) if normalize_text(value)]
    if not entries:
        raise InputError("Enter at least one skill.")
    if len(entries) > MAX_CUSTOM_ITEMS:
        raise InputError(f"Add at most {MAX_CUSTOM_ITEMS} skills at a time.")
    return entries


def merge_selection(
    technical: Iterable[str], interpersonal: Iterable[str], additions: Iterable[str], *, interpersonal_default: bool,
) -> tuple[list[str], list[str]]:
    """Apply controlled aliases, avoid cross-group duplicates, and classify catalog skills."""
    selected = ({}, {})
    for values, default in ((technical, 0), (interpersonal, 1), (additions, int(interpersonal_default))):
        for item in normalize_skills(values).values():
            label = " ".join(normalize_text(item.canonical).split())
            key = skill_key(label)
            if len(label) > MAX_SKILL_CHARS:
                raise InputError(f"Keep each skill within {MAX_SKILL_CHARS} characters.")
            if key in selected[0] or key in selected[1]:
                continue
            group = int(key in _PEOPLE_KEYS) if key in _CATALOG_LABELS else default
            selected[group][key] = _CATALOG_LABELS.get(key, label)
    if sum(map(len, selected)) > MAX_SELECTED_SKILLS:
        raise InputError(f"Select at most {MAX_SELECTED_SKILLS} skills in total.")
    return list(selected[0].values()), list(selected[1].values())
