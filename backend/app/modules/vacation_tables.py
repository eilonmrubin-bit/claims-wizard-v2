"""The vacation days by law and by industry order, and their lookup (docs/skills/vacation/SKILL.md
§Entitlement Tables, §Statutory Floor, §Under 18)."""

# =============================================================================
# Entitlement Tables (from SKILL.md)
# =============================================================================

# Format: (min_seniority_years, max_seniority_years_inclusive, days_6day, days_5day)
VACATION_DAYS_TABLES: dict[str, list[tuple[int, int, int, int]]] = {
    "general": [
        (1, 5, 14, 12), (6, 6, 16, 14), (7, 7, 18, 15),
        (8, 8, 19, 16), (9, 9, 20, 17), (10, 10, 21, 18),
        (11, 11, 22, 19), (12, 12, 23, 20), (13, 999, 24, 20),
    ],
    "construction": [
        (1, 2, 12, 10), (3, 3, 13, 11), (4, 4, 16, 14),
        (5, 5, 18, 15), (6, 7, 19, 17), (8, 8, 19, 17),
        (9, 999, 26, 23),
    ],
    "construction_55plus": [
        # Replaces "construction" rows for seniority >= 11 when worker is age 55+
        (11, 999, 28, 24),
    ],
    "agriculture": [
        (1, 3, 12, 12), (4, 6, 16, 16), (7, 9, 20, 20),
        (10, 10, 24, 24), (11, 999, 26, 26),
    ],
    "cleaning": [
        (1, 2, 12, 10), (3, 4, 13, 11), (5, 5, 15, 13),
        (6, 6, 20, 18), (7, 8, 21, 19), (9, 999, 26, 23),
    ],
    # Metal 2004 (Y.P. 5332, ch. 6 D) and garages 1995 (Y.P. 4364, ch. 11): plant seniority
    "metal": [
        (1, 2, 12, 10), (3, 4, 13, 11), (5, 5, 14, 12),
        (6, 8, 19, 17), (9, 999, 26, 23),
    ],
    "garages": [
        (1, 2, 12, 10), (3, 4, 13, 11), (5, 5, 14, 12),
        (6, 8, 19, 17), (9, 999, 26, 23),
    ],
    # Wood 1985 (Y.P. 3292): both orders give one column (no week-type split)
    "wood": [
        (1, 2, 12, 12), (3, 4, 13, 13), (5, 5, 14, 14),
        (6, 8, 19, 19), (9, 999, 26, 26),
    ],
    "wood_large": [
        (1, 2, 12, 12), (3, 4, 13, 13), (5, 5, 14, 14),
        (6, 8, 19, 19), (9, 999, 26, 26),
    ],
    # Metal >20 workers: order 1979 (CA 7052/78, Y.P. 2543 p. 1640) §3, work days, one column
    # (user 20.12.2026, Nevo)
    "metal_large": [
        (1, 2, 12, 12), (3, 4, 13, 13), (5, 5, 14, 14),
        (6, 8, 19, 19), (9, 999, 26, 26),
    ],
    # Halls 2008 (order to CA 7014/2006, §36): the metal table, by seniority at the employer
    "halls": [
        (1, 2, 12, 10), (3, 4, 13, 11), (5, 5, 14, 12),
        (6, 8, 19, 17), (9, 999, 26, 23),
    ],
    # Gardening: the agriculture order 2001 covers "גננות נוי ומשתלות"
    "gardening": [
        (1, 3, 12, 12), (4, 6, 16, 16), (7, 9, 20, 20),
        (10, 10, 24, 24), (11, 999, 26, 26),
    ],
}

# A worker under 18 (user 24.12.2026, Nevo): Youth Labour Law §27(א), 18 calendar days a year instead
# of the law's first tier = these work days, whatever the seniority or the industry order (§Under 18)
YOUTH_DAYS = {"six_day": 16, "five_day": 14}


def _lookup_base_days(
    industry: str,
    seniority_years: int,
    week_type: str,
    is_55_plus: bool = False,
    employer_seniority_years: int | None = None,
    is_minor: bool = False,
) -> int:
    """Look up base vacation days: the higher of the industry table and the law.

    The annual leave law (general table, seniority at this employer) is a floor:
    an industry table never gives fewer days than the law (vacation/SKILL.md §Statutory Floor).

    Args:
        industry: general | construction | agriculture | cleaning | metal | wood | wood_large | garages | gardening | halls
        seniority_years: Years of seniority for the industry table (1-based)
        week_type: "five_day" | "six_day"
        is_55_plus: For construction, whether worker is 55+ and seniority >= 11
        employer_seniority_years: Years at this employer (1-based) for the statutory
            table; defaults to seniority_years
        is_minor: under 18, at least the days of the Youth Labour Law
    """
    industry_days = _lookup_table_days(industry, seniority_years, week_type, is_55_plus)
    if is_minor:
        industry_days = max(industry_days, YOUTH_DAYS[week_type])
    if industry == "general":
        return industry_days
    law_years = employer_seniority_years if employer_seniority_years is not None else seniority_years
    statutory_days = _lookup_table_days("general", law_years, week_type, False)
    return max(industry_days, statutory_days)


def _lookup_table_days(
    industry: str,
    seniority_years: int,
    week_type: str,
    is_55_plus: bool = False,
) -> int:
    """Look up base vacation days from a single industry table."""
    # Determine which table to use
    if industry == "construction" and is_55_plus and seniority_years >= 11:
        table = VACATION_DAYS_TABLES.get("construction_55plus", [])
    else:
        table = VACATION_DAYS_TABLES.get(industry, VACATION_DAYS_TABLES["general"])

    for min_y, max_y, days_6, days_5 in table:
        if min_y <= seniority_years <= max_y:
            return days_6 if week_type == "six_day" else days_5

    # Fallback to last row
    if table:
        _, _, days_6, days_5 = table[-1]
        return days_6 if week_type == "six_day" else days_5

    return 12  # Default fallback
