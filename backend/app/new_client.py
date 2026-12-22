"""What a new client starts with when its industry is already known (imported questionnaire, new
client in a matter). In the form the same happens when an industry is chosen (SettingsSection.tsx)."""

from __future__ import annotations

from typing import Any

from .modules.training_fund import load_training_fund_config


def industry_training_fund(industry: str | None) -> bool:
    """The industry order sets a personal training fund rate (training-fund/SKILL.md §Toggle)."""
    config = load_training_fund_config().get(industry or "")
    return bool(config and (config.employer_rate or config.tiers_by_seniority))


def right_toggles(industry: str | None) -> dict[str, dict[str, Any]]:
    """The rights a new client claims: as createEmptyInput in the form, training fund by industry."""
    return {
        **{right: {"enabled": True} for right in ("overtime", "holidays", "severance", "travel")},
        "training_fund": {"enabled": industry_training_fund(industry)},
    }
