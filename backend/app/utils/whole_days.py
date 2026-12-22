"""Whole days in a proportional share of days ("חלק של יום לא יובא במנין")."""

import math
from decimal import Decimal

# A share is kept in 28 digits, so exactly 9 days can be held as 8.999...: that residue is not a
# missing part of a day. Far below any real part of a day (the smallest is 1 / several hundred).
_DIGITS_RESIDUE = Decimal("1e-12")


def whole_days(days: Decimal) -> Decimal:
    """days rounded DOWN to whole days."""
    return Decimal(math.floor(days + _DIGITS_RESIDUE))
