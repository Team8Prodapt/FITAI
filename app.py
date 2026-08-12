"""FitMind AI - Streamlit dashboard.

Minimal glue layer wiring the AI coach (core.ai_coach) to the database
(database.crud). No real authentication yet - core/security.py (password
hashing, JWT/session handling) is still in progress, so usernames are
plain and a placeholder hash is stored. Swap in core.security once
available.
"""

import hashlib

import streamlit as st

from core import (
    AICoachError,
    AIGenerationError,
    AIRateLimitError,
    AIValidationError,
    generate_fitness_plan,
)
from database.crud import (
    add_goal,
    add_injury,
    add_resource,
    create_user,
    fetch_user,
    save_plan,
)

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _placeholder_password_hash(username: str) -> str:
    """Temporary stand-in until core/security.py provides real password hashing."""
    return hashlib.sha256(username.encode("utf-8")).hexdigest()


def _get_or_create_user(username: str, fitness_level: str, minutes_per_session: int) -> int:
    existing = fetch_user(username)
    if existing:
        return existing[0]  # id is first column
    return create_user(
        username=username,
        password_hash=_placeholder_password_hash(username),
        fitness_level=fitness_level,
        minutes_per_day=minutes_per_session,
    )


st.set_page_config(page_title="FitMind AI", page_icon="🏋️")
st.title("FitMind AI — Personal Fitness Coach")

with st.form("profile_form"):
    username = st.text_input("Username")
    fitness_level = st.selectbox("Fitness Level", ["Beginner", "Intermediate", "Advanced"])
    minutes_per_session = st.number_input("Minutes per session", min_value=10, max_value=180, value=45, step=5)
    goals = st.text_area("Goals (comma-separated)", "Improve overall fitness")
    injuries = st.text_area("Injuries / limitations (comma-separated, leave blank if none)", "")
    resources = st.text_area("Available equipment (comma-separated)", "Bodyweight")
    availability = st.multiselect("Available days", DAYS, default=["Monday", "Wednesday", "Friday"])
    submitted = st.form_submit_button("Generate Plan")

if submitted:
    if not username.strip():
        st.error("Username is required.")
    elif not availability:
        st.error("Select at least one available day.")
    else:
        goals_list = [g.strip() for g in goals.split(",") if g.strip()]
        injuries_list = [i.strip() for i in injuries.split(",") if i.strip()] or ["None reported"]
        resources_list = [r.strip() for r in resources.split(",") if r.strip()]

        safe_profile = {
            "fitness_level": fitness_level,
            "minutes_per_session": int(minutes_per_session),
            "goals": goals_list,
            "injuries": injuries_list,
            "resources": resources_list,
            "availability": availability,
        }

        try:
            with st.spinner("Generating your plan..."):
                plan = generate_fitness_plan(api_key="", safe_profile=safe_profile)

            user_id = _get_or_create_user(username.strip(), fitness_level, int(minutes_per_session))

            for goal in goals_list:
                add_goal(user_id, goal)
            for injury in injuries_list:
                if injury != "None reported":
                    add_injury(user_id, injury)
            for resource in resources_list:
                add_resource(user_id, resource)

            save_plan(user_id, plan)

            st.success(f"Plan generated and saved for '{username}'.")
            st.subheader(plan["week_goal"])
            st.info(plan["safety_note"])
            for session in plan["sessions"]:
                with st.expander(f"{session['day_of_week']} — {session['focus']} ({session['estimated_duration_minutes']} min)"):
                    for exercise in session["exercises"]:
                        st.markdown(
                            f"**{exercise['name']}** — {exercise['sets']} sets x {exercise['reps_or_duration']}\n\n"
                            f"_{exercise['notes']}_"
                        )

        except AIRateLimitError as e:
            st.error(f"AI service busy, please try again shortly: {e}")
        except AIValidationError as e:
            st.error(f"AI returned an invalid plan: {e}")
        except AIGenerationError as e:
            st.error(f"Plan generation failed: {e}")
        except AICoachError as e:
            st.error(f"AI coach error: {e}")
