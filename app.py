import streamlit as st
import os
import traceback

# --- IMPORT WORK FROM YOUR TEAMMATES ---
from core.validator import validate_plan, render_validation_report
from database.crud import fetch_user_profile, save_fitness_plan
from core.security import generate_jwt, verify_jwt, redact_pii_from_dict
from core.ai_coach import generate_fitness_plan

st.set_page_config(page_title="FitMind AI", layout="wide")
st.title("🦾 FitMind AI Personal Coach")

# --- STEP 1: ROBUST JWT AUTH ---
if 'token' not in st.session_state:
    st.subheader("Login")
    
    # Wrap login in a form so the user can press "Enter" to submit
    with st.form("login_form"):
        user_input = st.text_input("Username", "sagnik")
        password_input = st.text_input("Password", type="password")
        login_submitted = st.form_submit_button("Log In")
        
        if login_submitted:
            # Mock password validation (Replace with DB check later)
            if password_input == "admin123": 
                try:
                    st.session_state['token'] = generate_jwt(user_input)
                    st.rerun()
                except Exception as e:
                    st.error(f"Authentication Service Offline: {e}")
            else:
                st.error("Invalid password. (Hint: use admin123)")
    
    # Stop the app from rendering the rest of the page until logged in
    st.stop()

# Validate token
current_user = verify_jwt(st.session_state['token'])
if not current_user:
    st.warning("Session expired or invalid. Please log in again.")
    st.session_state.pop('token', None)
    st.stop()

with st.sidebar:
    st.success(f"👤 Logged in as: {current_user}")
    if st.button("Log Out"):
        st.session_state.clear()
        st.rerun()
    st.divider()
    api_key = os.getenv("GEMINI_API_KEY") or st.text_input("Gemini API Key", type="password")

# --- STEP 2: INTAKE FORM ---
with st.form("profile_form"):
    st.subheader("Your Fitness Profile")
    col1, col2 = st.columns(2)
    with col1:
        level = st.selectbox("Level", ["Beginner", "Intermediate", "Advanced"])
        time_avail = st.slider("Max Minutes/Session", 15, 90, 45)
        days = st.multiselect("Days", ["Monday", "Wednesday", "Friday"], default=["Monday", "Wednesday"])
    with col2:
        goals = st.text_input("Goals", "Improve boxing stamina and heavy bag endurance")
        injuries = st.text_input("Injuries/Limitations", "Mild knee pain")
        equipment = st.text_input("Equipment", "Dumbbells, Bodyweight, Heavy Bag")
    
    submit = st.form_submit_button("Generate Dynamic Plan")

# --- STEP 3: INTEGRATION PIPELINE ---
if submit:
    if not api_key:
        st.error("⚠️ Gemini API Key is required to generate a plan.")
        st.stop()
        
    if not days:
        st.warning("⚠️ Please select at least one available day.")
        st.stop()

    raw_profile = {
        "fitness_level": level,
        "minutes_per_session": time_avail,
        "goals": [goals],
        "injuries": [injuries],
        "resources": [equipment],
        "availability": days
    }

    with st.spinner("Processing through Security, Database, and Gemini AI..."):
        try:
            # 1. Privacy Scrub 
            safe_profile = redact_pii_from_dict(raw_profile)
            if not safe_profile:
                raise ValueError("Privacy middleware returned empty data.")
            
            # 2. AI Generation 
            plan = generate_fitness_plan(api_key, safe_profile)
            if not plan or 'sessions' not in plan:
                raise ValueError("AI failed to generate a valid structured plan.")
            
            # 3. Deterministic Validation (NEW)
            validation_report = validate_plan(safe_profile, plan)
            st.session_state['validation_report'] = validation_report
            
            # 4. Database Persistence 
            db_success = save_fitness_plan(username=current_user, plan_json=plan)
            if not db_success:
                st.warning("Plan generated, but database connection failed. Plan not saved to history.")
            
            st.session_state['plan'] = plan
            st.success("Plan engineered successfully!")
            
        except Exception as e:
            st.error(f"🚨 Pipeline Execution Failed: {str(e)}")
            with st.expander("View Error Traceback (For Debugging)"):
                st.code(traceback.format_exc())

# --- STEP 4: RENDERING (PLAN + VALIDATION REPORT) ---
if 'plan' in st.session_state and 'validation_report' in st.session_state:
    plan = st.session_state['plan']
    report = st.session_state['validation_report']
    
    st.divider()
    
    # Render the Deterministic Audit Report first
    render_validation_report(report)
    
    st.divider()
    
    # Render the AI's actual plan
    st.header(f"🎯 Weekly Goal: {plan.get('week_goal', 'Crush your limits')}")
    
    for session in plan.get('sessions', []):
        with st.expander(f"📅 {session.get('day_of_week', 'Day')} - {session.get('focus', 'Workout')} ({session.get('estimated_duration_minutes', 0)} mins)"):
            for ex in session.get('exercises', []):
                st.write(f"**{ex.get('name', 'Exercise')}** — {ex.get('sets', 0)} sets x {ex.get('reps_or_duration', '0')}")
                if ex.get('notes'):
                    st.caption(f"💡 Note: {ex.get('notes')}")
                st.divider()