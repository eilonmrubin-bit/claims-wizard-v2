"""Overtime calculation configuration.

All thresholds are configurable per the skill requirement.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass
class OTConfig:
    """Configuration for overtime calculation.

    All thresholds can be overridden by the user from the UI.
    """

    # Weekly threshold (סף שבועי)
    weekly_cap: Decimal = Decimal("42")

    # Daily thresholds by week type
    threshold_5day: Decimal = Decimal("8.4")  # סף יומי בשבוע 5 ימים
    threshold_6day: Decimal = Decimal("8.0")  # סף יומי בשבוע 6 ימים

    # Special thresholds
    threshold_eve_rest: Decimal = Decimal("7.0")  # סף ערב מנוחה
    threshold_night: Decimal = Decimal("7.0")  # סף משמרת לילה

    # Tier configuration
    tier1_max_hours: Decimal = Decimal("2")  # שעות מקסימום ב-Tier 1

    # Night shift definition
    night_start_hour: int = 22  # Start of night band
    night_end_hour: int = 6  # End of night band
    night_min_hours: Decimal = Decimal("2")  # Minimum hours in band to qualify

    # Rates an industry order raises above the law (SKILL §Industry Overrides)
    rest_regular_rate: Decimal = Decimal("1.5")  # regular hours in the rest window (agriculture: 1.75, metal over 20 workers: 2)
    # A Friday worked in a five-day workplace: every hour outside the rest window (agriculture: 1.5)
    friday_5day_rate: Decimal | None = None

    # A worker under 18 (SKILL §Under 18): the thresholds of every day before the 18th birthday
    youth: OTConfig | None = None
    adult_from: date | None = None

    def on(self, day: date | None) -> OTConfig:
        """The thresholds that apply on a day: the youth ones before the 18th birthday."""
        if self.youth is None or self.adult_from is None or day is None or day >= self.adult_from:
            return self
        return self.youth


# Default configuration
DEFAULT_CONFIG = OTConfig()
