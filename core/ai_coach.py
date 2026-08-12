"""FitMind AI - Adaptive Personal Fitness Coach Core Module.

This module is responsible ONLY for AI interaction:
- Prompt construction
- Gemini API communication using google-genai SDK
- Structured JSON output generation
- Pydantic validation
- Returning validated plan dictionaries

Does NOT connect to DB, handle authentication, or import Streamlit.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

# Load environment variables from .env if python-dotenv is installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Setup logger (no secrets logged)
logger = logging.getLogger("fitmind.ai_coach")

# Imports for Pydantic schema validation
try:
    from pydantic import BaseModel, Field, ValidationError
    PYDANTIC_AVAILABLE = True
except ImportError:
    PYDANTIC_AVAILABLE = False
    BaseModel = object  # type: ignore

# Imports for official Google GenAI Python SDK
try:
    from google import genai
    from google.genai import types
    from google.genai.errors import APIError
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


# ============================================================================
# CUSTOM EXCEPTIONS
# ============================================================================

class AICoachError(Exception):
    """Base exception for AI Coach operations."""
    pass


class AIGenerationError(AICoachError):
    """Raised when plan generation fails due to API or processing issues."""
    pass


class AIRateLimitError(AICoachError):
    """Raised when rate limits or quotas are exceeded on primary and fallback models."""
    pass


class AIValidationError(AICoachError):
    """Raised when Gemini output fails Pydantic schema validation."""
    pass


# ============================================================================
# CONSTANTS & DEFAULTS
# ============================================================================

DEFAULT_PRIMARY_MODEL = "gemini-3.6-flash"

SYSTEM_INSTRUCTION = """You are FitMind AI, an AI-powered personal fitness planning assistant.
Your task is to generate realistic, effective, highly personalized, and safe fitness plans tailored strictly to the user's fitness level, goals, available equipment, time constraints, schedule availability, and physical limitations or injuries.

CONSTRAINTS & SAFETY BOUNDARIES:
1. Time Limit: Never exceed the user's specified minutes_per_session for any scheduled workout session.
2. Schedule: ONLY schedule workout sessions on days explicitly listed in the user's availability.
3. Equipment: ONLY use exercises that require resources/equipment listed in the user's available resources.
4. Difficulty Level: Match exercise difficulty, volume, and rest periods to the user's specified fitness level (e.g. Beginner, Intermediate, Advanced).
5. Goal Alignment: Align exercise selection and workout focus directly with the user's stated goals.
6. Safety & Injury Precautions: Strictly respect declared injuries and limitations. Exclude exercises that stress or risk aggravating those areas.
7. Medical Boundaries: Do NOT diagnose medical conditions, prescribe medical treatment, or claim to be a doctor or healthcare professional.
8. Safety Note Requirement: Include a clear, actionable, and protective safety note addressing declared injuries/limitations and general exercise safety.
9. Realistic Workouts: Design practical, realistic workouts with clear set counts, rep/duration targets, and form guidance notes.
10. Output Constraint: Return strictly structured data matching the requested schema.
"""


# ============================================================================
# PYDANTIC SCHEMAS
# ============================================================================

if PYDANTIC_AVAILABLE:

    class Exercise(BaseModel):
        """Individual exercise specification within a workout session."""
        name: str = Field(
            ...,
            description="Name of the exercise (e.g., Dumbbell Goblet Squats)"
        )
        sets: int = Field(
            ...,
            ge=1,
            description="Number of sets to perform"
        )
        reps_or_duration: str = Field(
            ...,
            description="Repetition target (e.g., '10-12 reps') or duration (e.g., '45 seconds', '2 minutes')"
        )
        notes: str = Field(
            ...,
            description="Form cues, safety guidance, tempo, or modifications"
        )

    class WorkoutSession(BaseModel):
        """Single day workout session scheduled on a user availability day."""
        day_of_week: str = Field(
            ...,
            description="Day of the week (e.g., Monday, Wednesday)"
        )
        focus: str = Field(
            ...,
            description="Primary focus or title of the workout (e.g., Upper Body Strength, Boxing Conditioning)"
        )
        estimated_duration_minutes: int = Field(
            ...,
            ge=1,
            description="Estimated session duration in minutes (must not exceed user session limit)"
        )
        exercises: List[Exercise] = Field(
            ...,
            min_items=1,
            description="List of exercises included in this workout session"
        )

    class FitnessPlan(BaseModel):
        """Complete structured weekly fitness plan returned by FitMind AI."""
        week_goal: str = Field(
            ...,
            description="Overarching fitness focus and strategy for the week"
        )
        safety_note: str = Field(
            ...,
            description="Important safety guidelines, warm-up tips, and injury precautions"
        )
        sessions: List[WorkoutSession] = Field(
            ...,
            min_items=1,
            description="Scheduled workout sessions matching user availability"
        )

else:
    # Dummy placeholder classes if Pydantic is missing (will raise AICoachError on function call)
    class Exercise:  # type: ignore
        pass

    class WorkoutSession:  # type: ignore
        pass

    class FitnessPlan:  # type: ignore
        pass


# ============================================================================
# PROMPT BUILDERS
# ============================================================================

def build_generation_prompt(safe_profile: dict) -> str:
    """Build structured user prompt for fitness plan generation.

    Args:
        safe_profile: Sanitized dictionary containing user fitness profile details.

    Returns:
        Structured text prompt for Gemini.
    """
    fitness_level = safe_profile.get("fitness_level", "Beginner")
    minutes_per_session = safe_profile.get("minutes_per_session", 45)
    goals = safe_profile.get("goals", ["Improve overall fitness"])
    injuries = safe_profile.get("injuries", ["None reported"])
    resources = safe_profile.get("resources", ["Bodyweight"])
    availability = safe_profile.get("availability", ["Monday", "Wednesday", "Friday"])

    goals_str = ", ".join(goals) if isinstance(goals, list) else str(goals)
    injuries_str = ", ".join(injuries) if isinstance(injuries, list) else str(injuries)
    resources_str = ", ".join(resources) if isinstance(resources, list) else str(resources)
    availability_str = ", ".join(availability) if isinstance(availability, list) else str(availability)

    prompt = f"""Generate a personalized weekly fitness plan based on the following user profile:

FITNESS PROFILE:
- Fitness Level: {fitness_level}
- Session Time Limit: {minutes_per_session} minutes maximum per session
- Primary Goals: {goals_str}
- Equipment / Resources Available: {resources_str}
- Scheduled Availability Days: {availability_str}
- Declared Injuries / Limitations: {injuries_str}

REQUIREMENTS:
1. Schedule exactly one workout session for each day listed in Scheduled Availability Days ({availability_str}). Do NOT schedule sessions on non-available days.
2. Ensure the estimated duration of each session does NOT exceed {minutes_per_session} minutes.
3. Use ONLY exercises that can be performed using the available resources ({resources_str}).
4. Tailor exercise complexity and volume for a {fitness_level} level user.
5. Pay special attention to declared injuries ({injuries_str}): exclude exercises that aggravate these areas, and provide safe modifications.
6. Provide clear, motivating, and actionable exercise instructions.
"""
    return prompt


def build_adaptation_prompt(safe_profile: dict, current_plan: dict, feedback: str) -> str:
    """Build structured user prompt for plan adaptation based on user feedback.

    Args:
        safe_profile: User profile dictionary.
        current_plan: The user's existing fitness plan dictionary.
        feedback: Text feedback from the user regarding their experience or constraints.

    Returns:
        Structured prompt string instructing Gemini to adapt the existing plan.
    """
    fitness_level = safe_profile.get("fitness_level", "Beginner")
    minutes_per_session = safe_profile.get("minutes_per_session", 45)
    goals = safe_profile.get("goals", ["Improve overall fitness"])
    injuries = safe_profile.get("injuries", ["None reported"])
    resources = safe_profile.get("resources", ["Bodyweight"])
    availability = safe_profile.get("availability", ["Monday", "Wednesday", "Friday"])

    goals_str = ", ".join(goals) if isinstance(goals, list) else str(goals)
    injuries_str = ", ".join(injuries) if isinstance(injuries, list) else str(injuries)
    resources_str = ", ".join(resources) if isinstance(resources, list) else str(resources)
    availability_str = ", ".join(availability) if isinstance(availability, list) else str(availability)
    current_plan_json = json.dumps(current_plan, indent=2)

    prompt = f"""Analyze the user's feedback and adapt their existing fitness plan. 
Do NOT generate an entirely unrelated new plan; preserve what worked, address the user's specific feedback, and refine the routine.

USER PROFILE CONSTRAINTS:
- Fitness Level: {fitness_level}
- Session Time Limit: {minutes_per_session} minutes maximum per session
- Goals: {goals_str}
- Equipment / Resources Available: {resources_str}
- Available Days: {availability_str}
- Declared Injuries / Limitations: {injuries_str}

CURRENT FITNESS PLAN:
{current_plan_json}

USER FEEDBACK / EXPERIENCE:
"{feedback}"

ADAPTATION GUIDELINES:
- If feedback says the workout was too difficult, reduce sets, repetitions, or intensity.
- If feedback says it was too easy, make targeted, progressive adjustments.
- If session duration was too long or user had less time, shorten the workouts to stay within constraints.
- If equipment was unavailable or user requested substitutes, replace exercises using available resources ({resources_str}).
- If user experienced discomfort or injury, remove conflicting exercises and add protective modifications.
- Ensure the adapted plan conforms strictly to the required structured output schema.
"""
    return prompt


def build_motivation_prompt(safe_profile: dict, progress: dict) -> str:
    """Build structured prompt for motivational message generation.

    Args:
        safe_profile: User profile dictionary.
        progress: User progress history or session completion data.

    Returns:
        Structured prompt for generating a motivational message.
    """
    fitness_level = safe_profile.get("fitness_level", "Beginner")
    goals = safe_profile.get("goals", ["General Fitness"])
    goals_str = ", ".join(goals) if isinstance(goals, list) else str(goals)
    progress_str = json.dumps(progress, indent=2)

    prompt = f"""Provide a brief, powerful, encouraging motivational message and tip for the user.

USER CONTEXT:
- Fitness Level: {fitness_level}
- Primary Goals: {goals_str}

RECENT PROGRESS:
{progress_str}

INSTRUCTIONS:
- Keep the response inspiring, positive, and concise (2 to 4 sentences).
- Acknowledge their effort, reinforce consistency, and offer one quick actionable fitness mind-set tip.
"""
    return prompt


# ============================================================================
# GEMINI CLIENT & EXECUTION HELPERS
# ============================================================================

def _check_dependencies() -> None:
    """Verify required libraries are installed."""
    if not PYDANTIC_AVAILABLE:
        raise AICoachError("Pydantic is not installed. Please install 'pydantic' to use ai_coach.")
    if not GENAI_AVAILABLE:
        raise AICoachError("Google GenAI SDK is not installed. Please install 'google-genai' to use ai_coach.")


def _resolve_api_key(api_key: Optional[str]) -> str:
    """Resolve API key from argument or environment, ensuring credentials are non-empty."""
    resolved = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not resolved or not resolved.strip():
        raise AICoachError("Gemini API key missing. Pass api_key parameter or set GEMINI_API_KEY environment variable.")
    return resolved.strip()


def _is_rate_limit_error(error: Exception) -> bool:
    """Determine whether an exception corresponds to a rate limit or quota error."""
    err_msg = str(error).lower()
    if "429" in err_msg or "resource_exhausted" in err_msg or "quota" in err_msg or "rate limit" in err_msg:
        return True
    if hasattr(error, "code") and getattr(error, "code") in (429, 8):  # 8 is gRPC RESOURCE_EXHAUSTED
        return True
    return False


def _invoke_gemini(client: genai.Client, model_name: str, prompt: str, schema: type) -> Any:
    """Invoke Gemini API using official google-genai SDK with structured output.

    Args:
        client: Configured genai.Client.
        model_name: Name of model to call.
        prompt: User prompt.
        schema: Pydantic schema class.

    Returns:
        Response object from client.models.generate_content.
    """
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        response_mime_type="application/json",
        response_schema=schema,
        temperature=0.4,
    )
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=config,
    )
    return response


def _call_gemini_with_fallback(api_key: str, prompt: str, schema: type = FitnessPlan) -> Any:
    """Execute Gemini request with primary model and optional one-time fallback on rate limits.

    Args:
        api_key: Resolved Gemini API Key.
        prompt: Constructed user prompt.
        schema: Expected Pydantic model schema class.

    Returns:
        Raw Gemini response object.

    Raises:
        AIRateLimitError: If rate limit or quota is exhausted.
        AIGenerationError: For other API failure modes.
    """
    _check_dependencies()

    primary_model = os.environ.get("GEMINI_MODEL", DEFAULT_PRIMARY_MODEL)
    fallback_model = os.environ.get("GEMINI_FALLBACK_MODEL")

    client = genai.Client(api_key=api_key)

    # Primary Attempt
    try:
        logger.info(f"Invoking primary Gemini model: {primary_model}")
        return _invoke_gemini(client, primary_model, prompt, schema)
    except Exception as exc:
        if _is_rate_limit_error(exc):
            logger.warning(f"Primary model ({primary_model}) encountered rate limit / quota error.")
            if fallback_model and fallback_model.strip() and fallback_model != primary_model:
                logger.info(f"Attempting fallback model: {fallback_model}")
                try:
                    return _invoke_gemini(client, fallback_model, prompt, schema)
                except Exception as fallback_exc:
                    if _is_rate_limit_error(fallback_exc):
                        raise AIRateLimitError("AI service temporarily unavailable due to rate limits on primary and fallback models.") from None
                    raise AIGenerationError("Fallback AI model execution failed.") from None
            else:
                raise AIRateLimitError("AI service temporarily unavailable due to rate limit / quota exhaustion.") from None
        # Handle authentication/invalid key errors
        err_str = str(exc).lower()
        if "api_key" in err_str or "unauthorized" in err_str or "401" in err_str or "403" in err_str:
            raise AICoachError("Gemini API key authentication failed. Please check your API key.") from None

        raise AIGenerationError(f"Gemini API request failed with primary model ({primary_model}).") from None


def _parse_and_validate_response(response: Any, schema: type = FitnessPlan) -> dict:
    """Extract, parse, and validate Gemini response using Pydantic.

    Args:
        response: Response object from Gemini SDK.
        schema: Target Pydantic model class.

    Returns:
        Validated plan as a Python dictionary via model_dump().

    Raises:
        AIValidationError: If JSON structure or schema validation fails.
    """
    # 1. Direct SDK parsed object check
    if hasattr(response, "parsed") and response.parsed is not None:
        try:
            if isinstance(response.parsed, schema):
                return response.parsed.model_dump()
            elif isinstance(response.parsed, dict):
                validated = schema.model_validate(response.parsed)
                return validated.model_dump()
        except ValidationError as val_err:
            raise AIValidationError(f"Structured response validation failed: {val_err}") from None

    # 2. Text response fallback parsing
    if not hasattr(response, "text") or not response.text:
        raise AIValidationError("Gemini returned an empty response.")

    raw_text = response.text.strip()
    
    # Strip markdown code block wrappers if present (e.g. ```json ... ```)
    if raw_text.startswith("```"):
        lines = raw_text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        raw_text = "\n".join(lines).strip()

    try:
        validated_plan = schema.model_validate_json(raw_text)
        return validated_plan.model_dump()
    except ValidationError as val_err:
        logger.error(f"Pydantic validation error: {val_err}")
        raise AIValidationError(f"Invalid plan format received from Gemini: {val_err.error_count()} errors found.") from None
    except json.JSONDecodeError as json_err:
        raise AIValidationError(f"Failed to parse Gemini output as JSON: {json_err}") from None


# ============================================================================
# PUBLIC FUNCTIONS
# ============================================================================

def generate_fitness_plan(api_key: str, safe_profile: dict) -> dict:
    """Generate a personalized weekly fitness plan using Google Gemini API.

    Args:
        api_key: User or environment Gemini API Key.
        safe_profile: Dictionary containing user profile details:
            - fitness_level (str)
            - minutes_per_session (int)
            - goals (list[str])
            - injuries (list[str])
            - resources (list[str])
            - availability (list[str])

    Returns:
        dict: Validated fitness plan structure:
            {
                "week_goal": str,
                "safety_note": str,
                "sessions": [
                    {
                        "day_of_week": str,
                        "focus": str,
                        "estimated_duration_minutes": int,
                        "exercises": [
                            {
                                "name": str,
                                "sets": int,
                                "reps_or_duration": str,
                                "notes": str
                            }
                        ]
                    }
                ]
            }

    Raises:
        AICoachError: For missing key, authentication failure, or general coach errors.
        AIRateLimitError: When API rate limit/quota is exhausted.
        AIValidationError: If returned model fails Pydantic schema validation.
    """
    key = _resolve_api_key(api_key)
    prompt = build_generation_prompt(safe_profile)
    response = _call_gemini_with_fallback(key, prompt, FitnessPlan)
    validated_dict = _parse_and_validate_response(response, FitnessPlan)
    return validated_dict


def adapt_fitness_plan(
    api_key: str,
    safe_profile: dict,
    current_plan: dict,
    feedback: str
) -> dict:
    """Adapt an existing fitness plan based on user feedback using Google Gemini API.

    Args:
        api_key: User or environment Gemini API Key.
        safe_profile: Dictionary containing user profile constraints.
        current_plan: Existing validated fitness plan dictionary.
        feedback: Text description of user experience, difficulties, or requested changes.

    Returns:
        dict: Adapted fitness plan with identical FitnessPlan schema.

    Raises:
        AICoachError: For missing key, authentication failure, or general coach errors.
        AIRateLimitError: When API rate limit/quota is exhausted.
        AIValidationError: If adapted plan fails schema validation.
    """
    key = _resolve_api_key(api_key)
    if not feedback or not feedback.strip():
        raise AICoachError("User feedback string is required to adapt plan.")

    prompt = build_adaptation_prompt(safe_profile, current_plan, feedback)
    response = _call_gemini_with_fallback(key, prompt, FitnessPlan)
    adapted_dict = _parse_and_validate_response(response, FitnessPlan)
    return adapted_dict


def generate_motivation(api_key: str, safe_profile: dict, progress: dict) -> str:
    """Optional helper: Generate an encouraging motivational message for the user.

    Args:
        api_key: User or environment Gemini API Key.
        safe_profile: User profile dictionary.
        progress: User workout progress or session completion logs.

    Returns:
        str: Brief inspirational text message.
    """
    key = _resolve_api_key(api_key)
    prompt = build_motivation_prompt(safe_profile, progress)

    _check_dependencies()
    primary_model = os.environ.get("GEMINI_MODEL", DEFAULT_PRIMARY_MODEL)
    client = genai.Client(api_key=key)

    try:
        config = types.GenerateContentConfig(
            system_instruction="You are FitMind AI, an encouraging and empowering fitness coach.",
            temperature=0.7,
        )
        response = client.models.generate_content(
            model=primary_model,
            contents=prompt,
            config=config,
        )
        return response.text.strip() if hasattr(response, "text") and response.text else "Keep pushing forward! Every workout counts towards your goal."
    except Exception as exc:
        logger.warning(f"Motivational message generation failed: {exc}")
        return "Keep pushing forward! Every small step brings you closer to your fitness goals."
