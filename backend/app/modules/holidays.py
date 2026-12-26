"""Holiday pay (דמי חגים) calculation module.

Calculates holiday pay entitlement based on Israeli labor law.

See docs/skills/holidays/SKILL.md for complete documentation.
"""

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Callable

from app.ssot import (
    HolidayTempPayMonth,
    RestDay,
    WeekType,
    HolidayEntry,
    HolidayYearResult,
    HolidaysResult,
)


# Holiday names mapping
HOLIDAY_NAMES = {
    "rosh_hashana_1": "ראש השנה א'",
    "rosh_hashana_2": "ראש השנה ב'",
    "yom_kippur": "יום כיפור",
    "sukkot": "סוכות",
    "shmini_atzeret": "שמיני עצרת",
    "pesach": "פסח",
    "pesach_7": "שביעי של פסח",
    "yom_haatzmaut": "יום העצמאות",
    "shavuot": "שבועות",
}


def is_worked_holiday(holiday_id: str, year: int, worked_all: bool,
                      worked_holidays: list[str] | None, exceptions: list) -> bool:
    """The worker worked on this holiday in this calendar year (holidays/SKILL.md §Which Holidays).

    With a list of holidays: the year's exception, else the list. Without one: all or none.
    """
    if worked_holidays is None:
        return worked_all
    for x in exceptions:
        if x.year == year and x.holiday_id == holiday_id:
            return x.worked
    return holiday_id in worked_holidays


# Day of week names
DAY_NAMES = {
    0: "Sunday",
    1: "Monday",
    2: "Tuesday",
    3: "Wednesday",
    4: "Thursday",
    5: "Friday",
    6: "Saturday",
}

@dataclass(frozen=True)
class HolidayIndustryRules:
    """Holiday rules of an industry's extension order (holidays/SKILL.md §Industry Rules).

    extra_day: 1 extra day a year with no date ("יום בחירה"): construction (election day)
        and the orders that give "9 + a day of the worker's choice".
    gate: "months" = N months of seniority at this employer, no retroactivity (default 3);
        "work_days" = N actual work days, then retroactive from the start of employment;
        "none" = from the first day.
    pay_on_rest_day: the order pays a holiday that falls on the rest day (and on the eve
        of rest in a 5-day week) too.
    may_day: 1 May is a paid holiday (wood, up to 20 workers).
    extra_day_daily_only: the order gives the day of choice to a worker paid by the day; none for
        the time on a monthly wage (user decision 26.12.2026: metal up to 20, wood above 20).
    temp_pay_rate: share of the monthly wage paid instead of holidays before the gate
        (agriculture/gardening temporary worker: 2%).
    seniority_basis: what the "months" gate counts: "employer" (seniority at this employer,
        reset by a break > 6 months) or "industry" (seniority in the industry, never resets:
        construction order 2015 §41(b), user decision 11.12.2026).
    """
    extra_day: bool = False
    gate: str = "months"
    gate_count: int = 3
    pay_on_rest_day: bool = False
    may_day: bool = False
    extra_day_daily_only: bool = False
    temp_pay_rate: Decimal | None = None
    seniority_basis: str = "employer"


HOLIDAY_INDUSTRY_RULES: dict[str, HolidayIndustryRules] = {
    "general": HolidayIndustryRules(),
    "cleaning": HolidayIndustryRules(),
    # Construction 2015 §41(b): 3 months of seniority "in the industry in Israel"
    "construction": HolidayIndustryRules(extra_day=True, seniority_basis="industry"),
    # Metal 2004 (Y.P. 5332, ch. 6 C): 9 + a day of choice, after 3 months, not on the rest day
    "metal": HolidayIndustryRules(extra_day=True, extra_day_daily_only=True),
    # Garages 1995 (Y.P. 4364, ch. 10): 9 + the worker's choice, after 3 months, also on Shabbat
    "garages": HolidayIndustryRules(extra_day=True, pay_on_rest_day=True),
    # Wood 1985, >20 workers (CA 7153/85): 10 days from the first day, also on Shabbat
    "wood_large": HolidayIndustryRules(extra_day=True, gate="none", gate_count=0, pay_on_rest_day=True,
                                       extra_day_daily_only=True),
    # Metal >20 workers: industry order 1973 §16 (unchanged by the 1979 order): 9 + a day of
    # the workers' choice, after 3 months at the plant, also on Shabbat (user 20.12.2026)
    "metal_large": HolidayIndustryRules(extra_day=True, pay_on_rest_day=True),
    # Wood 1985, up to 20 workers (CA 7137/85 §13): 9 + 1 May (not on Shabbat), after 75
    # actual work days, retroactive
    "wood": HolidayIndustryRules(gate="work_days", gate_count=75, may_day=True),
    # Agriculture 2001 §28 (gardening is in its scope): permanent annual worker 10 days a
    # year, also on Shabbat; the first 6 months (temporary worker) 2% of the regular wage
    "agriculture": HolidayIndustryRules(extra_day=True, gate_count=6, pay_on_rest_day=True,
                                        temp_pay_rate=Decimal("0.02")),
    "gardening": HolidayIndustryRules(extra_day=True, gate_count=6, pay_on_rest_day=True,
                                      temp_pay_rate=Decimal("0.02")),
    # Halls 2008 §30-§33: 9 days after 3 months, not on Shabbat = the general rules
    "halls": HolidayIndustryRules(),
}


def get_industry_rules(industry: str) -> HolidayIndustryRules:
    """Holiday rules of an industry; unknown → general."""
    return HOLIDAY_INDUSTRY_RULES.get(industry, HOLIDAY_INDUSTRY_RULES["general"])


MAY_DAY_NAME = "1 במאי"
MAY_DAY_COUNTED = "חל באותו יום עם יום העצמאות, ומשולם יום חג אחד"


@dataclass
class HolidayDate:
    """Holiday date from static data."""
    holiday_id: str
    name: str
    hebrew_date: str
    gregorian_date: date


# Module-level cache for holiday data
_holiday_cache: dict[int, list[HolidayDate]] | None = None


def _load_holiday_data(data_path: Path | None = None) -> dict[int, list[HolidayDate]]:
    """Load holiday dates from CSV file, grouped by year."""
    global _holiday_cache

    if _holiday_cache is not None:
        return _holiday_cache

    if data_path is None:
        data_path = Path(__file__).parent.parent.parent / "data" / "holiday_dates.csv"

    holidays_by_year: dict[int, list[HolidayDate]] = {}

    with open(data_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            year = int(row["year"])
            holiday_id = row["holiday_id"]

            holiday = HolidayDate(
                holiday_id=holiday_id,
                name=HOLIDAY_NAMES.get(holiday_id, holiday_id),
                hebrew_date=row["hebrew_date"],
                gregorian_date=date.fromisoformat(row["gregorian_date"]),
            )

            if year not in holidays_by_year:
                holidays_by_year[year] = []
            holidays_by_year[year].append(holiday)

    _holiday_cache = holidays_by_year
    return holidays_by_year


def _clear_holiday_cache():
    """Clear holiday cache (for testing)."""
    global _holiday_cache
    _holiday_cache = None


def get_holiday_dates(year: int, data_path: Path | None = None) -> list[HolidayDate]:
    """Get all holiday dates for a given year."""
    holidays_by_year = _load_holiday_data(data_path)
    return holidays_by_year.get(year, [])


def _get_day_of_week(d: date) -> int:
    """Get day of week (0=Sunday, 6=Saturday)."""
    # Python weekday(): 0=Monday, 6=Sunday
    # Convert to 0=Sunday, 6=Saturday
    return (d.weekday() + 1) % 7


def _rest_day_to_dow(rest_day: RestDay) -> int:
    """Convert RestDay enum to day of week number."""
    if rest_day == RestDay.SATURDAY:
        return 6
    elif rest_day == RestDay.FRIDAY:
        return 5
    elif rest_day == RestDay.SUNDAY:
        return 0
    return 6  # Default to Saturday


def _get_eve_of_rest(rest_day: RestDay) -> int:
    """Get the day of week that is eve of rest."""
    if rest_day == RestDay.SATURDAY:
        return 5  # Friday
    elif rest_day == RestDay.FRIDAY:
        return 4  # Thursday
    elif rest_day == RestDay.SUNDAY:
        return 6  # Saturday
    return 5  # Default to Friday


def calculate_year_entitlement(
    year: int,
    rest_day: RestDay,
    is_employed_on_date: Callable[[date], bool],
    get_week_type: Callable[[date], WeekType],
    get_daily_salary: Callable[[date], Decimal],
    get_max_daily_salary_in_year: Callable[[int], Decimal],
    seniority_eligibility_date: date | None,
    is_employed_in_year: Callable[[int], bool],
    data_path: Path | None = None,
    election_day_eligible: bool = True,
    is_monthly_excluded: Callable[[date], bool] | None = None,
    is_before_seniority: Callable[[date], bool] | None = None,
    pay_on_rest_day: bool = False,
    may_day: bool = False,
    gate_reason: str = "טרם השלמת 3 חודשי ותק",
    is_pattern_work_date: Callable[[date], bool] | None = None,
    is_seven_day_week: Callable[[date], bool] | None = None,
) -> HolidayYearResult:
    """Calculate holiday entitlement for a single calendar year.

    Args:
        year: The calendar year
        rest_day: Worker's rest day
        is_employed_on_date: Function to check if worker was employed on a date
        get_week_type: Function to get week type (5/6) for a date
        get_daily_salary: Function to get salary_daily for a date
        get_max_daily_salary_in_year: Function to get max salary_daily in a year
        seniority_eligibility_date: Date when worker became eligible for holidays (None if never)
        is_employed_in_year: Function to check if at least 1 daily_record exists in the year
        data_path: Optional path to holiday CSV

    Returns:
        HolidayYearResult with entitlement details
    """
    result = HolidayYearResult(
        year=year,
        holidays=[],
        election_day_entitled=False,
        total_entitled_days=0,
        total_claim=Decimal("0"),
    )

    # Step 0: If no seniority eligibility — no entitlement at all
    if seniority_eligibility_date is None:
        return result

    # Step 1: Get holiday dates for this year
    holidays = list(get_holiday_dates(year, data_path))
    if may_day:
        holidays.append(HolidayDate("may_day", MAY_DAY_NAME, "", date(year, 5, 1)))
        holidays.sort(key=lambda h: h.gregorian_date)

    # Independence Day on 1 May (2025, 2036): one lost day, one holiday paid (user decision 26.12.2026)
    may_day_counted = any(h.holiday_id != "may_day" and h.gregorian_date == date(year, 5, 1) for h in holidays)

    rest_dow = _rest_day_to_dow(rest_day)
    eve_of_rest_dow = _get_eve_of_rest(rest_day)

    total_claim = Decimal("0")
    entitled_count = 0

    # Step 2-3: Process each holiday
    for h in holidays:
        dow = _get_day_of_week(h.gregorian_date)
        employed = is_employed_on_date(h.gregorian_date)

        # Check if holiday is before seniority eligibility date
        # After a break longer than 6 months the gate applies again (holidays/SKILL.md)
        before_seniority = (
            is_before_seniority(h.gregorian_date) if is_before_seniority is not None
            else h.gregorian_date < seniority_eligibility_date
        )

        # Get week type for this specific holiday (None if not employed)
        week_type = get_week_type(h.gregorian_date) if employed else None

        is_rest = dow == rest_dow
        is_eve = dow == eve_of_rest_dow

        # Determine exclusion
        excluded = False
        exclude_reason = None

        if not employed:
            excluded = True
            exclude_reason = "לא הועסק בתאריך החג"
        elif before_seniority:
            excluded = True
            exclude_reason = gate_reason
        elif h.holiday_id == "may_day" and may_day_counted:
            excluded = True
            exclude_reason = MAY_DAY_COUNTED
        elif is_rest and not pay_on_rest_day and not (is_seven_day_week and is_seven_day_week(h.gregorian_date)):
            # a seven-day worker works on his rest day too, whichever day it is, so a holiday on it
            # is a work day he lost (user, 24.12.2026)
            excluded = True
            exclude_reason = "חג שחל ביום המנוחה"
        elif week_type == WeekType.FIVE_DAY and is_eve and not pay_on_rest_day:
            # pay_on_rest_day: the order pays a holiday on the rest day / eve of rest too
            excluded = True
            exclude_reason = "חג שחל בערב מנוחה (שבוע 5 ימים)"
        elif (not pay_on_rest_day and is_pattern_work_date is not None
              and not is_pattern_work_date(h.gregorian_date)):
            # A holiday on a day the worker does not work by his pattern is not paid, in every
            # pattern type (user decision 16.12.2026); orders that pay a holiday on the rest
            # day pay it on any day (pay_on_rest_day)
            excluded = True
            exclude_reason = "חג שחל ביום שאינו יום עבודה לפי הדפוס"
        elif is_monthly_excluded is not None and is_monthly_excluded(h.gregorian_date):
            excluded = True
            exclude_reason = "עובד בשכר חודשי: דמי החג כלולים בשכר החודשי"

        entitled = employed and not before_seniority and not excluded

        # Get day value if entitled
        day_value = None
        claim_amount = None
        if entitled:
            day_value = get_daily_salary(h.gregorian_date)
            claim_amount = day_value
            total_claim += claim_amount
            entitled_count += 1

        entry = HolidayEntry(
            name=h.name,
            hebrew_date=h.hebrew_date,
            gregorian_date=h.gregorian_date,
            employed_on_date=employed,
            before_seniority=before_seniority,
            day_of_week=DAY_NAMES[dow],
            week_type=week_type,
            is_rest_day=is_rest,
            is_eve_of_rest=is_eve,
            excluded=excluded,
            exclude_reason=exclude_reason,
            entitled=entitled,
            day_value=day_value,
            claim_amount=claim_amount,
        )
        result.holidays.append(entry)

    # Step 4: Election / choice day (construction and the orders with "9 + a day of choice")
    # Entitled if: (a) industry grants it, (b) seniority gate passed before end of year,
    # AND (c) at least 1 daily_record in this year
    year_end = date(year, 12, 31)
    election_day_entitled = (
        election_day_eligible
        and seniority_eligibility_date <= year_end
        and is_employed_in_year(year)
    )

    if election_day_entitled:
        result.election_day_entitled = True
        election_day_value = get_max_daily_salary_in_year(year)
        result.election_day_value = election_day_value
        entitled_count += 1
        total_claim += election_day_value

    result.total_entitled_days = entitled_count
    result.total_claim = total_claim

    return result


def calculate_all_years(
    start_year: int,
    end_year: int,
    rest_day: RestDay,
    is_employed_on_date: Callable[[date], bool],
    get_week_type: Callable[[date], WeekType],
    get_daily_salary: Callable[[date], Decimal],
    get_max_daily_salary_in_year: Callable[[int], Decimal],
    seniority_eligibility_date: date | None,
    is_employed_in_year: Callable[[int], bool],
    data_path: Path | None = None,
    election_day_eligible: bool = True,
    is_monthly_excluded: Callable[[date], bool] | None = None,
    is_before_seniority: Callable[[date], bool] | None = None,
    pay_on_rest_day: bool = False,
    may_day: bool = False,
    gate_reason: str = "טרם השלמת 3 חודשי ותק",
    is_pattern_work_date: Callable[[date], bool] | None = None,
    is_seven_day_week: Callable[[date], bool] | None = None,
) -> HolidaysResult:
    """Calculate holiday entitlement for all years in employment period.

    Args:
        start_year: First calendar year of employment
        end_year: Last calendar year of employment
        rest_day: Worker's rest day
        is_employed_on_date: Function to check if worker was employed on a date
        get_week_type: Function to get week type (5/6) for a date
        get_daily_salary: Function to get salary_daily for a date
        get_max_daily_salary_in_year: Function to get max salary_daily in a year
        seniority_eligibility_date: Date when worker became eligible for holidays (None if never)
        is_employed_in_year: Function to check if at least 1 daily_record exists in the year
        data_path: Optional path to holiday CSV

    Returns:
        HolidaysResult with all years
    """
    result = HolidaysResult(
        seniority_eligibility_date=seniority_eligibility_date,
        per_year=[],
        grand_total_days=0,
        grand_total_claim=Decimal("0"),
    )

    for year in range(start_year, end_year + 1):
        year_result = calculate_year_entitlement(
            year=year,
            rest_day=rest_day,
            is_employed_on_date=is_employed_on_date,
            get_week_type=get_week_type,
            get_daily_salary=get_daily_salary,
            get_max_daily_salary_in_year=get_max_daily_salary_in_year,
            seniority_eligibility_date=seniority_eligibility_date,
            is_employed_in_year=is_employed_in_year,
            data_path=data_path,
            election_day_eligible=election_day_eligible,
            is_monthly_excluded=is_monthly_excluded,
            is_before_seniority=is_before_seniority,
            pay_on_rest_day=pay_on_rest_day,
            may_day=may_day,
            gate_reason=gate_reason,
            is_pattern_work_date=is_pattern_work_date,
            is_seven_day_week=is_seven_day_week,
        )
        result.per_year.append(year_result)
        result.grand_total_days += year_result.total_entitled_days
        result.grand_total_claim += year_result.total_claim

    return result


def add_temp_worker_pay(
    result: HolidaysResult,
    monthly_wages: dict[tuple[int, int], Decimal],
    is_before_gate: Callable[[date], bool],
    rate: Decimal,
) -> None:
    """Temporary worker's pay instead of holidays (agriculture order 2001 §28(c)).

    Every month that starts before the holiday gate (the first 6 months) adds
    rate × the month's regular wage (full-time monthly salary × job scope) to its year.
    """
    by_year = {yr.year: yr for yr in result.per_year}
    for (y, m), wage in sorted(monthly_wages.items()):
        if y not in by_year or not is_before_gate(date(y, m, 1)):
            continue
        amount = wage * rate
        yr = by_year[y]
        yr.temp_pay_months.append(HolidayTempPayMonth(
            month=(y, m), monthly_wage=wage, rate=rate, amount=amount,
        ))
        yr.temp_pay_total += amount
        yr.total_claim += amount
        result.grand_total_claim += amount
