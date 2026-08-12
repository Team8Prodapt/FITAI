import streamlit as st
import os
import traceback

# --- TEAM MODULE IMPORTS ---
# Using standard imports, but ready for try-except if teammates are debugging
#from database.crud import fetch_user_profile, save_fitness_plan
from core.security import generate_jwt, verify_jwt, redact_pii_from_dict
#from core.ai_coach import generate_fitness_plan

st.set_page_config(page_title="FitMind AI", layout="wide")
st.title("🦾 FitMind AI Personal Coach")

# --- STEP 1: ROBUST JWT AUTH ---
if 'token' not in st.session_state:
    st.subheader("Login")
    user_input = st.text_input("Username", "sagnik")
    if st.button("Log In"):
        try:
            st.session_state['token'] = generate_jwt(user_input)
            st.rerun()
        except Exception as e:
            st.error(f"Authentication Service Offline: {e}")
    st.stop()

# Validate token
current_user = verify_jwt(st.session_state['token'])
if not current_user:
    st.warning("Session expired or invalid. Please log in again.")
    st.session_state.pop('token', None)
    st.stop()

# Sidebar UX
with st.sidebar:
    st.success(f"👤 Logged in as: {current_user}")
    if st.button("Log Out"):
        st.session_state.clear()
        st.rerun()
    st.divider()
    api_key = os.getenv("GEMINI_API_KEY") or st.text_input("Gemini API Key", type="password")


# 🛑 ADD THIS STOP COMMAND HERE 🛑
# This forces Streamlit to stop reading the file here. 
# It will never reach Step 2 or Step 3, meaning it won't crash looking for missing functions!
st.info("🚧 Testing Mode: Stopping execution here to test Auth.")
st.stop()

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

# --- STEP 3: FAULT-TOLERANT INTEGRATION PIPELINE ---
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
            # 1. Privacy Scrub (Person 2)
            safe_profile = redact_pii_from_dict(raw_profile)
            if not safe_profile:
                raise ValueError("Privacy middleware returned empty data.")
            
            # 2. AI Generation (Person 3)
            plan = generate_fitness_plan(api_key, safe_profile)
            if not plan or 'sessions' not in plan:
                raise ValueError("AI failed to generate a valid structured plan.")
            
            # 3. Database Persistence (Person 1)
            # Map to the actual logged-in user rather than a hardcoded ID
            db_success = save_fitness_plan(username=current_user, plan_json=plan)
            if not db_success:
                st.warning("Plan generated, but database connection failed. Plan not saved to history.")
            
            # Cache the successful plan in session state
            st.session_state['plan'] = plan
            st.success("Plan engineered successfully!")
            
        except Exception as e:
            st.error(f"🚨 Pipeline Execution Failed: {str(e)}")
            with st.expander("View Error Traceback (For Debugging)"):
                st.code(traceback.format_exc())

# --- STEP 4: PERFORMANCE-OPTIMIZED RENDERING ---
# By checking session_state outside the submit block, the UI won't vanish 
# if the user interacts with another widget on the page.
if 'plan' in st.session_state:
    plan = st.session_state['plan']
    st.divider()
    
    # Safely get the goal with a fallback
    st.header(f"🎯 Weekly Goal: {plan.get('week_goal', 'Crush your limits')}")
    
    for session in plan.get('sessions', []):
        with st.expander(f"📅 {session.get('day_of_week', 'Day')} - {session.get('focus', 'Workout')} ({session.get('estimated_duration_minutes', 0)} mins)"):
            for ex in session.get('exercises', []):
                st.write(f"**{ex.get('name', 'Exercise')}** — {ex.get('sets', 0)} sets x {ex.get('reps_or_duration', '0')}")
                if ex.get('notes'):
                    st.caption(f"💡 Note: {ex.get('notes')}")
                st.divider()