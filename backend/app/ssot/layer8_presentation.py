"""SSOT layer 8: the presentation (docs/skills/presentation/SKILL.md, ssot/SKILL.md layer 8).

Every number the statement of claim, the Excel appendix and the results screen show is worked
out once, by the `presentation` module, and kept here. Numbers and keys only, never wording.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class Factor:
    """One factor of a calculation line, in the printed order of multiplication."""
    # "months" | "days" | "years" | "hours" | "salary" | "scope" | "rate" | "fraction" | "value" | "count"
    kind: str = "value"
    value: Decimal = Decimal(0)
    places: int = 2            # digits to show (a scope or a rate: digits of the fraction itself)
    basis: str | None = None   # what the value is: "monthly", "last_salary" ...
    numerator: Decimal | None = None
    denominator: Decimal | None = None
    shown: Decimal | None = None  # the value as printed: rounded half up to `places`


@dataclass
class CalcLine:
    key: str = ""              # the kind of line, which picks the wording (not the wording itself)
    start: date | None = None  # the period the line covers (the claim period's part only)
    end: date | None = None
    factors: list[Factor] = field(default_factory=list)
    amount: Decimal = Decimal(0)
    amount_places: int = 2


@dataclass
class LineGroup:
    key: str = ""
    lines: list[CalcLine] = field(default_factory=list)
    total: Decimal | None = None      # sum of the lines (None with one line)
    deduction: Decimal | None = None  # "בניכוי"
    due: Decimal | None = None        # what is left after the deduction


@dataclass
class RightPresentation:
    right_id: str = ""
    groups: list[LineGroup] = field(default_factory=list)
    facts: dict[str, Decimal] = field(default_factory=dict)
    claimed: Decimal = Decimal(0)   # = claim_summary.per_right.after_deductions

    def group(self, key: str) -> LineGroup | None:
        return next((g for g in self.groups if g.key == key), None)


@dataclass
class WageInputFacts:
    """The wage as entered (salary input type and amount) over all the months it was paid:
    the facts chapter states it once (presentation/SKILL.md §facts)."""
    input_type: str = ""
    amount: Decimal = Decimal(0)
    day_hours: Decimal | None = None          # gross daily ÷ gross hourly, when one value
    hourly: Decimal | None = None             # gross hourly, when one value


@dataclass
class BlockFacts:
    """A period of the facts chapter: consecutive effective periods with the same salary tier
    and work pattern (by content)."""
    start: date | None = None
    end: date | None = None
    salary_tier_id: str = ""
    work_pattern_id: str = ""
    effective_period_ids: list[str] = field(default_factory=list)
    hourly: Decimal = Decimal(0)              # gross hourly: the one value, or the average by work days
    hourly_uniform: bool = True
    daily: Decimal = Decimal(0)               # gross daily, likewise
    daily_uniform: bool = True
    wage_varies: bool = False                 # the daily (2 digits) or hourly (3 digits) wage changes in the block
    unit_hours: Decimal = Decimal(0)          # the hours of a day (a shift for per-shift pay) the wage is divided by
    job_scope: Decimal | None = None          # the most common scope of the block's full months
    net_to_gross: Decimal | None = None       # a net wage: the one gross-up ratio, or the average by work days
    net_to_gross_uniform: bool = True


@dataclass
class Facts:
    wage_inputs: list[WageInputFacts] = field(default_factory=list)
    blocks: list[BlockFacts] = field(default_factory=list)


@dataclass
class Presentation:
    # The rights move here one plan step at a time (step 3: pension, severance, training fund).
    # facts (the facts chapter) and gross_up arrive in step 6.
    rights: dict[str, RightPresentation] = field(default_factory=dict)
    facts: Facts = field(default_factory=Facts)
