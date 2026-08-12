"""FitMind AI - Personal Fitness Coach Dashboard.

Integrates:
- Security & JWT Authentication (core.security)
- PII Redaction Privacy Middleware (core.security)
- AI Coach Generator & Adaptor (core.ai_coach)
- Deterministic Verification Auditor (core.validator)
- Database Persistence (database.crud)
"""

import os
import traceback
import streamlit as st

# --- CORE & SECURITY IMPORTS ---
from core.security import generate_jwt, verify_jwt, redact_pii_from_dict
from core.ai_coach import (
    generate_fitness_plan,
    adapt_fitness_plan,
    AICoachError,
    AIRateLimitError,
    AIValidationError,
    AIGenerationError,
)
from core.validator import validate_plan, render_validation_report

# --- DATABASE IMPORTS ---
from database.crud import (
    fetch_user,
    create_user,
    save_plan,
    add_goal,
    add_injury,
    add_resource,
)

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

st.set_page_config(page_title="FitMind AI — Personal Fitness Coach", page_icon="🏋️", layout="wide")
st.title("🦾 FitMind AI — Personal Fitness Coach")

# ============================================================================
# STEP 1: JWT AUTHENTICATION & LOGIN PAGE
# ============================================================================
if "token" not in st.session_state:
    st.subheader("🔑 Member Login")
    st.caption("Please log in with your username and password to access your personalized fitness dashboard.")
    
    with st.form("login_form"):
        user_input = st.text_input("Username", value="sagnik")
        password_input = st.text_input("Password", type="password")
        login_submitted = st.form_submit_button("Log In")
        
        if login_submitted:
            if not user_input.strip():
                st.error("Please enter a valid username.")
            elif password_input == "admin123":  # Default hackathon password
                try:
                    st.session_state["token"] = generate_jwt(user_input.strip())
                    st.success("Authenticated successfully!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Authentication error: {e}")
            else:
                st.error("Invalid password. (Hint: use 'admin123')")
    
    st.stop()

# Verify JWT token safely
token = st.session_state.get("token")
current_user = verify_jwt(token) if token else None
if not current_user:
    st.warning("Your session has expired or is invalid. Please log in again.")
    st.session_state.pop("token", None)
    st.stop()

# Sidebar: User session info & Log Out
with st.sidebar:
    st.success(f"👤 Logged in as: **{current_user}**")
    if st.button("Log Out"):
        st.session_state.clear()
        st.rerun()
    st.divider()
    api_key_input = st.text_input("Gemini API Key (Optional)", type="password", help="Leave blank if set in .env")

# Resolve API key
api_key = api_key_input.strip() or os.getenv("GEMINI_API_KEY", "")

# ============================================================================
# STEP 2: FITNESS PROFILE INTAKE FORM
# ============================================================================
st.subheader("📋 Your Personalized Fitness Profile")

with st.form("profile_form"):
    col1, col2 = st.columns(2)
    with col1:
        level = st.selectbox("Fitness Level", ["Beginner", "Intermediate", "Advanced"])
        time_avail = st.slider("Max Minutes per Session", min_value=15, max_value=120, value=45, step=5)
        available_days = st.multiselect("Available Days", DAYS, default=["Monday", "Wednesday", "Friday"])
    with col2:
        goals = st.text_area("Goals (comma-separated)", "Improve boxing stamina and heavy bag endurance")
        injuries = st.text_area("Injuries / Limitations (leave blank if none)", "Mild knee pain")
        equipment = st.text_area("Available Equipment (comma-separated)", "Dumbbells, Bodyweight, Heavy Bag")
    
    submitted = st.form_submit_button("🚀 Generate Personal Plan")

# ============================================================================
# STEP 3: INTEGRATION PIPELINE (Scrub -> Generate -> Validate -> Save)
# ============================================================================
if submitted:
    if not available_days:
        st.warning("⚠️ Please select at least one available workout day.")
        st.stop()

    goals_list = [g.strip() for g in goals.split(",") if g.strip()] or ["Improve overall fitness"]
    injuries_list = [i.strip() for i in injuries.split(",") if i.strip()] or ["None reported"]
    resources_list = [r.strip() for r in equipment.split(",") if r.strip()] or ["Bodyweight"]

    raw_profile = {
        "fitness_level": level,
        "minutes_per_session": int(time_avail),
        "goals": goals_list,
        "injuries": injuries_list,
        "resources": resources_list,
        "availability": available_days,
    }

    with st.spinner("Processing through Privacy Scrubbing, Gemini AI, Verification, and Database..."):
        try:
            # 1. PII Redaction Privacy Scrubbing
            safe_profile = redact_pii_from_dict(raw_profile)

            # 2. AI Plan Generation via Gemini API
            plan = generate_fitness_plan(api_key, safe_profile)
            if not plan or "sessions" not in plan:
                raise ValueError("AI generation returned an incomplete plan.")

            # 3. Deterministic Validation Audit
            validation_report = validate_plan(safe_profile, plan)

            # 4. Database Persistence (Fallback gracefully if DB is offline)
            try:
                existing = fetch_user(current_user)
                if existing:
                    user_id = existing[0]
                else:
                    user_id = create_user(
                        username=current_user,
                        password_hash="jwt_authenticated",
                        fitness_level=level,
                        minutes_per_day=int(time_avail),
                    )
                for g in goals_list:
                    add_goal(user_id, g)
                for inj in injuries_list:
                    if inj != "None reported":
                        add_injury(user_id, inj)
                for res in resources_list:
                    add_resource(user_id, res)

                save_plan(user_id, plan)
                st.session_state["db_saved"] = True
            except Exception as db_err:
                st.warning(f"Plan generated successfully! (Note: DB connection offline: {db_err})")
                st.session_state["db_saved"] = False

            # Store in session state for rendering
            st.session_state["plan"] = plan
            st.session_state["validation_report"] = validation_report
            st.success("✨ Your dynamic fitness plan has been engineered!")

        except AIRateLimitError as e:
            st.error(f"⏳ AI Rate Limit Exceeded: {e}")
        except AIValidationError as e:
            st.error(f"⚠️ Plan Structure Validation Error: {e}")
        except AIGenerationError as e:
            st.error(f"🚨 AI Generation Error: {e}")
        except AICoachError as e:
            st.error(f"🚨 AI Coach Error: {e}")
        except Exception as e:
            st.error(f"🚨 Pipeline Failure: {e}")
            with st.expander("Debug Traceback"):
                st.code(traceback.format_exc())

# ============================================================================
# STEP 4: DISPLAY AUDIT REPORT & WORKOUT PLAN
# ============================================================================
if "plan" in st.session_state and "validation_report" in st.session_state:
    plan = st.session_state["plan"]
    report = st.session_state["validation_report"]

    st.divider()

    # Render Deterministic Verification Audit
    render_validation_report(report)

    st.divider()

    # Render Weekly Workout Plan
    st.header(f"🎯 Weekly Goal: {plan.get('week_goal', 'Achieve Your Goals')}")
    st.info(f"🛡️ **Safety Note**: {plan.get('safety_note', 'Stay hydrated and listen to your body.')}")

    for session in plan.get("sessions", []):
        day = session.get("day_of_week", "Session Day")
        focus = session.get("focus", "Workout")
        dur = session.get("estimated_duration_minutes", 0)

        with st.expander(f"📅 {day} — {focus} ({dur} mins)"):
            for ex in session.get("exercises", []):
                st.markdown(
                    f"**{ex.get('name', 'Exercise')}** — {ex.get('sets', 0)} sets x {ex.get('reps_or_duration', 'N/A')}\n\n"
                    f"💡 *Notes & Form Cues: {ex.get('notes', 'Focus on proper form.')}*"
                )
                st.divider()
