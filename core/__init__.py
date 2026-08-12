"""FitMind AI Core Module Package."""

from core.ai_coach import (
    generate_fitness_plan,
    adapt_fitness_plan,
    generate_motivation,
    AICoachError,
    AIGenerationError,
    AIRateLimitError,
    AIValidationError,
    Exercise,
    WorkoutSession,
    FitnessPlan,
)

__all__ = [
    "generate_fitness_plan",
    "adapt_fitness_plan",
    "generate_motivation",
    "AICoachError",
    "AIGenerationError",
    "AIRateLimitError",
    "AIValidationError",
    "Exercise",
    "WorkoutSession",
    "FitnessPlan",
]
