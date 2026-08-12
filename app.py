"""FitMind AI - Streamlit dashboard.

Glue layer wiring auth (core.security), the AI coach (core.ai_coach),
the deterministic validator (core.validator), and the database
(database.crud) together.
"""

import streamlit as st

from core.ai_coach import (
    AICoachError,
    AIGenerationError,
    AIRateLimitError,
    AIValidationError,
    generate_fitness_plan,
)
from core.security import hash_password, verify_password, redact_pii_from_dict
from core.validator import validate_plan, render_validation_report
from database.crud import (
    add_goal,
    add_injury,
    add_resource,
    create_user,
    fetch_user,
    save_plan,
)

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# user row columns: id, username, password_hash, fitness_level, minutes_per_day, current_plan, plan_updated_at
COL_ID, COL_USERNAME, COL_PW_HASH, COL_FITNESS_LEVEL, COL_MINUTES, COL_PLAN, COL_PLAN_UPDATED = range(7)


def render_plan(plan: dict) -> None:
    st.subheader(f"🎯 Goal: {plan['week_goal']}")
    st.info(f"💡 **Coach's Note:** {plan['safety_note']}")
    for session in plan["sessions"]:
        with st.expander(f"📅 {session['day_of_week']} — {session['focus']} ({session['estimated_duration_minutes']} min)"):
            for exercise in session["exercises"]:
                st.markdown(
                    f"**{exercise['name']}** — {exercise['sets']} sets x {exercise['reps_or_duration']}\n\n"
                    f"_{exercise['notes']}_"
                )
                st.divider()


st.set_page_config(page_title="FitMind AI", page_icon="🏋️", layout="wide")
st.title("FitMind AI — Personal Fitness Coach")

if "user" not in st.session_state:
    st.session_state.user = None

# ---------------------------------------------------------------------------
# Login / Sign up
# ---------------------------------------------------------------------------

if st.session_state.user is None:
    login_tab, signup_tab = st.tabs(["Log In", "Sign Up"])

    with login_tab:
        with st.form("login_form"):
            login_username = st.text_input("Username", key="login_username")
            login_password = st.text_input("Password", type="password", key="login_password")
            login_submitted = st.form_submit_button("Log In")

        if login_submitted:
            row = fetch_user(login_username.strip())
            if row is None:
                st.error("No account found with that username.")
            elif not verify_password(login_password, row[COL_PW_HASH]):
                st.error("Incorrect password.")
            else:
                st.session_state.user = {
                    "id": row[COL_ID],
                    "username": row[COL_USERNAME],
                    "fitness_level": row[COL_FITNESS_LEVEL],
                    "minutes_per_day": row[COL_MINUTES],
                }
                st.rerun()

    with signup_tab:
        with st.form("signup_form"):
            signup_username = st.text_input("Username", key="signup_username")
            signup_password = st.text_input("Password", type="password", key="signup_password")
            signup_fitness_level = st.selectbox("Fitness Level", ["Beginner", "Intermediate", "Advanced"])
            signup_minutes = st.number_input("Minutes per session", min_value=10, max_value=180, value=45, step=5)
            signup_submitted = st.form_submit_button("Create Account")

        if signup_submitted:
            if not signup_username.strip() or not signup_password:
                st.error("Username and password are required.")
            elif fetch_user(signup_username.strip()) is not None:
                st.error("That username is already taken.")
            else:
                user_id = create_user(
                    username=signup_username.strip(),
                    password_hash=hash_password(signup_password),
                    fitness_level=signup_fitness_level,
                    minutes_per_day=int(signup_minutes),
                )
                st.session_state.user = {
                    "id": user_id,
                    "username": signup_username.strip(),
                    "fitness_level": signup_fitness_level,
                    "minutes_per_day": int(signup_minutes),
                }
                st.rerun()

    st.stop()

# ---------------------------------------------------------------------------
# Logged in
# ---------------------------------------------------------------------------

user = st.session_state.user

with st.sidebar:
    st.write(f"Logged in as **{user['username']}**")
    if st.button("Log Out"):
        st.session_state.user = None
        st.rerun()

st.header(f"Welcome back, {user['username']}!")

current_row = fetch_user(user["username"])
current_plan = current_row[COL_PLAN]
plan_updated_at = current_row[COL_PLAN_UPDATED]

if current_plan:
    st.subheader("Your Current Plan")
    st.caption(f"Last updated: {plan_updated_at}")
    render_plan(current_plan)
    st.divider()
else:
    st.info("You don't have a saved plan yet. Fill out the form below to generate one.")

# ---------------------------------------------------------------------------
# Generate / regenerate plan
# ---------------------------------------------------------------------------

st.subheader("Generate a New Plan")

with st.form("profile_form"):
    fitness_level = st.selectbox(
        "Fitness Level", ["Beginner", "Intermediate", "Advanced"],
        index=["Beginner", "Intermediate", "Advanced"].index(user["fitness_level"])
        if user["fitness_level"] in ["Beginner", "Intermediate", "Advanced"] else 0,
    )
    minutes_per_session = st.number_input(
        "Minutes per session", min_value=10, max_value=180, value=int(user["minutes_per_day"]), step=5
    )
    goals = st.text_area("Goals (comma-separated)", "Improve overall fitness")
    injuries = st.text_area("Injuries / limitations (comma-separated, leave blank if none)", "")
    resources = st.text_area("Available equipment (comma-separated)", "Bodyweight")
    availability = st.multiselect("Available days", DAYS, default=["Monday", "Wednesday", "Friday"])
    submitted = st.form_submit_button("Generate Plan")

if submitted:
    if not availability:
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
            with st.spinner("Generating and validating your plan..."):
                safe_profile = redact_pii_from_dict(safe_profile)
                plan = generate_fitness_plan(api_key="", safe_profile=safe_profile)
                validation_report = validate_plan(safe_profile, plan)

            for goal in goals_list:
                add_goal(user["id"], goal)
            for injury in injuries_list:
                if injury != "None reported":
                    add_injury(user["id"], injury)
            for resource in resources_list:
                add_resource(user["id"], resource)

            save_plan(user["id"], plan)

            if validation_report["verdict"] == "FAIL":
                st.error("⚠️ Plan generated and saved, but the safety validator flagged critical issues.")
            else:
                st.success("Plan successfully generated and saved.")

            st.divider()
            render_validation_report(validation_report)
            st.divider()
            render_plan(plan)

        except AIRateLimitError as e:
            st.error(f"AI service busy, please try again shortly: {e}")
        except AIValidationError as e:
            st.error(f"AI returned an invalid plan format: {e}")
        except AIGenerationError as e:
            st.error(f"Plan generation failed: {e}")
        except AICoachError as e:
            st.error(f"AI coach error: {e}")
        except Exception as e:
            st.error(f"An unexpected error occurred: {e}")
