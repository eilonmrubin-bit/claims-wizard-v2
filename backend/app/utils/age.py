"""The worker's birthday, from the full date when it was entered and otherwise from the year alone."""

from __future__ import annotations

from datetime import date


def worker_birthday(birth_year: int | None, birth_date: date | None = None) -> date | None:
    """The full birth date when known; else 1 January of the birth year (ssot SKILL, birth_date);
    None when neither was entered."""
    if birth_date is not None:
        return birth_date
    return date(birth_year, 1, 1) if birth_year else None
