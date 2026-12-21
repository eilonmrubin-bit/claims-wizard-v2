"""Period-aware wording for the statement of claim (user approvals, 09.12.2026).

Pure text logic: the builder in claim_docx.py puts the texts into the template.

Rules the user approved:
- "תקופה" only for a real employment gap: periods are defined inline in §2
  ('מיום X ועד יום Y (להלן: "התקופה הראשונה")') and later referred to by name only.
- A salary / work-pattern change is worded by its exact date ("ומיום 01.04.2023 –").
- Up to two changes: sentences. More than two: one table of the work conditions
  (מס' / מיום / עד יום / שכר / ימי עבודה בשבוע / שעות [/ היקף משרה]), later
  references say "כמפורט בטבלה לעיל".
- Every average is written "בממוצע כ-X" (not the job scope, which is split, never averaged).
- Statistical pattern: "בממוצע כ-5 ימים בשבוע, כ-9 שעות ביום (סה"כ כ-45 שעות בשבוע)";
  the eve of rest is named by its weekday (rest Saturday → "שישי").
"""

from __future__ import annotations

import re

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

ORDINALS = ["הראשונה", "השנייה", "השלישית", "הרביעית", "החמישית", "השישית", "השביעית",
            "השמינית", "התשיעית", "העשירית"]
COUNT_F = {2: "שתי", 3: "שלוש", 4: "ארבע", 5: "חמש", 6: "שש", 7: "שבע", 8: "שמונה", 9: "תשע", 10: "עשר"}
DAY_WORDS = {1: "יום אחד", 2: "יומיים", 3: "שלושה ימים", 4: "ארבעה ימים", 5: "חמישה ימים",
             6: "שישה ימים", 7: "שבעה ימים"}
WEEK_WORDS = {1: "שבוע", 2: "שבועיים", 3: "שלושה שבועות", 4: "ארבעה שבועות", 5: "חמישה שבועות",
              6: "שישה שבועות"}
WEEK_ORDINALS = ["הראשון", "השני", "השלישי", "הרביעי", "החמישי", "השישי", "השביעי", "השמיני"]
DAY_LETTERS = ["א'", "ב'", "ג'", "ד'", "ה'", "ו'", "ש'"]

# Bold + underlined text in the claim (the computed values, the day labels of the work hours).
# E() marks it; the docx writer splits on the marks (claim_docx_periods.emph_segments).
EMPH_OPEN, EMPH_CLOSE = "\u27e6", "\u27e7"


def E(text: str) -> str:
    return f"{EMPH_OPEN}{text}{EMPH_CLOSE}"
EVE_NAME = {"saturday": "שישי", "friday": "חמישי", "sunday": "שבת"}
REST_NAME = {"saturday": "שבת", "friday": "שישי", "sunday": "ראשון"}
WEEKS_PER_MONTH = 365.25 / 7 / 12
FULL_TIME_WEEKLY = 42.0


# =============================================================================
# Small formatters
# =============================================================================

def d(s: Any) -> date | None:
    if not s:
        return None
    if isinstance(s, date):
        return s
    return date.fromisoformat(str(s)[:10])


def fmt_date(x: date | None) -> str:
    return f"{x.day:02d}.{x.month:02d}.{x.year}" if x else ""


def num(x: float, places: int = 2) -> str:
    s = f"{x:,.{places}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def money(x: float) -> str:
    return f"{x:,.2f}"


def approx(x: float, places: int = 1) -> str:
    """An average: "כ-X" (the caller adds "בממוצע")."""
    return f"כ-{num(x, places)}"


def worked_months_between(s: date, e: date, periods: list[tuple[date, date]] | None = None) -> float:
    """The months worked from s to e inclusive: each calendar month's days inside s..e (and inside
    the employment periods, when given: a break counts for nothing) ÷ the month's days. The one
    measure of "months" in the claim's text, as Ctx.worked_months (user's card, 21.12.2026)."""
    import calendar
    spans = [(max(s, a), min(e, b)) for a, b in (periods or [(s, e)])]
    days: dict[tuple[int, int], int] = {}
    for a, b in spans:
        x = a
        while x <= b:
            days[(x.year, x.month)] = days.get((x.year, x.month), 0) + 1
            x += timedelta(days=1)
    return sum(n / calendar.monthrange(y, m)[1] for (y, m), n in days.items())


def months_or_days(s: date, e: date, periods: list[tuple[date, date]] | None = None) -> str:
    """The months worked from s to e ("9 חודשים", "חודש אחד", "כ-4.6 חודשים"); under a month, days.
    The same measure as the employment's length (user, 21.12.2026: "לסכם בסוף כל תקופה את מספר
    החודשים", and the months ÷ 12 = the years)."""
    m = round(worked_months_between(s, e, periods), 1)
    if m >= 1:
        if m == round(m):
            return "חודש אחד" if m == 1 else f"{int(m)} חודשים"
        return f"כ-{m:.1f} חודשים"
    days = sum((min(e, b) - max(s, a)).days + 1 for a, b in (periods or [(s, e)]) if min(e, b) >= max(s, a))
    return "יום אחד" if days == 1 else f"{days} ימים"


def period_name(k: int) -> str:
    return f"התקופה {ORDINALS[k]}" if k < len(ORDINALS) else f"התקופה ה-{k + 1}"


def _short_shift(sh) -> str:
    """The table's hours: "08:00-17:00, 30 דקות הפסקה" (user, 10.12.2026: minutes)."""
    out = ", ".join(f"{st}-{en}" for st, en, _ in sh)
    brk = sum(b for _, _, b in sh)
    return out + (f", {round(brk)} דקות הפסקה" if brk else "")


_NAME_RE = re.compile(r' \(להלן: "(התקופה [^"]+)"\)')


def names_to_end(text: str) -> str:
    """User 12.12.2026: a period's name '(להלן: "התקופה הראשונה")' goes at the END of the
    sentence that defines it, not right after its dates. Several names in one sentence are
    joined: '(להלן: "התקופה הראשונה" ו-"התקופה השנייה")'."""
    out = []
    for sent in re.split(r"(?<=[.;])(?= )", text):
        names = _NAME_RE.findall(sent)
        if not names:
            out.append(sent)
            continue
        body = _NAME_RE.sub("", sent)
        m = re.match(r"^(.*?)([.;]?)$", body, re.S)
        quoted = [f'"{n}"' for n in names]
        joined = quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " ו-" + quoted[-1]
        out.append(f"{m.group(1)} (להלן: {joined}){m.group(2)}")
    return "".join(out)


def in_period(k: int) -> str:
    """"בתקופה הראשונה" (the definite article drops after ב)."""
    return f"בתקופה {ORDINALS[k]}" if k < len(ORDINALS) else f"בתקופה ה-{k + 1}"


def minutes(t: str) -> int:
    h, m = str(t)[:5].split(":")
    return int(h) * 60 + int(m)


def tm(t: str | None) -> str:
    return (t or "")[:5]


def span_minutes(a: str, b: str) -> int:
    return (minutes(b) - minutes(a)) % (24 * 60) or 24 * 60


def break_words(m: int) -> str:
    return "חצי שעה" if m == 30 else ("שעה" if m == 60 else ("רבע שעה" if m == 15 else f"{m} דקות"))


def scope_txt(x: float) -> str:
    return f"{num(round(x * 100, 1), 1)}%"


def days_group(days: list[int]) -> str:
    """Days of the week in Hebrew letters: "ביום ו'", "בימים ב'-ג'", "בימים א', ג' ו-ה'"."""
    days = sorted(days)
    if len(days) == 1:
        return f"ביום {DAY_LETTERS[days[0]]}"
    if days == list(range(days[0], days[-1] + 1)):
        return f"בימים {DAY_LETTERS[days[0]]}-{DAY_LETTERS[days[-1]]}"
    letters = [DAY_LETTERS[x] for x in days]
    return "בימים " + ", ".join(letters[:-1]) + " ו-" + letters[-1]


def days_short(days: list[int]) -> str:
    return days_group(days).split(" ", 1)[1]


# =============================================================================
# Work-pattern descriptions
# =============================================================================

@dataclass
class PatternText:
    body: str                 # after "עבד התובע " (no final period)
    days: str                 # days a week, for the holidays sentence and the table ("5", "בממוצע כ-5.5")
    days_word: str            # days a week as words when exact ("חמישה"), else = days
    hours_short: str          # the table's hours column
    weekly_hours: float       # net hours a week (average for cyclic / statistical)
    averaged: bool = False    # days/hours are averages
    days_num: float | None = None  # days a week as a number (average for cyclic / statistical)
    # The work hours as a list (user's layout, 16.12.2026, עאטף סלימאן): a lead-in
    # "ככלל, עבד התובע שישה ימים בשבוע וכדלהלן:", one lettered item per kind of day
    # ("⟦ביום א'⟧ - מהשעה ..."), then the weekly total ("71.5 שעות נטו בשבוע") in the last item.
    lead: str | None = None
    items: list[str] = field(default_factory=list)
    week_total: str = ""


def _day_shifts(wp: dict, wd: int) -> list[tuple[str, str, int]] | None:
    """(start, end, break minutes) of the shifts of one work day."""
    per_day = {str(k): v for k, v in (wp.get("per_day") or {}).items()}
    own = per_day.get(str(wd))
    if own is not None:
        shifts = own.get("shifts") or []
        brk_list = own.get("breaks") or []
    else:
        shifts = wp.get("default_shifts") or []
        brk_list = wp.get("default_breaks") or []
    if not shifts:
        return None
    out = []
    for i, sh in enumerate(shifts):
        if "break_minutes" in sh and sh.get("break_minutes") is not None:
            brk = int(sh.get("break_minutes") or 0)
        else:
            brk = sum(span_minutes(b["start_time"], b["end_time"]) for b in brk_list) if i == 0 else 0
        out.append((tm(sh["start_time"]), tm(sh["end_time"]), brk))
    return out


def _shift_words(shifts: list[tuple[str, str, int]], with_break: bool = True, n_days: int = 2) -> str:
    parts = []
    for st, en, brk in shifts:
        s = f"מהשעה {st} ועד לשעה {en}"
        if brk and with_break:
            s += f" כשבאמצע קיבל הפסקת אוכל בת {break_words(brk)}"
        parts.append(s)
    # the day's total net of breaks after every hours detail (user, 15.12.2026)
    per = " בכל יום" if n_days > 1 else ""
    return " ו".join(parts) + f" (וסה\"כ {num(_net_hours(shifts))} שעות{per})"


def _net_hours(shifts: list[tuple[str, str, int]]) -> float:
    return sum(span_minutes(st, en) - brk for st, en, brk in shifts) / 60


def _week_groups(wp: dict) -> list[tuple[list[int], list[tuple[str, str, int]]]] | None:
    groups: list[tuple[list[int], list[tuple[str, str, int]]]] = []
    for wd in sorted(wp.get("work_days") or []):
        sh = _day_shifts(wp, wd)
        if sh is None:
            return None
        if groups and groups[-1][1] == sh and groups[-1][0][-1] == wd - 1:
            groups[-1][0].append(wd)
        else:
            groups.append(([wd], sh))
    return groups


def _weekly(wp: dict) -> PatternText | None:
    groups = _week_groups(wp)
    days = sorted(wp.get("work_days") or [])
    if not groups or not days:
        return None
    n = len(days)
    word = DAY_WORDS.get(n, f"{n} ימים")
    weekly_hours = sum(_net_hours(sh) * len(ds) for ds, sh in groups)
    distinct = {tuple(sh) for _, sh in groups}
    lead = f"ככלל, עבד התובע {word} בשבוע וכדלהלן:"
    items = [f"{E(days_group(ds))} - {_shift_words(sh, n_days=len(ds))}" for ds, sh in groups]
    total = f"{num(weekly_hours)} שעות נטו בשבוע"
    if len(distinct) == 1:
        sh = groups[0][1]
        body = f"{word} בשבוע ושעות העבודה הרגילות של התובע היו {_shift_words(sh)}"
        short = _short_shift(sh)
    else:
        parts = [f"{days_group(ds)} {_shift_words(sh, n_days=len(ds))}" for ds, sh in groups]
        body = f"{word} בשבוע: " + ", ו".join(parts) + f", ובסה\"כ {num(weekly_hours)} שעות נטו בשבוע"
        short = "; ".join(f"{days_short(ds)} " + _short_shift(sh) for ds, sh in groups)
    w = word.replace(" ימים", "").replace("יום אחד", "אחד")
    return PatternText(body, str(n), w, short, weekly_hours, days_num=float(n), lead=lead, items=items,
                       week_total=total)


def _cyclic(src: dict) -> PatternText | None:
    weeks = (src.get("level_b_data") or {}).get("cycle") or []
    if not weeks:
        return None
    descs, items, total_days, total_hours = [], [], 0, 0.0
    for k, wk in enumerate(weeks):
        days = sorted(wk.get("work_days") or [])
        lead = f"בשבוע {WEEK_ORDINALS[k] if k < len(WEEK_ORDINALS) else f'ה-{k + 1}'}"
        if not days:
            descs.append(f"{lead} לא עבד")
            items.append(f"{E(lead)} - לא עבד")
            continue
        groups = _week_groups(wk)
        if not groups:
            return None
        total_days += len(days)
        total_hours += sum(_net_hours(sh) * len(ds) for ds, sh in groups)
        word = DAY_WORDS.get(len(days), f"{len(days)} ימים")
        if len({tuple(sh) for _, sh in groups}) == 1:
            rest = f"עבד {word}, {days_group(days)}, {_shift_words(groups[0][1], n_days=len(days))}"
        else:
            rest = f"עבד {word}: " + ", ו".join(f"{days_group(ds)} {_shift_words(sh, n_days=len(ds))}" for ds, sh in groups)
        descs.append(f"{lead} {rest}")
        items.append(f"{E(lead)} - {rest}")
    n = len(weeks)
    avg_days, avg_hours = total_days / n, total_hours / n
    body = (f"במחזור של {WEEK_WORDS.get(n, f'{n} שבועות')}: " + "; ו".join(descs)
            + f" (סה\"כ בממוצע {approx(avg_hours)} שעות נטו בשבוע)")
    exact = abs(avg_days - round(avg_days)) < 1e-9
    days_txt = str(round(avg_days)) if exact else f"בממוצע {approx(avg_days)}"
    word = DAY_WORDS.get(round(avg_days), "").replace(" ימים", "").replace("יום אחד", "אחד") if exact else days_txt
    short = f"מחזור של {WEEK_WORDS.get(n, f'{n} שבועות')}, בממוצע {approx(avg_hours)} שעות בשבוע"
    cycle_lead = f"ככלל, עבד התובע במחזור של {WEEK_WORDS.get(n, f'{n} שבועות')} וכדלהלן:"
    return PatternText(body, days_txt, word or days_txt, short, avg_hours, averaged=not exact, days_num=avg_days,
                       lead=cycle_lead, items=items, week_total=f"בממוצע {approx(avg_hours)} שעות נטו בשבוע")


def _statistical(src: dict, rest_day: str) -> PatternText | None:
    lc = src.get("level_c_data") or {}
    types = lc.get("day_types") or []
    if not types:
        return None
    eve = EVE_NAME.get(rest_day, "שישי")
    rest = REST_NAME.get(rest_day, "שבת")
    parts, week_days, week_hours = [], 0.0, 0.0
    for t in types:
        c = float(t.get("count") or 0)
        if c <= 0:
            continue
        monthly = t.get("count_period") == "monthly"
        per = "בחודש" if monthly else "בשבוע"
        if t.get("shifts"):
            sh = t["shifts"]
            brk = sum(span_minutes(b["start_time"], b["end_time"]) for b in (t.get("breaks") or []))
            gross = sum(span_minutes(s["start_time"], s["end_time"]) for s in sh)
            net = (gross - brk) / 60
        else:
            net = float(t.get("hours") or 0) - int(t.get("break_minutes") or 0) / 60
        weekly_c = c / WEEKS_PER_MONTH if monthly else c
        week_days += weekly_c
        week_hours += weekly_c * net
        kind = t.get("type_id")
        if kind == "regular":
            cnt = "יום אחד" if c == 1 else f"{approx(c)} ימים"
            parts.append(f"{cnt} {per}, {approx(net)} שעות ביום")
        elif kind == "eve_of_rest":
            cnt = f"יום {eve} אחד" if c == 1 else f"{approx(c)} ימי {eve}"
            parts.append(f"{cnt} {per}, {approx(net)} שעות")
        elif kind == "rest_day":
            cnt = (f"יום {rest} אחד" if rest != "שבת" else "שבת אחת") if c == 1 else (
                f"{approx(c)} ימי {rest}" if rest != "שבת" else f"{approx(c)} שבתות")
            parts.append(f"{cnt} {per}, {approx(net)} שעות")
        elif kind == "night":
            cnt = "משמרת לילה אחת" if c == 1 else f"{approx(c)} משמרות לילה"
            parts.append(f"{cnt} {per}, {approx(net)} שעות כל אחת")
    if not parts:
        return None
    body = "בממוצע " + parts[0]
    rest_parts = parts[1:]
    if rest_parts:
        body += ", וכן " + (rest_parts[0] if len(rest_parts) == 1
                            else ", ".join(rest_parts[:-1]) + " ו" + rest_parts[-1])
    body +=f" (סה\"כ {approx(week_hours)} שעות בשבוע)"
    days_txt = f"בממוצע {approx(week_days)}"
    short = f"בממוצע {approx(week_hours)} שעות בשבוע"
    return PatternText(body, days_txt, days_txt, short, week_hours, averaged=True, days_num=week_days)


def _work_days_words(n: int) -> str:
    """"חמישה ימי עבודה", "יום עבודה אחד"."""
    if n == 1:
        return "יום עבודה אחד"
    return DAY_WORDS.get(n, f"{n} ימים").replace("ימים", "ימי עבודה").replace("יומיים", "יומיים של עבודה")


def _cycle_lead(counts: list[int], n_weeks: int) -> str:
    """A cycle's weeks by how often each size comes, not by order (the user, 10.12.2026:
    the longer weeks came about twice a month, not strictly every other week).
    Two week sizes: the rarer one (on a tie, the longer) by times a month, the other as
    "the remaining weeks". More sizes: each week of the cycle in order."""
    sizes = sorted(set(counts))
    if len(sizes) == 2:
        freq = {c: counts.count(c) for c in sizes}
        rare = min(sizes, key=lambda c: (freq[c], -c))
        common = sizes[0] if rare == sizes[1] else sizes[1]
        per_month = round(freq[rare] / n_weeks * 52 / 12)
        times = {1: "כפעם בחודש", 2: "כפעמיים בחודש"}.get(per_month, f"כ-{per_month} פעמים בחודש")
        return (f"ככלל, עבד התובע עפ\"י דפוס קבוע במסגרתו עבד {times} שבוע של {_work_days_words(rare)}, "
                f"ובשאר השבועות {_work_days_words(common)} בשבוע, וכדלהלן:")
    parts = [f"בשבוע {WEEK_ORDINALS[k] if k < len(WEEK_ORDINALS) else f'ה-{k + 1}'} {_work_days_words(c)}"
             for k, c in enumerate(counts)]
    return (f"ככלל, עבד התובע עפ\"י דפוס קבוע במחזור של {WEEK_WORDS.get(n_weeks, f'{n_weeks} שבועות')}: "
            + ", ".join(parts[:-1]) + " ו" + parts[-1] + ", וכדלהלן:")


def _cycle_data(wp: dict, sources: dict[str, dict]) -> dict | None:
    """A cyclic pattern's weeks: from its pattern source, or kept on the pattern itself
    (work_patterns[].level_b, as the form saves a cyclic pattern; Yasser's case, 12.12.2026)."""
    return (sources.get(wp.get("id") or "") or {}).get("level_b_data") or wp.get("level_b")


def _pattern_weeks(wp: dict, sources: dict[str, dict]) -> list[dict] | None:
    kind = wp.get("pattern_type")
    if kind == "cyclic":
        return (_cycle_data(wp, sources) or {}).get("cycle") or None
    if kind in (None, "", "weekly_simple"):
        return [wp]
    return None


def day_lengths(wp: dict, sources: dict[str, dict]) -> list[float] | None:
    """Net hours of every work day of a weekly or cyclic pattern (all the weeks of a
    cycle), for the claim's explanation of an average day. None for other patterns."""
    weeks = _pattern_weeks(wp, sources)
    if not weeks:
        return None
    out = []
    for wk in weeks:
        for wd in sorted(wk.get("work_days") or []):
            sh = _day_shifts(wk, wd)
            if sh is None:
                return None
            out.append(_net_hours(sh))
    return out or None


def average_explained(lengths: list[float]) -> str:
    """"(10 ימים × 7.75 שעות + יום אחד × 4.75 שעות) ÷ 11 ימים"."""
    counts: dict[float, int] = {}
    for h in lengths:
        counts[round(h, 4)] = counts.get(round(h, 4), 0) + 1
    parts = [f"{'יום אחד' if c == 1 else f'{c} ימים'} × {num(h)} שעות"
             for h, c in sorted(counts.items(), key=lambda x: -x[1])]
    return f"({' + '.join(parts)}) ÷ {len(lengths)} ימים"


def hours_inline(wp: dict) -> str | None:
    """A weekly pattern in one line, by kind of day (user's example, 10.12.2026):
    "ימים א'-ה': בין השעה 08:00 לשעה 17:00 (וסה"כ 8.5 שעות עבודה בפועל לאחר ניכוי זמן
    הפסקות)". One shift a day; else None."""
    if wp.get("pattern_type") not in (None, "", "weekly_simple"):
        return None
    kinds: dict[tuple[str, str, int], list[int]] = {}
    for wd in sorted(wp.get("work_days") or []):
        sh = _day_shifts(wp, wd)
        if sh is None or len(sh) != 1:
            return None
        kinds.setdefault(sh[0], []).append(wd)
    if not kinds:
        return None
    parts = []
    for (st, en, brk), days in kinds.items():
        label = days_group(days).replace("בימים ", "ימים ").replace("ביום ", "יום ")
        tail = " לאחר ניכוי זמן הפסקות" if brk else ""
        parts.append(f"{label}: בין השעה {st} לשעה {en} (וסה\"כ {num(_net_hours([(st, en, brk)]))} "
                     f"שעות עבודה בפועל{tail})")
    return ", ".join(parts)


def day_type_list(wp: dict, sources: dict[str, dict]) -> tuple[str, list[str], str] | None:
    """A pattern with days of different lengths: a lead-in, one item per kind of day and the
    weekly total, in the user's layout (16.12.2026, עאטף סלימאן): "ככלל, עבד התובע שישה ימים
    בשבוע וכדלהלן:", "⟦בימים ב'-ד'⟧ - מהשעה 07:00 ועד לשעה 16:00 (וסה"כ 9 שעות בכל יום)" (the
    writer adds the ";"), "71.5 שעות נטו בשבוע" (for the last item). A cycle keeps its lead-in
    by how often each week size comes (10.12.2026). Weekly and cyclic patterns with one shift a
    day; else None."""
    weeks = _pattern_weeks(wp, sources)
    if not weeks:
        return None
    shapes: list[tuple[str, str, int]] = []
    days_of: dict[tuple[str, str, int], set[int]] = {}
    counts = []
    for wk in weeks:
        days = sorted(wk.get("work_days") or [])
        counts.append(len(days))
        for wd in days:
            sh = _day_shifts(wk, wd)
            if sh is None or len(sh) != 1:
                return None
            if sh[0] not in days_of:
                shapes.append(sh[0])
                days_of[sh[0]] = set()
            days_of[sh[0]].add(wd)
    if len({_net_hours([x]) for x in shapes}) < 2:
        return None
    week_hours = sum(_net_hours(_day_shifts(wk, wd)) for wk in weeks for wd in wk.get("work_days") or []) / len(weeks)
    if len(weeks) == 1:
        lead = f"ככלל, עבד התובע {DAY_WORDS.get(counts[0], f'{counts[0]} ימים')} בשבוע וכדלהלן:"
        total = f"{num(week_hours)} שעות נטו בשבוע"
    else:
        lead = _cycle_lead(counts, len(weeks))
        total = f"בממוצע {approx(week_hours)} שעות נטו בשבוע"
    items = []
    for shape in sorted(shapes, key=lambda x: min(days_of[x])):
        days = sorted(days_of[shape])
        label = days_group(days) if len(days) > 1 else (
            f"בימי {DAY_LETTERS[days[0]]}" if len(weeks) > 1 else days_group(days))
        many = len(days) > 1 or len(weeks) > 1
        items.append(f"{E(label)} - {_shift_words([shape], n_days=2 if many else 1)}")
    return lead, items, total


def describe_pattern(wp: dict, sources: dict[str, dict], rest_day: str) -> PatternText | None:
    kind = wp.get("pattern_type")
    src = sources.get(wp.get("id") or "") or {}
    if kind == "cyclic":
        return _cyclic({"level_b_data": _cycle_data(wp, sources)})
    if kind == "statistical":
        return _statistical(src, rest_day)
    return _weekly(wp)


# =============================================================================
# Salary descriptions
# =============================================================================

UNIT = {"hourly": "לשעה", "daily": "ליום עבודה", "monthly": "לחודש", "per_shift": "למשמרת"}


def salary_full(t: dict, daily_hours: float | None = None, daily_hourly: float | None = None) -> str:
    amt = money(float(t.get("amount") or 0))
    net = " נטו" if t.get("net_or_gross") == "net" else ""
    typ = t.get("type")
    # "גלובלי" only for a daily / per-shift wage marked so; a monthly wage never says it (user, 10.12.2026)
    glob = " גלובלי" if t.get("is_global") and typ in ("daily", "per_shift") else ""
    if typ == "hourly":
        return f"שכר שעתי{glob}{net} של {amt} ₪ לשעה"
    if typ == "daily":
        s = f"שכר יומי{glob}{net} של {amt} ₪ ליום עבודה"
        if daily_hours and min(abs(daily_hours - 8), abs(daily_hours - 8.4)) < 0.005:
            # divided by a legal full day, whatever the day's length (user decision 20.12.2026)
            s += f" (לפי יום עבודה מלא בן {num(daily_hours)} שעות)"
            if daily_hourly:
                s += f" ו- {money(daily_hourly)} ₪ לשעה"
        elif daily_hours:
            s += f" בן {num(daily_hours)} שעות"
            if daily_hourly:
                s += f" ו- {money(daily_hourly)} ₪ לשעה"
        return s
    if typ == "monthly":
        return f"שכר חודשי{net} של {amt} ₪" + absence_clause(t)
    return f"שכר{glob}{net} של {amt} ₪ למשמרת"


def absence_divisor(t: dict) -> float | None:
    """The days a monthly wage was divided by for each absence (None = no deduction)."""
    if t.get("type") != "monthly" or not t.get("absence_deduction"):
        return None
    try:
        n = float(t.get("absence_divisor_days") or 0)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def absence_clause(t: dict) -> str:
    """", כאשר בגין כל יום היעדרות הפחיתה הנתבעת משכרו 1/24 מהשכר החודשי (קרי, 416.67 ₪ ליום)"
    (user decision 10.12.2026), or "" without a deduction."""
    n = absence_divisor(t)
    if n is None:
        return ""
    net = " נטו" if t.get("net_or_gross") == "net" else ""
    amt = float(t.get("amount") or 0)
    return (f", כאשר בגין כל יום היעדרות הפחיתה הנתבעת משכרו 1/{num(n)} מהשכר החודשי "
            f"(קרי, {money(amt / n)} ₪{net} ליום)")


def salary_short(t: dict) -> str:
    amt = money(float(t.get("amount") or 0))
    unit = {"hourly": "לשעה", "daily": "ליום", "monthly": "לחודש"}.get(t.get("type") or "", "למשמרת")
    extra = ((" גלובלי" if t.get("is_global") and t.get("type") in ("daily", "per_shift") else "")
             + (" נטו" if t.get("net_or_gross") == "net" else ""))
    return f"{amt} ₪ {unit}{extra}"


def salary_change(prev: dict, t: dict) -> str:
    """The value after a change: the amount alone when only it changed, else the full wording."""
    same_kind = (all(prev.get(k) == t.get(k) for k in ("type", "net_or_gross"))
                 and bool(prev.get("is_global")) == bool(t.get("is_global"))
                 and absence_divisor(prev) == absence_divisor(t))
    if same_kind:
        unit = UNIT.get(t.get("type") or "", "")
        return f"{money(float(t.get('amount') or 0))} ₪" + (f" {unit}" if unit and t.get("type") != "monthly" else "")
    return salary_full(t)


# =============================================================================
# The timeline: employment periods, condition blocks
# =============================================================================

@dataclass
class Block:
    start: date
    end: date
    tier: dict
    pattern: dict
    ep_ids: list[str] = field(default_factory=list)
    scope: float | None = None
    text: PatternText | None = None


@dataclass
class Run:
    """Consecutive blocks with the same value of one axis."""
    start: date
    end: date
    value: Any
    blocks: list[Block] = field(default_factory=list)


def _same(a: dict, b: dict) -> bool:
    """The same salary tier / work pattern, or one with the same content (a new row with
    nothing changed is not a new period)."""
    if a.get("id") == b.get("id"):
        return True
    skip = ("id", "start", "end", "duration")
    return {k: v for k, v in a.items() if k not in skip} == {k: v for k, v in b.items() if k not in skip}


class Timeline:
    def __init__(self, ssot: dict):
        inp = ssot.get("input") or {}
        self.rest_day = inp.get("rest_day") or "saturday"
        self.periods = sorted(((d(p.get("start")), d(p.get("end"))) for p in inp.get("employment_periods") or []
                               if p.get("start") and p.get("end")), key=lambda x: x[0])
        self.named = len(self.periods) > 1
        tiers = {t.get("id"): t for t in inp.get("salary_tiers") or []}
        pats = {p.get("id"): p for p in inp.get("work_patterns") or []}
        sources = {s.get("id"): s for s in inp.get("pattern_sources") or []}
        self.sources = sources
        self.blocks: list[Block] = []
        for ep in sorted(ssot.get("effective_periods") or [], key=lambda e: str(e.get("start"))):
            tier = tiers.get(ep.get("salary_tier_id")) or {}
            pat = pats.get(ep.get("work_pattern_id")) or {}
            b = self.blocks[-1] if self.blocks else None
            start = d(ep.get("start"))
            if (b is not None and _same(b.tier, tier) and _same(b.pattern, pat)
                    and start is not None and b.end is not None and start == b.end + timedelta(days=1)):
                b.end = d(ep.get("end"))
                b.ep_ids.append(ep.get("id"))
            else:
                self.blocks.append(Block(d(ep.get("start")), d(ep.get("end")), tier, pat, [ep.get("id")]))
        cache: dict[str, PatternText | None] = {}
        for b in self.blocks:
            pid = b.pattern.get("id") or ""
            if pid not in cache:
                cache[pid] = describe_pattern(b.pattern, sources, self.rest_day)
            b.text = cache[pid]
        self._scopes(ssot)
        # Periods (user, 10.12.2026): a new period at every change of salary, work pattern or
        # employment (a gap). A period is dated and named at its first mention, then by name.
        self.defined: set[int] = set()
        self.aligned = self.named and len(self.blocks) == len(self.periods) and all(
            (b.start, b.end) == p for b, p in zip(self.blocks, self.periods))

    # ---------- job scope per block ----------
    def _scopes(self, ssot: dict) -> None:
        ma = {tuple(m["month"]): m for m in ssot.get("month_aggregates") or []}
        for b in self.blocks:
            full = []
            for key, m in ma.items():
                first = date(key[0], key[1], 1)
                last = (date(key[0] + (key[1] == 12), key[1] % 12 + 1, 1) - timedelta(days=1))
                if b.start <= first and last <= b.end and m.get("employed_days") == m.get("days_in_month"):
                    full.append(float(m.get("job_scope") or 0))
            if full:
                b.scope = max(set(full), key=full.count)
            elif b.text is not None:
                b.scope = min(1.0, b.text.weekly_hours / FULL_TIME_WEEKLY)

    # ---------- structure ----------
    @property
    def changes(self) -> int:
        return max(0, len(self.blocks) - 1)

    @property
    def use_table(self) -> bool:
        """More than two periods: one "תנאי עבודה" table (user, 10.12.2026)."""
        return len(self.blocks) > 2

    def lead(self, k: int) -> str:
        """"בתקופה הראשונה", or at the period's first mention
        'בתקופה שמיום X ועד ליום Y (להלן: "התקופה הראשונה")'."""
        if k in self.defined:
            return in_period(k)
        self.defined.add(k)
        b = self.blocks[k]
        # the months of the period right after its dates (user, 21.12.2026: "לסכם בסוף כל תקופה את
        # מספר החודשים ... כך בכל התביעות ובכל הסעיפים")
        return (f'בתקופה שמיום {fmt_date(b.start)} ועד ליום {fmt_date(b.end)} '
                f'(סה"כ: {months_or_days(b.start, b.end, self.periods)}) (להלן: "{period_name(k)}")')

    def block_index(self, b: "Block") -> int:
        return next(k for k, x in enumerate(self.blocks) if x is b)

    def runs(self, key) -> list[Run]:
        out: list[Run] = []
        for b in self.blocks:
            v = key(b)
            if out and out[-1].value == v:
                out[-1].end = b.end
                out[-1].blocks.append(b)
            else:
                out.append(Run(b.start, b.end, v, [b]))
        return out

    def leads(self, runs: list[Run]) -> list[str]:
        """How each run is introduced: by the name of its period (dated at the first mention);
        a run of several periods: "בתקופות הראשונה והשנייה"."""
        out = []
        for r in runs:
            ks = [self.block_index(b) for b in r.blocks]
            if len(ks) == 1:
                out.append(self.lead(ks[0]))
                continue
            for k in ks:
                self.lead(k)  # defined first, if not yet
            names = [ORDINALS[k] if k < len(ORDINALS) else f"ה-{k + 1}" for k in ks]
            out.append("בתקופות " + ", ".join(names[:-1]) + " ו" + names[-1])
        return out

    # ---------- §2 ----------
    def gap_items(self) -> list[str] | None:
        """Employment with real gaps (user, 10.12.2026), one item per period:
        'מחודש 01/2023 ועד ליום 07/10/2023 (סה"כ: 9 חודשים, להלן: "התקופה הראשונה")'.
        The names are given here only when every employment period is one period of the
        claim (nothing else changed); otherwise they are named where the salary / hours
        first mention them."""
        if not self.named:
            return None
        out = []
        for k, (s, e) in enumerate(self.periods):
            start = f"מחודש {s:%m/%Y}" if s.day == 1 else f"מיום {s:%d/%m/%Y}"
            total = f"סה\"כ: {months_or_days(s, e)}"
            name = f', להלן: "{period_name(k)}"' if self.aligned else ""
            out.append(f"{start} ועד ליום {e:%d/%m/%Y} ({total}{name})")
        if self.aligned:
            self.defined.update(range(len(self.periods)))
        return out
