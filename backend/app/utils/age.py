"""The worker's birthday, from the full date when it was entered and otherwise from the year alone."""

from __future__ import annotations

from datetime import date


def worker_birthday(birth_year: int | None, birth_date: date | None = None) -> date | None:
    """The full birth date when known; else 1 January of the birth year (ssot SKILL, birth_date);
    None when neither was entered."""
    if birth_date is not None:
        return birth_date
    return date(birth_year, 1, 1) if birth_year else None


def date_of_age(birthday: date | None, age: int) -> date | None:
    """The day the worker turns `age` (born on 29 February: 1 March in a common year)."""
    if birthday is None:
        return None
    try:
        return birthday.replace(year=birthday.year + age)
    except ValueError:
        return date(birthday.year + age, 3, 1)


def under_18(birthday: date | None, day: date) -> bool:
    """Not yet 18 on the day; from the 18th birthday (that day included), or with no birthday, False."""
    return birthday is not None and day < date_of_age(birthday, 18)
