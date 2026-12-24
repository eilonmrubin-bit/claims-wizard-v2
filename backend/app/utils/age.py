"""The worker's birthday, from the full date when it was entered and otherwise from the year alone."""

from __future__ import annotations

from datetime import date


def worker_birthday(birth_year: int | None, birth_date: date | None = None) -> date | None:
    """The full birth date when known; else 1 January of the birth year (ssot SKILL, birth_date);
    None when neither was entered."""
    if birth_date is not None:
        return birth_date
    return date(birth_year, 1, 1) if birth_year else None


def under_18(birthday: date | None, day: date) -> bool:
    """Not yet 18 on the day; from the 18th birthday (that day included), or with no birthday, False."""
    if birthday is None:
        return False
    return day.year - birthday.year - ((day.month, day.day) < (birthday.month, birthday.day)) < 18
