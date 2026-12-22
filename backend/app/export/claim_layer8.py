"""Reading SSOT layer 8 (docs/skills/presentation/SKILL.md) for the statement of claim: the
calculation lines of a right, as the presentation module wrote them. No arithmetic here: the lines
are only picked and their factors handed to the wording."""

from __future__ import annotations

from datetime import date


def right(s: dict, rid: str) -> dict:
    return ((s.get("presentation") or {}).get("rights") or {}).get(rid) or {}


def group(rp: dict, key: str) -> dict:
    return next((g for g in rp.get("groups") or [] if g.get("key") == key), {}) or {}


def lines(rp: dict, key: str) -> list[dict]:
    return group(rp, key).get("lines") or []


def fact(rp: dict, key: str, default: float = 0.0) -> float:
    v = (rp.get("facts") or {}).get(key)
    return default if v is None else float(v)


def factor(line: dict, kind: str, k: int = 0) -> dict:
    """The k-th factor of this kind in the line ({} when it has none)."""
    found = [f for f in line.get("factors") or [] if f.get("kind") == kind]
    return found[k] if k < len(found) else {}


def value(line: dict, kind: str, k: int = 0) -> float:
    """The factor as the line prints it (rounded half up by the presentation module)."""
    f = factor(line, kind, k)
    return float(f.get("shown") if f.get("shown") is not None else f.get("value") or 0)


def exact(line: dict, kind: str, k: int = 0) -> float:
    """The factor's exact value, to match it against the wage records (not for print)."""
    return float(factor(line, kind, k).get("value") or 0)


def places(line: dict, kind: str, k: int = 0) -> int:
    """How many digits the line prints the factor with."""
    return int(factor(line, kind, k).get("places") or 2)


def text(line: dict, kind: str, k: int = 0) -> str:
    """A shekel factor as the line prints it: two digits, or more where the line needs them."""
    p = max(2, places(line, kind, k))
    return f"{value(line, kind, k):,.{p}f}"


def amount(line: dict) -> float:
    """The line's amount as printed (rounded half up by the presentation module)."""
    return float(line.get("amount_shown") if line.get("amount_shown") is not None else line.get("amount") or 0)


def day(x) -> date | None:
    return date.fromisoformat(str(x)[:10]) if x else None


def months_of(line: dict) -> list[tuple[int, int]]:
    """The calendar months from the line's start to its end."""
    s, e = day(line.get("start")), day(line.get("end")) or day(line.get("start"))
    if s is None:
        return []
    out, y, m = [], s.year, s.month
    while (y, m) <= (e.year, e.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def month_rows(rp: dict, key: str) -> list[tuple[float, float, float, float, list, float]]:
    """A "months × salary × job scope = base" group as (salary, scope, months, base, [months],
    exact salary), the first four as printed."""
    return [(value(ln, "salary"), value(ln, "scope"), value(ln, "months"), amount(ln),
             months_of(ln), exact(ln, "salary")) for ln in lines(rp, key)]
