"""Streamlit adapter for opt-in local accounts and saved preferences."""

from dataclasses import dataclass, field
import json

import streamlit as st
from pydantic import ValidationError

from auth.service import AuthenticationError, LocalAuthentication
from database.engine import Database, NotFound, StorageError, configured_values, database_url
from models.intelligence import CandidateContext, EXPERIENCE_LEVELS
from models.persistence import UserPreferences
from models.practice import CATEGORIES, DIFFICULTIES
from services.persistence_service import Persistence


@dataclass(frozen=True)
class Binding:
    store: Persistence
    token: str = field(repr=False)

    def call(self, operation, *args, **kwargs):
        return operation(self.token, *args, **kwargs)


def binding() -> Binding | None:
    return st.session_state.get("account_binding")


@st.cache_resource(show_spinner=False)
def _store(raw_url: str | None) -> Persistence:
    database = Database(database_url(raw_url))
    try:
        database.check_schema()
    except StorageError:
        database.engine.dispose()
        raise
    return Persistence(LocalAuthentication(database))


def _sign_out(active: Binding) -> None:
    failure = None
    try:
        active.store.auth.logout(active.token)
    except StorageError as error:
        failure = str(error)
    st.session_state.clear()
    if failure:
        st.session_state["account_notice"] = "Local state was cleared. Server-side revocation could not be confirmed."
    st.rerun()


def _sign_in(store: Persistence) -> None:
    st.header("Local development account")
    if notice := st.session_state.pop("account_notice", None):
        st.warning(notice)
    st.caption("Use this password-based setup on a private development instance.")
    login, register = st.tabs(["Sign in", "Register"])
    for panel, action in ((login, "Sign in"), (register, "Register")):
        with panel, st.form("account_" + action, clear_on_submit=True):
            email = st.text_input("Email", max_chars=254)
            password = st.text_input("Password", type="password", max_chars=512)
            if st.form_submit_button(action):
                try:
                    if action == "Register":
                        store.auth.register(email, password)
                        st.info("Registration processed. Sign in with your credentials.")
                    else:
                        token = store.auth.login(email, password)
                        st.session_state.clear()
                        st.session_state["account_binding"] = Binding(store, token)
                        st.rerun()
                except StorageError as error:
                    st.error(str(error))


def seed_profile(value: CandidateContext | None, revision: str | None) -> None:
    state = st.session_state
    for key in list(state):
        if key.startswith(("ci_entry_", "ci_rows_", "ci_skill_")) or key in {
            "ci_next_entry_id", "ci_profile", "ci_role", "ci_level", "ci_company", "ci_topics",
            "ci_skills", "ci_people_skills", "ci_achievements", "ci_absent", "ci_unknown",
            "ci_experience_scope", "ci_months", "ci_match",
        }:
            del state[key]
    state["account_profile_revision"] = revision
    state["account_observed_revision"] = revision
    state["account_profile_loaded"] = True
    if value is None:
        return
    state.update({
        "ci_profile": value, "ci_role": value.target_role, "ci_level": value.experience_level,
        "ci_company": value.target_company or "", "ci_topics": "\n".join(value.preferred_interview_topics),
        "ci_skills": [skill.label for skill in value.technical_skills],
        "ci_people_skills": [skill.label for skill in value.interpersonal_skills],
        "ci_achievements": "\n".join(item.label for item in value.achievements),
        "ci_absent": "\n".join(value.skills_not_held), "ci_unknown": "\n".join(value.unknowns),
        "ci_experience_scope": value.experience_scope or "", "ci_months": value.relevant_experience_months,
    })
    state["ci_skill_previous"] = (state["ci_skills"], state["ci_people_skills"])
    number = 0
    for kind in ("education", "employment", "projects", "certifications"):
        rows = []
        for item in getattr(value, kind):
            rows.append(number)
            values = item.model_dump(exclude={"provenance"})
            for key, field in values.items():
                state[f"ci_entry_{kind}_{number}_{key}"] = ", ".join(field) if isinstance(field, list) else (field or "")
            number += 1
        state[f"ci_rows_{kind}"] = rows
    state["ci_next_entry_id"] = number


def prepare_account(secrets=None) -> None:
    """Validate the identity before exposing any authenticated workspace."""
    values = configured_values(secrets)
    mode = values.get("APP_AUTH_MODE", "guest")
    active = binding()
    if mode == "guest":
        if active:
            _sign_out(active)
        return
    if mode != "local":
        st.error("Set APP_AUTH_MODE to guest or local.")
        st.stop()
    try:
        store = _store(values.get("DATABASE_URL"))
        if active is not None and active.store is not store:
            _sign_out(active)
        if active is not None:
            identity = store.auth.identity(active.token)
            profile, revision = active.call(store.profile)
            if st.session_state.pop("account_reload_profile", False) or not st.session_state.get(
                "account_profile_loaded", False,
            ) or (profile is not None and "ci_profile" not in st.session_state):
                seed_profile(profile, revision)
            elif revision != st.session_state.get("account_observed_revision"):
                st.session_state.pop("ci_match", None)
                st.session_state["ci_profile"] = profile
                st.session_state["account_observed_revision"] = revision
            if job_id := st.session_state.get("ci_saved_job_id"):
                try:
                    job = active.call(store.job, job_id)
                except NotFound:
                    for key in ("ci_saved_job_id", "ci_job", "ci_job_digest", "ci_match"):
                        st.session_state.pop(key, None)
                else:
                    st.session_state["ci_match"] = job["match"]
                    st.session_state["ci_match_stale"] = job["stale"]
            preferences, pref_revision = active.call(store.preferences)
            if pref_revision is not None:
                st.session_state["account_preferences"] = preferences
            else:
                st.session_state.pop("account_preferences", None)
            st.sidebar.caption(f"Signed in as {identity.email}")
            if st.sidebar.button("Sign out"):
                _sign_out(active)
            return
    except AuthenticationError as error:
        st.session_state.clear()
        st.session_state["account_notice"] = str(error)
        st.rerun()
    except StorageError as error:
        st.error(str(error))
        if active and st.button("Clear local sign-in"):
            _sign_out(active)
        st.stop()
    _sign_in(store)
    st.stop()


def render_account_settings(active: Binding) -> None:
    st.header("Account settings")
    values, revision = active.call(active.store.preferences)
    with st.form("preferences"):
        role = st.text_input("Default target role", value=values.target_role or "", max_chars=240)
        level = st.selectbox("Default experience", EXPERIENCE_LEVELS, index=EXPERIENCE_LEVELS.index(values.experience_level))
        category = st.selectbox("Default category", CATEGORIES, index=CATEGORIES.index(values.category))
        difficulty = st.selectbox("Default difficulty", DIFFICULTIES, index=DIFFICULTIES.index(values.difficulty))
        count = st.number_input("Default mock question count", 3, 15, values.question_count)
        mode = st.selectbox("Default mode", ["Coaching", "Simulation"], index=int(values.mode == "Simulation"))
        privacy = st.selectbox("Report privacy", ["Summary only", "Offer explicit appendix opt-in"],
                               index=int(values.report_privacy != "Summary only"))
        if st.form_submit_button("Save preferences"):
            try:
                preferences = UserPreferences(target_role=role.strip() or None, experience_level=level,
                                              category=category, difficulty=difficulty, question_count=count,
                                              mode=mode, report_privacy=privacy)
                # Use the revision rendered with the form, so a rerun cannot refresh a stale edit.
                active.call(active.store.save_preferences, preferences, st.session_state.get("account_pref_revision"))
            except (StorageError, ValidationError) as error:
                st.error(str(error) if isinstance(error, StorageError) else "Enter valid preferences.")
            else:
                st.session_state.pop("account_pref_revision", None)
                st.rerun()
    st.session_state.setdefault("account_pref_revision", revision)
    if st.button("Reload saved preferences"):
        st.session_state.pop("account_pref_revision", None)
        st.rerun()
    st.subheader("Personal data")
    st.caption("Feedback can contain excerpts even when the raw submitted answers are omitted.")
    answers = st.checkbox("Include raw submitted answers in my personal export")
    if st.button("Prepare personal data export"):
        st.session_state["account_export"] = answers
    prepared = st.session_state.get("account_export")
    if prepared is not None and prepared == answers:
        export = active.call(active.store.export_personal_data, include_answers=answers)
        st.download_button("Download personal data JSON", json.dumps(export, ensure_ascii=False, allow_nan=False),
                           "personal-data.json", "application/json", on_click="ignore")
    with st.form("account_delete", clear_on_submit=True):
        st.warning("Account deletion removes saved records and revokes all application sessions.")
        confirmed = st.checkbox("Confirm permanent account deletion")
        password = st.text_input("Re-enter password", type="password", max_chars=512)
        if st.form_submit_button("Delete account"):
            try:
                active.store.auth.delete_account(active.token, password, confirmed=confirmed)
            except StorageError as error:
                st.error(str(error))
            else:
                st.session_state.clear()
                st.session_state["account_notice"] = "Account and application records deleted."
                st.rerun()
