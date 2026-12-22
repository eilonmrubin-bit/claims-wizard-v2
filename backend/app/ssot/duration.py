"""Duration: the common type of every period."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Duration:
    """Duration with multiple representations.

    Numeric values are computed by the module creating the period.
    Display string is filled by the Duration formatter in Phase 4.
    """
    days: int = 0
    months_decimal: Decimal = Decimal("0")
    years_decimal: Decimal = Decimal("0")
    months_whole: int = 0
    days_remainder: int = 0
    years_whole: int = 0
    months_remainder: int = 0
    display: str = ""  # Filled by Phase 4 formatter
