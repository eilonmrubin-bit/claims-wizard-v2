"""Wage-delay compensation (פיצויי הלנת שכר) in the statement of claim: wording only.

Which components carry delay compensation that is not time-barred is computed in the limitation
phase (app/modules/wage_delay.py, limitation_results.wage_delay); the claim only reads it.
A time-barred delay claim keeps interest and linkage (§18א): every line still ends with
"בתוספת ריבית והצמדה כדין".
"""

from __future__ import annotations

from typing import Any

WAGE_SUFFIX = " ו/או הלנת שכר"
SEVERANCE_SUFFIX = " ו/או הלנת פיצויי פיטורים"


def delay_kind(ssot: dict, rid: str) -> str | None:
    """"wage" / "severance" when the component carries delay compensation that is not
    time-barred on the filing date, else None (interest and linkage only)."""
    wd: Any = (ssot.get("limitation_results") or {}).get("wage_delay") or {}
    return (wd.get("per_right") or {}).get(rid)
