"""Construction tariff wage (שכר תעריפי) — the industry minimum wage of the construction
extension orders (docs/skills/construction-tariff/SKILL.md, user decision 11.12.2026).

- 2015 order (Y.P. 7134, CA 7020/2015) §16(c)/§17(c): tables from 1.12.2017 (applied from
  1.1.2018; earlier months are not modelled). §20(b): automatic promotion every 3 full
  years in the industry, up to grade 3.
- 2025 order (Y.P. 13286, 18.3.2025, CA 7024/2022), in force from 1.4.2025 (the 1st of the
  month after publication, "המועד הקובע"): new grades (old 1–2 → 1, 3–4 → 2, 5–6 → 3,
  7–8 → 4; foremen old 1–6 → 1, 7 → 2), new tables (+24 / +60 months), grade 1 = 6,300
  from 1.12.2025. Promotion counts only time from 1.4.2025: 1→2 after 3 full years,
  2→3 and 3→4 after 4 years (foremen: 4 years). Training conditions are not modelled
  (§20(b)(5): without training by the employer the worker is promoted anyway).
- A higher grade is never below a lower one (user decision 25.12.2026): the 2025 order raised
  grade 1 to 6,300 on 1.12.2025 and left grade 2 at 6,200 until 1.4.2027.
- Grade 1 is the industry minimum wage (§18); an hour is 1/182 of the monthly tariff and a
  part-time worker gets it by job scope (§19).
"""

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

ORDER_2025_START = date(2025, 4, 1)
FIRST_TABLE = date(2018, 1, 1)

_cache: list[tuple[date, str, str, int, Decimal]] | None = None


def _rows() -> list[tuple[date, str, str, int, Decimal]]:
    global _cache
    if _cache is None:
        path = Path(__file__).parent.parent.parent / "data" / "construction_tariff.csv"
        with open(path, encoding="utf-8") as f:
            _cache = sorted(
                (date.fromisoformat(r["effective_date"]), r["scheme"], r["role"], int(r["grade"]),
                 Decimal(r["monthly"]))
                for r in csv.DictReader(f)
            )
    return _cache


@dataclass
class TariffResult:
    grade: int
    scheme: str  # "2015" | "2025"
    monthly: Decimal  # full-time monthly tariff


def _table_value(on: date, scheme: str, role: str, grade: int) -> Decimal | None:
    value = None
    for eff, sch, rl, gr, monthly in _rows():
        if eff <= on and sch == scheme and rl == role and gr == grade:
            value = monthly
    return value


def _tariff_value(on: date, scheme: str, role: str, grade: int) -> Decimal | None:
    """The table's value of the grade, never below that of a lower grade on the same day."""
    if _table_value(on, scheme, role, grade) is None:
        return None
    values = [_table_value(on, scheme, role, g) for g in range(1, grade + 1)]
    return max(v for v in values if v is not None)


def old_grade(industry_months: int) -> int:
    """2015 order §20(b): one grade every 3 full years in the industry, up to grade 3."""
    return min(3, 1 + max(0, industry_months) // 36)


def new_grade(on: date, industry_months_at_start: int, months_since_start: int, foreman: bool) -> int:
    """Grade under the 2025 order. industry_months_at_start = industry seniority on 1.4.2025
    (placement by the old grade); months_since_start = months of work from 1.4.2025."""
    if foreman:
        grade = 1  # old foreman grades 1–6 → 1 (old grade 7 is never reached by promotion)
        steps = [48, 48]
    else:
        grade = 1 if old_grade(industry_months_at_start) <= 2 else 2
        steps = [36, 48, 48]  # from grade 1, 2, 3
    left = months_since_start
    while grade - 1 < len(steps) and left >= steps[grade - 1]:
        left -= steps[grade - 1]
        grade += 1
    return grade


def construction_tariff(on: date, industry_months: int, industry_months_at_2025: int | None,
                        months_since_2025: int, foreman: bool) -> TariffResult | None:
    """Full-time monthly tariff for the month starting on `on` (None before 2018)."""
    if on < FIRST_TABLE:
        return None
    role = "foreman" if foreman else "worker"
    if on < ORDER_2025_START:
        grade = old_grade(industry_months)
        value = _tariff_value(on, "2015", role, grade)
        return TariffResult(grade, "2015", value) if value is not None else None
    at_start = industry_months_at_2025 if industry_months_at_2025 is not None else industry_months
    grade = new_grade(on, at_start, months_since_2025, foreman)
    value = _tariff_value(on, "2025", role, grade)
    return TariffResult(grade, "2025", value) if value is not None else None
