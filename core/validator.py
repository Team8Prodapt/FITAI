import re



# ---------------------------------------------------------------------------

# CONFIG — all rules live here so judges can see exactly what we check against.

# Nothing below is learned or model-generated; it is fixed, auditable logic.

# ---------------------------------------------------------------------------



# injury keyword -> exercise-name substrings that are unsafe for that injury

INJURY_EXCLUSIONS = {

    "knee":     ["squat", "lunge", "jump", "burpee", "pistol", "step-up", "box jump"],

    "back":     ["deadlift", "good morning", "bent-over row", "sit-up", "toe touch"],

    "shoulder": ["overhead press", "military press", "handstand", "snatch", "upright row"],

    "wrist":    ["push-up", "pushup", "plank", "handstand", "burpee"],

    "ankle":    ["jump", "sprint", "box jump", "skip", "calf raise"],

    "hip":      ["squat", "lunge", "deadlift", "leg raise"],

}



# exercise category by keyword — used for goal alignment

CATEGORY_KEYWORDS = {

    "cardio":   ["run", "jog", "sprint", "jump", "burpee", "bike", "row machine",

                 "skip", "shadow", "bag", "jack", "climber", "hiit", "cardio"],

    "strength": ["squat", "deadlift", "press", "bench", "row", "curl", "lunge",

                 "pull-up", "pullup", "push-up", "pushup", "extension", "raise"],

    "mobility": ["stretch", "mobility", "yoga", "foam", "roll", "flow"],

}



# muscle group by keyword — used for weekly balance / volume

MUSCLE_KEYWORDS = {

    "legs":      ["squat", "lunge", "deadlift", "leg", "calf", "glute", "step"],

    "chest":     ["push-up", "pushup", "bench", "chest", "fly", "dip"],

    "back":      ["row", "pull-up", "pullup", "pulldown", "back"],

    "shoulders": ["shoulder", "overhead", "lateral", "press"],

    "arms":      ["curl", "tricep", "bicep"],

    "core":      ["plank", "crunch", "sit-up", "situp", "core", " ab", "russian"],

    "cardio":    ["run", "jump", "burpee", "sprint", "bag", "skip", "climber"],

}



# goal keyword -> which category the plan should emphasise

GOAL_TO_CATEGORY = {

    "stamina": "cardio", "endurance": "cardio", "cardio": "cardio",

    "boxing": "cardio", "weight loss": "cardio", "fat": "cardio", "conditioning": "cardio",

    "strength": "strength", "muscle": "strength", "hypertrophy": "strength",

    "bulk": "strength", "tone": "strength", "power": "strength",

    "flexibility": "mobility", "mobility": "mobility",

}



# equipment keyword -> resource name it requires (bodyweight moves need nothing)

EQUIPMENT_REQUIRED = {

    "dumbbell": "dumbbell", "barbell": "barbell", "kettlebell": "kettlebell",

    "band": "band", "cable": "cable", "machine": "machine",

    "heavy bag": "bag", "bag": "bag", "bench": "bench",

    "pull-up bar": "pull-up bar", "treadmill": "treadmill", "rope": "rope",

}



# seconds of rest assumed between sets when the AI doesn't state it

REST_SECONDS = 45

# how far over the user's cap we tolerate before flagging (minutes)

TIME_TOLERANCE_MIN = 5



# weighting of each check in the final 0-100 score (must sum to 100)

WEIGHTS = {"safety": 30, "time": 20, "equipment": 20, "goal": 15, "balance": 15}





# ---------------------------------------------------------------------------

# small parsing helpers

# ---------------------------------------------------------------------------



def _safe_int(value, default=0):

    try:

        return int(value)

    except (TypeError, ValueError):

        m = re.search(r"\d+", str(value))

        return int(m.group()) if m else default





def _all_exercises(plan):

    """Flatten every exercise across every session into one list of dicts."""

    out = []

    for session in plan.get("sessions", []):

        for ex in session.get("exercises", []):

            out.append(ex)

    return out





def _profile_blob(safe_profile, key):

    """Join a list-valued profile field into one lowercase searchable string."""

    vals = safe_profile.get(key, []) or []

    if isinstance(vals, str):

        vals = [vals]

    return " ".join(str(v) for v in vals).lower()





def _estimate_seconds(sets, reps_or_duration):

    """Independently estimate how long one exercise takes. Pure arithmetic."""

    sets = max(_safe_int(sets, 1), 1)

    text = str(reps_or_duration).lower()



    m = re.search(r"(\d+)\s*min", text)

    if m:

        per_set = int(m.group(1)) * 60 + REST_SECONDS

        return sets * per_set

    m = re.search(r"(\d+)\s*sec", text)

    if m:

        per_set = int(m.group(1)) + REST_SECONDS

        return sets * per_set



    # otherwise treat the number as reps: ~3s per rep + rest

    reps = _safe_int(text, 10)

    per_set = reps * 3 + REST_SECONDS

    return sets * per_set





# ---------------------------------------------------------------------------

# THE FIVE CHECKS — each returns (score 0-100, status, detail, evidence list)

# ---------------------------------------------------------------------------



def _check_safety(safe_profile, plan):

    injuries = _profile_blob(safe_profile, "injuries")

    banned = []

    for injury_kw, moves in INJURY_EXCLUSIONS.items():

        if injury_kw in injuries:

            banned.extend(moves)



    violations = []

    for ex in _all_exercises(plan):

        name = str(ex.get("name", "")).lower()

        for bad in banned:

            if bad in name:

                violations.append(f"{ex.get('name')} (unsafe for reported injury)")

                break



    if not banned:

        return 100, "pass", "No injuries reported — no exclusions to enforce.", []

    if not violations:

        return 100, "pass", "0 contraindicated exercises found.", []

    # each violation is a hard safety hit

    score = max(0, 100 - 34 * len(violations))

    return score, "fail", f"{len(violations)} unsafe exercise(s) detected.", violations





def _check_time(safe_profile, plan):

    cap = _safe_int(safe_profile.get("minutes_per_session"), 45)

    evidence, overruns = [], 0

    for session in plan.get("sessions", []):

        claimed = _safe_int(session.get("estimated_duration_minutes"), 0)

        computed = round(sum(

            _estimate_seconds(ex.get("sets"), ex.get("reps_or_duration"))

            for ex in session.get("exercises", [])

        ) / 60)

        day = session.get("day_of_week", "Day")

        flag = computed > cap + TIME_TOLERANCE_MIN

        if flag:

            overruns += 1

        evidence.append(

            f"{day}: AI said {claimed}m, we computed {computed}m, cap {cap}m"

            + ("  ⚠ over" if flag else "  ✓")

        )

    n = max(len(plan.get("sessions", [])), 1)

    score = round(100 * (n - overruns) / n)

    status = "pass" if overruns == 0 else ("warn" if overruns < n else "fail")

    detail = f"{n - overruns}/{n} sessions fit the {cap}-min budget."

    return score, status, detail, evidence





def _check_equipment(safe_profile, plan):

    have = _profile_blob(safe_profile, "resources")

    exercises = _all_exercises(plan)

    ok, missing = 0, []

    for ex in exercises:

        name = str(ex.get("name", "")).lower()

        required = None

        for kw, resource in EQUIPMENT_REQUIRED.items():

            if kw in name:

                required = resource

                break

        if required is None or required in have:   # bodyweight or available

            ok += 1

        else:

            missing.append(f"{ex.get('name')} needs '{required}' (not in resources)")

    total = max(len(exercises), 1)

    score = round(100 * ok / total)

    status = "pass" if not missing else ("warn" if score >= 70 else "fail")

    return score, status, f"{ok}/{total} exercises use available equipment.", missing





def _check_goal(safe_profile, plan):

    goals = _profile_blob(safe_profile, "goals")

    target = None

    for kw, cat in GOAL_TO_CATEGORY.items():

        if kw in goals:

            target = cat

            break

    if target is None:

        return 100, "pass", "No specific goal category to align against.", []



    exercises = _all_exercises(plan)

    matches = 0

    for ex in exercises:

        name = str(ex.get("name", "")).lower()

        for kw in CATEGORY_KEYWORDS.get(target, []):

            if kw in name:

                matches += 1

                break

    total = max(len(exercises), 1)

    pct = round(100 * matches / total)

    # reward plans where the goal category is a meaningful share (>=40%)

    score = min(100, round(pct * 2.5)) if pct < 40 else 100

    status = "pass" if pct >= 40 else ("warn" if pct >= 20 else "fail")

    detail = f"Plan is {pct}% '{target}' — goal emphasis {'aligned' if pct >= 40 else 'weak'}."

    return score, status, detail, [f"{matches}/{total} exercises match goal category '{target}'"]





def _check_balance(safe_profile, plan):

    volume = {}

    for ex in _all_exercises(plan):

        name = str(ex.get("name", "")).lower()

        sets = max(_safe_int(ex.get("sets"), 1), 1)

        for group, kws in MUSCLE_KEYWORDS.items():

            if any(kw in name for kw in kws):

                volume[group] = volume.get(group, 0) + sets

                break

    total_sets = sum(volume.values())

    if total_sets == 0:

        return 60, "warn", "Could not classify exercises into muscle groups.", []

    top_group, top_sets = max(volume.items(), key=lambda kv: kv[1])

    dominance = top_sets / total_sets

    evidence = [f"{g}: {s} sets" for g, s in sorted(volume.items(), key=lambda x: -x[1])]

    if dominance > 0.5:

        score = round(100 * (1 - (dominance - 0.5)))

        return score, "warn", f"'{top_group}' is {round(dominance*100)}% of volume — imbalanced.", evidence

    return 100, "pass", f"Volume spread across {len(volume)} muscle groups.", evidence





# ---------------------------------------------------------------------------

# PUBLIC: run every check and aggregate into one auditable report

# ---------------------------------------------------------------------------



_CHECKS = [

    ("safety",    "Injury Safety",     _check_safety),

    ("time",      "Time Budget",       _check_time),

    ("equipment", "Equipment Fit",     _check_equipment),

    ("goal",      "Goal Alignment",    _check_goal),

    ("balance",   "Weekly Balance",    _check_balance),

]





def validate_plan(safe_profile: dict, plan: dict) -> dict:

    """Score an AI-generated plan with deterministic rules. Returns a report dict."""

    checks = []

    weighted_sum = 0

    for key, label, fn in _CHECKS:

        score, status, detail, evidence = fn(safe_profile, plan)

        weighted_sum += score * WEIGHTS[key]

        checks.append({

            "key": key, "label": label, "score": score,

            "status": status, "detail": detail, "evidence": evidence,

        })

    overall = round(weighted_sum / sum(WEIGHTS.values()))



    # a single unsafe exercise caps the overall verdict, no matter the average

    hard_fail = any(c["key"] == "safety" and c["status"] == "fail" for c in checks)

    if hard_fail:

        verdict = "FAIL"

    elif overall >= 80:

        verdict = "PASS"

    elif overall >= 60:

        verdict = "REVIEW"

    else:

        verdict = "FAIL"



    return {"overall_score": overall, "verdict": verdict, "checks": checks}





# ---------------------------------------------------------------------------

# PUBLIC: render the report in Streamlit (radar + verdict + checklist)

# ---------------------------------------------------------------------------



def render_validation_report(report: dict) -> None:

    import streamlit as st



    verdict = report["verdict"]

    score = report["overall_score"]

    colour = {"PASS": "🟢", "REVIEW": "🟡", "FAIL": "🔴"}.get(verdict, "⚪")



    st.subheader("🔍 Deterministic Plan Verification")

    st.caption(

        "The AI proposes; this score is computed independently by our own rules. "

        "The math and safety checks are ours, not the model's."

    )



    c1, c2 = st.columns([1, 2])

    with c1:

        st.metric("Plan Confidence", f"{score}/100", verdict)

        st.write(f"{colour} **Verdict: {verdict}**")

    with c2:

        _render_radar(report)



    st.markdown("##### Check-by-check")

    icon = {"pass": "✅", "warn": "⚠️", "fail": "❌"}

    for c in report["checks"]:

        with st.expander(f"{icon.get(c['status'],'•')} {c['label']} — {c['score']}/100"):

            st.write(c["detail"])

            for line in c["evidence"]:

                st.caption(f"• {line}")





def _render_radar(report):

    import streamlit as st

    labels = [c["label"] for c in report["checks"]]

    values = [c["score"] for c in report["checks"]]

    try:

        import plotly.graph_objects as go

        fig = go.Figure(go.Scatterpolar(

            r=values + [values[0]],

            theta=labels + [labels[0]],

            fill="toself",

            line=dict(color="#00cc88"),

        ))

        fig.update_layout(

            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),

            showlegend=False, height=300, margin=dict(l=30, r=30, t=20, b=20),

        )

        st.plotly_chart(fig, use_container_width=True)

    except Exception:

        # graceful fallback so the demo never crashes if plotly is missing

        for label, val in zip(labels, values):

            st.write(f"**{label}**")

            st.progress(val / 100)





# ---------------------------------------------------------------------------

# standalone test — run `python core/validator.py` to sanity-check the logic

# ---------------------------------------------------------------------------



if __name__ == "__main__":

    demo_profile = {

        "fitness_level": "Intermediate",

        "minutes_per_session": 45,

        "goals": ["Improve boxing stamina and heavy bag endurance"],

        "injuries": ["Mild knee pain"],

        "resources": ["Dumbbells, Bodyweight, Heavy Bag"],

    }

    demo_plan = {

        "week_goal": "Boxing conditioning",

        "sessions": [{

            "day_of_week": "Monday",

            "focus": "Conditioning",

            "estimated_duration_minutes": 45,

            "exercises": [

                {"name": "Heavy Bag Rounds", "sets": 5, "reps_or_duration": "3 min"},

                {"name": "Jump Squats", "sets": 3, "reps_or_duration": "15"},  # knee -> should flag

                {"name": "Shadow Boxing", "sets": 3, "reps_or_duration": "2 min"},

                {"name": "Dumbbell Shoulder Press", "sets": 3, "reps_or_duration": "12"},

            ],

        }],

    }

    from pprint import pprint

    pprint(validate_plan(demo_profile, demo_plan))