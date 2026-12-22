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
class Presentation:
    # The rights move here one plan step at a time (step 3: pension, severance, training fund).
    # facts (the facts chapter) and gross_up arrive in step 6.
    rights: dict[str, RightPresentation] = field(default_factory=dict)
