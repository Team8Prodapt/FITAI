# FitMind AI — Adaptive Personal Fitness Coach

FitMind AI generates personalized weekly workout plans using Google's Gemini API, adapts them based on user feedback, and stores user profiles and plans in Postgres (Neon).

---

## Project Structure

```
fitmind_ai/
│
├── .env                  # API Keys, DB credentials (never committed)
├── .gitignore
├── requirements.txt      # Dependencies
├── app.py                # Streamlit dashboard & glue (in progress)
│
├── core/                 # Business logic & AI (no UI code)
│   ├── __init__.py       # Exports public functions/exceptions
│   ├── ai_coach.py       # Gemini API connection & Pydantic JSON schemas
│   └── security.py       # JWT login, auth state, PII scrubbers (in progress)
│
├── database/             # Data layer (no LLM or UI code)
│   ├── __init__.py
│   ├── crud.py           # Postgres functions: create_user(), fetch_user(), save_plan(), etc.
│   └── schema.sql         # Table definitions
│
└── docs/                 # Documentation (in progress)
    ├── ARCHITECTURE.md
    └── RUBRIC_MAP.md
```

**Status:** `database/` and `core/ai_coach.py` are implemented and working. `app.py`, `core/security.py`, and `docs/` are in progress.

---

## Setup

1. Create and activate a virtualenv, then install dependencies:
   ```
   pip install -r requirements.txt
   ```
   Note: `requirements.txt` currently lists `dotenv` and `psycopg2`. `core/ai_coach.py` additionally requires `pydantic` and `google-genai` — install these too until `requirements.txt` is updated.

2. Create a `.env` file in the project root (never commit it):
   ```env
   # Database (Neon Postgres)
   DB_HOST=your_neon_host
   DB_PORT=5432
   DB_NAME=fitness_coach
   DB_USER=your_db_user
   DB_PASSWORD=your_db_password

   # Gemini
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.6-flash
   GEMINI_FALLBACK_MODEL=gemini-2.5-flash
   ```

3. Initialize the database schema:
   ```python
   from database.crud import get_connection

   with open("database/schema.sql") as f:
       schema = f.read()

   conn = get_connection()
   cur = conn.cursor()
   cur.execute(schema)
   conn.commit()
   conn.close()
   ```

---

## Database Layer (`database/`)

Postgres (Neon) schema with four tables, defined in `schema.sql` and accessed via `crud.py`:

* `users` — `id`, `username`, `password_hash`, `fitness_level`, `minutes_per_day`, `current_plan` (JSONB), `plan_updated_at`
* `user_goals` — `user_id`, `goal`
* `user_injuries` — `user_id`, `injury`, `notes`
* `user_resources` — `user_id`, `resource`

`crud.py` exposes: `get_connection()`, `create_user()`, `fetch_user()`, `fetch_user_by_id()`, `save_plan()`, `add_goal()`, `get_goals()`, `add_injury()`, `get_injuries()`, `add_resource()`, `get_resources()`.

`create_user()` expects an already-hashed `password_hash` — hashing is handled by `core/security.py` (in progress), not by the database layer.

---

## Core AI Coach Module (`core/ai_coach.py`)

Uses the official Google GenAI Python SDK (`google-genai`) to generate personalized weekly workout plans, adapt plans based on user feedback, and generate motivational coaching messages. Does not connect to the DB, handle authentication, or import Streamlit — those are handled by `database/`, `core/security.py`, and `app.py` respectively.

### Quick Reference (`app.py` integration)

```python
from core import (
    generate_fitness_plan,
    adapt_fitness_plan,
    generate_motivation,
    AICoachError,
    AIRateLimitError,
    AIValidationError,
)

# 1. Generate Plan
plan_dict = generate_fitness_plan(
    api_key=user_api_key,  # pass string or "" to use GEMINI_API_KEY env var
    safe_profile={
        "fitness_level": "Beginner",
        "minutes_per_session": 45,
        "goals": ["Improve boxing stamina and heavy bag endurance"],
        "injuries": ["Mild knee pain"],
        "resources": ["Dumbbells", "Bodyweight", "Heavy Bag"],
        "availability": ["Monday", "Wednesday"]
    }
)

# 2. Adapt Plan
adapted_plan_dict = adapt_fitness_plan(
    api_key=user_api_key,
    safe_profile=safe_profile,
    current_plan=existing_plan_dict,
    feedback="The Wednesday workout was too difficult and I only had 25 minutes."
)

# 3. Generate Motivation Message
motivation = generate_motivation(
    api_key=user_api_key,
    safe_profile=safe_profile,
    progress={"completed_sessions": 3}
)
```

> **Note:** `ai_coach.py`'s `safe_profile` uses `minutes_per_session`, while the `users` table stores `minutes_per_day`. When wiring `app.py`, map the DB field to `minutes_per_session` explicitly — they are not interchangeable field names.

### Output Data Schema (`FitnessPlan`)

All returned plans conform to the following Pydantic schema structure:

```json
{
  "week_goal": "Build baseline boxing conditioning while maintaining low-impact knee safety",
  "safety_note": "Ensure a thorough warm-up before heavy bag work. Stop immediately if knee discomfort occurs.",
  "sessions": [
    {
      "day_of_week": "Monday",
      "focus": "Boxing Conditioning & Upper Body Strength",
      "estimated_duration_minutes": 45,
      "exercises": [
        {
          "name": "Heavy Bag Interval Rounds",
          "sets": 4,
          "reps_or_duration": "2 minutes",
          "notes": "Maintain good stance, avoid hyper-extending arms."
        }
      ]
    }
  ]
}
```

### Exception Handling

Catch these exceptions in `app.py` for user-friendly UI error messages:

* `AICoachError`: General AI coach error (e.g. missing API key).
* `AIRateLimitError`: Quota or rate limit exceeded on primary and fallback models.
* `AIValidationError`: Gemini returned malformed JSON failing Pydantic validation.
* `AIGenerationError`: API execution failure.
