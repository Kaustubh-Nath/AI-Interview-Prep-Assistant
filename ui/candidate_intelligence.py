"""Session-only manual candidate profiles and optional job analysis."""

from collections.abc import Callable
from hashlib import sha256
from datetime import datetime, timezone

import streamlit as st
from pydantic import ValidationError

from config.settings import Settings
from database.engine import StorageError
from ui.account import binding
from config.skill_catalog import SKILL_CATALOG
from core.exceptions import InputError, InterviewError
from core.llm_client import GroqClient
from core.text import normalize_text, redact_contacts
from models.intelligence import (
    CandidateContext, EXPERIENCE_LEVELS, MatchResult, SkillRequirement, SourceClaim,
)
from services.job_analyzer import analyze_job
from services.skill_matcher import match_candidate
from services.skill_normalizer import normalize_skills, skill_key
from services.skill_selection import (
    ALL_CATEGORIES, MAX_CUSTOM_CHARS, MAX_SELECTED_SKILLS, PEOPLE_CATEGORY, ROLE_SUGGESTIONS,
    merge_selection, parse_custom_skills, role_suggestions, search_catalog,
)

_PREFIX = "ci_"
_NOTICE = (
    "Analysis sends the submitted job description to Groq. Common contact details are removed before "
    "sending. Review the text and remove confidential information first."
)
_PROFILE_KEYS = (
    "ci_role", "ci_level", "ci_skills", "ci_people_skills", "ci_company", "ci_topics",
    "ci_skill_category", "ci_skill_query", "ci_skill_custom", "ci_skill_kind",
    "ci_achievements", "ci_absent", "ci_unknown", "ci_experience_scope", "ci_months",
    "ci_job_text", "ci_job_consent",
)
_BACKGROUND = (
    ("employment", "Employment and internships", "Role", (("organization", "Organization"), ("period", "Period"))),
    ("education", "Education and qualifications", "Qualification", (("institution", "Institution"), ("period", "Period"))),
    ("projects", "Projects", "Project", (("technologies", "Technologies (comma-separated)"),)),
    ("certifications", "Certifications", "Certification", (("issuer", "Issuer"), ("year", "Year"))),
)


def preserve_candidate_inputs() -> None:
    """Keep editor widgets available when users switch workspaces."""
    for key in list(st.session_state):
        if key in _PROFILE_KEYS or key.startswith("ci_entry_"):
            st.session_state[key] = st.session_state[key]


def _invalidate_match() -> None:
    st.session_state.pop("ci_match", None)


def _invalidate_job() -> None:
    for key in ("ci_job", "ci_job_digest", "ci_match", "ci_saved_job_id", "ci_match_stale", "ci_analysis_at"):
        st.session_state.pop(key, None)


def _clear() -> None:
    for key in list(st.session_state):
        if key.startswith(_PREFIX):
            del st.session_state[key]


def _lines(text: str) -> list[str]:
    return list(dict.fromkeys(line for line in normalize_text(text).splitlines() if line))


def _add_row(section: str) -> None:
    key = f"ci_rows_{section}"
    number = st.session_state.get("ci_next_entry_id", 0)
    st.session_state[key] = [*st.session_state.get(key, []), number]
    st.session_state["ci_next_entry_id"] = number + 1


def _remove_row(section: str, number: int) -> None:
    key = f"ci_rows_{section}"
    st.session_state[key] = [row for row in st.session_state[key] if row != number]
    for field in list(st.session_state):
        if field.startswith(f"ci_entry_{section}_{number}_"):
            del st.session_state[field]


def _background_entries(
    section: str, title: str, item_label: str, metadata: tuple[tuple[str, str], ...],
) -> list[dict]:
    st.markdown(f"**{title}**")
    rows = []
    for number in st.session_state.get(f"ci_rows_{section}", []):
        prefix = f"ci_entry_{section}_{number}_"
        fields = (("label", item_label), *metadata)
        columns = st.columns(len(fields) + 1)
        row = {
            name: normalize_text(column.text_input(label, key=prefix + name, max_chars=240))
            for column, (name, label) in zip(columns[:-1], fields, strict=True)
        }
        columns[-1].button(
            "Remove", key=f"ci_remove_{section}_{number}", on_click=_remove_row, args=(section, number),
        )
        if any(row.values()):
            if "technologies" in row:
                row["technologies"] = [item.strip() for item in row["technologies"].split(",") if item.strip()]
            rows.append({name: value for name, value in row.items() if value or name == "label"})
    st.button(f"Add {item_label.lower()}", key=f"ci_add_{section}", on_click=_add_row, args=(section,))
    return rows


def _save_skill_selection(technical: list[str], interpersonal: list[str]) -> None:
    st.session_state["ci_skills"] = technical
    st.session_state["ci_people_skills"] = interpersonal
    st.session_state["ci_skill_previous"] = (technical, interpersonal)


def _selection_changed() -> None:
    try:
        selection = merge_selection(
            st.session_state.get("ci_skills", []), st.session_state.get("ci_people_skills", []),
            (), interpersonal_default=False,
        )
    except InputError as error:
        selection = st.session_state.get("ci_skill_previous", ([], []))
        st.session_state["ci_skill_error"] = str(error)
    _save_skill_selection(*selection)


def _add_custom_skills() -> None:
    try:
        additions = parse_custom_skills(st.session_state.get("ci_skill_custom", ""))
        selection = merge_selection(
            st.session_state.get("ci_skills", []), st.session_state.get("ci_people_skills", []), additions,
            interpersonal_default=st.session_state.get("ci_skill_kind") == PEOPLE_CATEGORY,
        )
    except InputError as error:
        st.session_state["ci_skill_error"] = str(error)
    else:
        _save_skill_selection(*selection)
        st.session_state["ci_skill_custom"] = ""


def _clear_skills() -> None:
    if st.session_state.get("ci_skill_clear_confirm"):
        _save_skill_selection([], [])
        st.session_state["ci_skill_clear_confirm"] = False


def _skill_picker(role: str) -> tuple[list[str], list[str]]:
    st.markdown("**Skills**")
    if role_suggestions(role):
        st.caption("Choose Role suggestions to see skills for your target role. Select any that apply.")
    category_col, search_col = st.columns(2)
    category = category_col.selectbox(
        "Skill category", (ALL_CATEGORIES, ROLE_SUGGESTIONS, *SKILL_CATALOG), key="ci_skill_category",
    )
    query = search_col.text_input("Search skill catalog", key="ci_skill_query", max_chars=120)
    suggested, people_suggested = search_catalog(category, query, role)
    if category == ROLE_SUGGESTIONS and not role_suggestions(role):
        st.caption("There are no suggestions for this role. Browse all categories or enter your own skills.")
    elif query and not (suggested or people_suggested):
        st.caption("No catalog skills match your search. You can add a custom skill below.")

    skills = st.multiselect(
        "Technical and domain skills", list(dict.fromkeys([*st.session_state.get("ci_skills", []), *suggested])),
        accept_new_options=True, key="ci_skills", on_change=_selection_changed, max_selections=MAX_SELECTED_SKILLS,
    )
    interpersonal = st.multiselect(
        "Interpersonal skills", list(dict.fromkeys([*st.session_state.get("ci_people_skills", []), *people_suggested])),
        accept_new_options=True, key="ci_people_skills", on_change=_selection_changed, max_selections=MAX_SELECTED_SKILLS,
    )
    st.caption(f"{len(skills) + len(interpersonal)} selected · {len(skills)} technical/domain · {len(interpersonal)} interpersonal")
    if skills or interpersonal:
        clear_col, button_col = st.columns(2)
        confirmed = clear_col.checkbox("Confirm clearing all selected skills", key="ci_skill_clear_confirm")
        button_col.button("Clear all skills", on_click=_clear_skills, disabled=not confirmed)
    st.text_area(
        "Custom skills", key="ci_skill_custom", max_chars=MAX_CUSTOM_CHARS,
        placeholder="Enter a skill, or paste multiple skills separated by commas or new lines.",
    )
    kind_col, add_col = st.columns(2)
    kind_col.selectbox("Custom skill type", ("Technical and domain skills", PEOPLE_CATEGORY), key="ci_skill_kind")
    add_col.button("Add Skill", on_click=_add_custom_skills)
    if message := st.session_state.pop("ci_skill_error", None):
        st.error(message)
    return skills, interpersonal


def _profile() -> None:
    st.subheader("Candidate profile")
    st.caption("Confirm your self-reported details before matching. A job description is optional.")
    active = binding()
    prior = st.session_state.get("ci_profile")
    if active:
        if st.session_state.get("account_profile_revision") != st.session_state.get("account_observed_revision"):
            st.warning("A newer profile is saved. Reload before applying changes to your draft.")
        if st.button("Reload saved profile"):
            st.session_state["account_reload_profile"] = True
            st.rerun()
        if prior:
            delete_confirm = st.checkbox("Confirm deleting saved profile", key="ci_confirm_profile_delete")
            if st.button("Delete saved profile", disabled=not delete_confirm):
                active.call(active.store.delete_profile, st.session_state.get("account_profile_revision"))
                st.session_state["account_reload_profile"] = True
                st.rerun()
    role_col, level_col = st.columns(2)
    role = role_col.text_input("Target job role", key="ci_role", max_chars=240)
    level = level_col.selectbox("Experience level", EXPERIENCE_LEVELS, index=None, key="ci_level")
    skills, interpersonal = _skill_picker(role)
    with st.expander("Optional background and preferences"):
        target_company = st.text_input("Target company", key="ci_company", max_chars=240)
        topics = st.text_area("Preferred interview topics", key="ci_topics", max_chars=3000, help="One per line.")
        background = {section: _background_entries(section, title, label, metadata)
                      for section, title, label, metadata in _BACKGROUND}
        achievements = st.text_area("Relevant achievements", key="ci_achievements", max_chars=6000, help="One per line.")
        absent = st.text_area("Skills I confirm I do not hold", key="ci_absent", max_chars=3000, help="One per line.")
        unknowns = st.text_area("Unknown or missing information", key="ci_unknown", max_chars=3000, help="One per line.")
        scope_col, months_col = st.columns(2)
        scope = scope_col.text_input(
            "Scope of relevant experience", key="ci_experience_scope", max_chars=240,
            help="Use the scope named in the job requirements to compare your experience.",
        )
        months = months_col.number_input(
            "Confirmed months in this scope", min_value=0, max_value=960, value=None, step=1, key="ci_months",
        )
    if st.button("Save and confirm profile", type="primary"):
        try:
            profile = CandidateContext.model_validate({
                "target_role": role, "experience_level": level, "target_company": target_company.strip() or None,
                "technical_skills": [{"label": name} for name in skills],
                "interpersonal_skills": [{"label": name} for name in interpersonal],
                "achievements": [{"label": name} for name in _lines(achievements)],
                "preferred_interview_topics": _lines(topics), "unknowns": _lines(unknowns),
                "skills_not_held": _lines(absent), "experience_scope": scope.strip() or None,
                "relevant_experience_months": months, **background,
            })
            if active and (profile != prior or st.session_state.get("account_profile_revision") != st.session_state.get("account_observed_revision")):
                revision = active.call(active.store.save_profile, profile, st.session_state.get("account_profile_revision"))
                st.session_state["account_profile_revision"] = revision
                st.session_state["account_observed_revision"] = revision
        except StorageError as error:
            st.error(str(error))
        except ValidationError as error:
            codes = {issue["type"] for issue in error.errors(include_input=False)}
            if "conflicting_skills" in codes:
                st.error("Remove any skill listed both as held and as a confirmed gap.")
            else:
                st.error("Enter a target role, select an experience level and add at least one technical or domain skill. "
                         "Complete the main field in each background entry and keep individual items within 240 characters.")
        else:
            if profile != prior:
                _invalidate_match()
            st.session_state["ci_profile"] = profile
            st.success("Candidate profile confirmed.")
    elif prior:
        st.caption("The confirmed profile is available for matching. Save again to apply edits.")
    st.caption("Use Interview Practice in the sidebar whenever you are ready.")


def _claims(label: str, items: list[SourceClaim]) -> None:
    if not items:
        return
    with st.expander(label):
        for item in items:
            detail = item.provenance
            if isinstance(item, SkillRequirement):
                canonical = normalize_skills([item.label])[skill_key(item.label)].canonical
                detail += f", {item.kind}, normalized as {canonical}"
            st.text(f"{item.label} ({detail})")
            st.text(item.quote)


def _redacted(text: str, limit: int) -> str:
    if len(text) > limit:
        raise InputError(f"Limit the text to {limit:,} characters.")
    safe = redact_contacts(text)
    if not any(char.isalnum() for char in safe):
        raise InputError("Enter readable text that includes relevant qualifications or requirements.")
    return safe


def _render_match(result: MatchResult) -> None:
    def pct(score: float | None) -> str:
        return "Unavailable" if score is None else f"{score:.1f}%"

    c1, c2 = st.columns(2)
    c1.metric(f"Compatibility ({result.status})", pct(result.compatibility))
    c2.metric("Assessment coverage", pct(result.evidence_coverage))
    st.caption("Compatibility compares confirmed self-reported information with assessed job criteria for interview preparation. It is not a hiring probability.")
    for name, coverage in (("Required", result.required_coverage), ("Preferred", result.preferred_coverage)):
        st.text(f"{name} skills: {coverage.matched}/{coverage.listed} matched, {coverage.evidenced} assessed")
    st.table([
        {"Component": item.name, "Weight": f"{item.weight:.0%}",
         "Assessed": f"{item.evidenced}/{item.applicable}", "Score": pct(item.score)}
        for item in result.components
    ])
    for title, values in (
        ("Matched skills", result.matched_skills),
        ("Skills not reported", result.skills_not_evidenced),
        ("Candidate-confirmed skill gaps", result.confirmed_skill_gaps),
        ("Unknown or excluded qualifications", result.unknown_qualifications),
    ):
        st.subheader(title)
        st.text("\n".join(values) or "None reported")
    st.subheader("Recommended interview focus")
    for item in result.focus:
        st.text(f"{item.priority.title()} · {item.topic}\n{item.reason}")


def _saved_jobs(active) -> None:
    with st.expander("Saved job analyses"):
        page = st.number_input("Saved job page", min_value=1, max_value=10000, value=1)
        rows = active.call(active.store.jobs, offset=(page - 1) * 20, limit=20)
        if not rows:
            st.caption("No saved jobs on this page.")
            return
        labels = {row["id"]: f'{row["role"] or "Job analysis"} · {row["company"] or "Company unspecified"} · '
                             f'{row["analyzed_at"]:%Y-%m-%d %H:%M UTC}' for row in rows}
        record_id = st.selectbox("Saved job", tuple(labels), format_func=labels.__getitem__)
        if st.button("Load saved job analysis"):
            record = active.call(active.store.job, record_id)
            st.session_state.update({
                "ci_saved_job_id": record_id, "ci_job_text": record["description"],
                "ci_job": record["analysis"], "ci_match": record["match"], "ci_match_stale": record["stale"],
                "ci_analysis_at": record["analyzed_at"], "ci_job_consent": False,
                "ci_job_digest": sha256(_redacted(record["description"], 20_000).encode()).digest(),
            })
        confirm = st.checkbox("Confirm deleting saved job analysis", key=f"ci_job_delete_{record_id}")
        if st.button("Delete saved job analysis", disabled=not confirm):
            active.call(active.store.delete_job, record_id)
            if st.session_state.get("ci_saved_job_id") == record_id:
                _invalidate_job()
                st.session_state.pop("ci_job_text", None)
            st.rerun()


def _job(settings: Callable[[], Settings]) -> None:
    st.subheader("Job analysis")
    active = binding()
    if active:
        _saved_jobs(active)
    st.info(_NOTICE)
    text = st.text_area(
        "Job description", key="ci_job_text", max_chars=20_000, on_change=_invalidate_job,
    )
    consent = st.checkbox("I agree to send the reviewed job description to Groq.", key="ci_job_consent")
    if st.button("Analyze job description", disabled=not consent):
        try:
            safe = _redacted(text, 20_000)
            digest = sha256(safe.encode()).digest()
            if digest != st.session_state.get("ci_job_digest"):
                with st.spinner("Analyzing requirements…"), GroqClient(settings()) as client:
                    st.session_state["ci_job"] = analyze_job(client, safe)
                st.session_state["ci_job_digest"] = digest
                st.session_state["ci_analysis_at"] = datetime.now(timezone.utc)
                _invalidate_match()
            else:
                st.info("This job description is already analyzed.")
        except InterviewError as error:
            st.error(str(error))
    job = st.session_state.get("ci_job")
    if not job:
        return
    if active and not st.session_state.get("ci_saved_job_id"):
        st.caption("Saving stores the pasted description and analysis in your account.")
        if st.button("Save job analysis"):
            st.session_state["ci_saved_job_id"] = active.call(active.store.save_job, text, job, analyzed_at=st.session_state.get("ci_analysis_at"))
            st.rerun()
    if st.session_state.get("ci_match_stale"):
        st.warning("Saved compatibility is stale. Recalculate using your confirmed profile.")
    for label, item in (("Title", job.title), ("Company", job.company), ("Seniority", job.seniority)):
        st.text(f"{label}: {item.label if item else 'Unknown'}")
        if item:
            _claims(label + " evidence", [item])
    for label, items in (
        ("Required skills", job.required_skills), ("Preferred skills", job.preferred_skills),
        ("Responsibilities", job.responsibilities), ("Minimum experience", job.experience),
        ("Education and qualifications", job.education), ("Project expectations", job.project_expectations),
        ("Likely interview topics", job.interview_topics),
    ):
        _claims(label, items)
    for item in job.experience:
        duration = "unconfirmed minimum" if item.minimum_months is None else f"{item.minimum_months} months"
        st.text(f"Experience scope: {item.label} ({duration})")
    for item in job.unknowns:
        st.text(f"Unknown: {item}")

    profile = st.session_state.get("ci_profile")
    if not profile:
        st.info("Save and confirm a candidate profile before matching.")
        return
    if st.button("Calculate compatibility"):
        record_id = st.session_state.get("ci_saved_job_id")
        st.session_state["ci_match"] = (active.call(active.store.update_job_match, record_id)
                                         if active and record_id else match_candidate(profile, job))
        st.session_state["ci_match_stale"] = False
    if result := st.session_state.get("ci_match"):
        _render_match(result)


def render_candidate_intelligence(settings: Callable[[], Settings]) -> None:
    st.header("Candidate intelligence")
    st.button("Clear candidate and job session", on_click=_clear)
    st.caption("Clearing removes temporary data. Delete saved records separately from your account." if binding()
               else "Clearing removes this session’s data. It does not delete information previously processed by Groq.")
    profile_tab, job_tab = st.tabs(["Candidate Profile", "Job Analysis"])
    with profile_tab:
        _profile()
    with job_tab:
        _job(settings)
