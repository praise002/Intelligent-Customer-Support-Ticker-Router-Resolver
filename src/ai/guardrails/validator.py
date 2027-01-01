import re
from dataclasses import dataclass

from src.ai.guardrails.config import RULES


@dataclass
class InputValidation:
    safe: bool
    reason: str | None = None
    category: str | None = None


def validate_input(subject: str, description: str) -> InputValidation:
    text = f"{subject}\n{description}"
    for category, pattern, flags in RULES:
        if re.search(pattern, text, flags):
            return InputValidation(
                safe=False,
                reason=f"{category} pattern matched",
                category=category,
            )
    return InputValidation(safe=True)
