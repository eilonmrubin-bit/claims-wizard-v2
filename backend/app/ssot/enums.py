"""The fixed values (enums) used across the layers."""

from enum import Enum


class SalaryType(str, Enum):
    HOURLY = "hourly"
    DAILY = "daily"
    MONTHLY = "monthly"
    PER_SHIFT = "per_shift"


class NetOrGross(str, Enum):
    NET = "net"
    GROSS = "gross"


class RestDay(str, Enum):
    SATURDAY = "saturday"
    FRIDAY = "friday"
    SUNDAY = "sunday"


class HolidayEveWork(str, Enum):
    """Work on a holiday eve that is a pattern work day (user decision 12.12.2026)."""
    AS_EVE_OF_REST = "as_eve_of_rest"  # the hours of the eve-of-rest day (Friday) of that week; none there = no work
    REGULAR = "regular"                # the pattern of that weekday, unchanged
    NONE = "none"                      # did not work on the eve


class District(str, Enum):
    JERUSALEM = "jerusalem"
    TEL_AVIV = "tel_aviv"
    HAIFA = "haifa"
    SOUTH = "south"
    GALIL = "galil"


class SeniorityMethod(str, Enum):
    PRIOR_PLUS_PATTERN = "prior_plus_pattern"
    TOTAL_PLUS_PATTERN = "total_plus_pattern"
    MATASH_PDF = "matash_pdf"


class TerminationReason(str, Enum):
    FIRED = "fired"  # פוטר
    RESIGNED_AS_FIRED = "resigned_as_fired"  # התפטר בדין מפוטר
    RESIGNED = "resigned"  # התפטר
    # Work stopped by outside constraints, not by the worker or employer (e.g. war).
    # Severance as for resigned: the order's contributions only (user, 15.12.2026)
    OTHER_STOP = "other_stop"  # הפסקת עבודה אחרת


class SeverancePath(str, Enum):
    SECTION_14_HOLDS = "section_14_holds"  # PATH A
    SECTION_14_FALLS = "section_14_falls"  # PATH B
    CONTRIBUTIONS = "contributions"  # PATH C (resigned)


class Section14Status(str, Enum):
    HOLDS = "holds"
    FALLS = "falls"


class LastSalaryMethod(str, Enum):
    LAST_SALARY = "last_salary"  # the last wage, for the whole employment
    BEFORE_REDUCTION = "before_reduction"  # and before a reduction, the wage on its eve


class SeveranceLimitationType(str, Enum):
    NONE = "none"
    GENERAL = "general"


class DaySegmentType(str, Enum):
    REGULAR = "regular"
    EVE_OF_REST = "eve_of_rest"
    REST = "rest"


class WeekType(int, Enum):
    FIVE_DAY = 5
    SIX_DAY = 6


class PatternType(str, Enum):
    WEEKLY_SIMPLE = "weekly_simple"
    CYCLIC = "cyclic"
    STATISTICAL = "statistical"
