# Core AI Coach Module (`core/ai_coach.py`)

This directory contains the AI engine for FitMind AI. It uses the official Google GenAI Python SDK (`google-genai`) to generate personalized weekly workout plans, adapt plans based on user feedback, and generate motivational coaching messages.

---

## Files

* `ai_coach.py`: Primary AI coach logic, prompt engineering, Gemini API client, fallback handling, and Pydantic validation schemas.
* `__init__.py`: Package entrypoint exporting public functions and custom exceptions.

---

## Configuration & Environment Variables

Create a `.env` file in the root of the project (never commit `.env` to Git):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.6-flash
GEMINI_FALLBACK_MODEL=gemini-2.5-flash
```

---

## Quick Reference for Teammates (`app.py` integration)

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

---

## Output Data Schemas (`FitnessPlan`)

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

---

## Exception Handling

Catch these exceptions in `app.py` for user-friendly UI error messages:

* `AICoachError`: General AI coach error (e.g. missing API key).
* `AIRateLimitError`: Quota or rate limit exceeded on primary and fallback models.
* `AIValidationError`: Gemini returned malformed JSON failing Pydantic validation.
* `AIGenerationError`: API execution failure.
