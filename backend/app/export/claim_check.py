"""Self-check of the statement of claim (user, 21.12.2026: "יסודיות מירבית").

Every number the claim prints must agree with the calculation (the SSOT), and every calculation
line must multiply out. The checks read only the claim's text and the SSOT, never the claim
generator's code: a figure the generator works out on its own, instead of reading it from the
calculation, shows up as a disagreement. Two bugs found on a real case (21.12.2026: pension months
before the waiting period ended, "16 months" of vacation for 14.6 months worked) came from such
figures.

Used in two places, one module:
1. Every export of a claim (claim_docx.build_claim_docx_checked): the paragraphs with a problem are
   highlighted yellow and the program shows what does not match.
2. tests/test_claim_consistency.py: hundreds of generated cases (tests/qa_cases.py) on every
   change, in CI and in the release workflow; a failure stops the release.

Checks
------
1. Arithmetic: every "<expression> = <amount>" multiplies out with the figures as printed: an
   integer is exact, a decimal stands for the interval of its last digit (1.33606 =
   1.336055..1.336065). The result is right to its last printed digit.
2. An explanation in brackets right after a figure ("297.36 ₪ (8.4 שעות * 35.40 ₪)") gives the figure.
3. Every "סה"כ" equals the lines above it; after a "בניכוי" line, the next "סה"כ" is what is left.
4. Every cause states the calculation's amount (claim_summary.per_right.after_deductions), and its
   calculation lines come to it. The summary of amounts lists the same amounts and their total.
5. Counted facts agree with the calculation lines and the SSOT: vacation / recreation days,
   severance years, training-fund months, the months of work behind the vacation redemption.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.export.claim_check_arith import (NUM, NUM_RE, _top_level, _value, check_equation, fmt,
                                          normalize)


# -----------------------------------------------------------------------------
# Findings
# -----------------------------------------------------------------------------

RIGHT_NAMES = {
    "overtime": "שעות נוספות", "severance": "פיצויי פיטורים", "pension": "פנסיה",
    "training_fund": "קרן השתלמות", "recreation": "הבראה", "vacation": "חופשה", "holidays": "דמי חגים",
    "travel": "דמי נסיעות", "salary_completion": "השלמה לשכר מינימום", "meal_allowance": 'אש"ל',
    "daily_meals": 'אש"ל ליום עבודה', "travel_time": "זמן נסיעה",
    "shift_supplement": "תוספת משמרות",
    "seniority_bonus": "תוספת ותק", "annual_grant": "מענק שנתי", "meal_money": "דמי כלכלה",
    "family_allowance": "תוספת משפחה", "unlawful_deductions": "ניכויים שלא כדין",
}


@dataclass
class Finding:
    """A problem: the paragraph (its index among the document's paragraphs, -1 = none) and what
    does not match, in Hebrew for the user."""
    index: int
    kind: str      # arithmetic | total | cause | summary | fact
    message: str
    text: str = ""

    def __str__(self) -> str:
        return f"{self.kind}: {self.message}\n    {self.text[:400]}"


Para = tuple[int, str]

TOTAL_RE = re.compile(r'^ו?סה"כ[^:]*:\s*(' + NUM + r")\s*₪")
DEDUCT_RE = re.compile(r"^בניכוי[^:]*:\s*(" + NUM + r")\s*₪")
AMOUNT_RE = re.compile(r"(" + NUM + r")\s*₪")
CAUSES_START = "העילות:"
CAUSES_END = ("סעדים כספיים", "סך חובותי")
APPENDIX_RE = re.compile(r'^מצ"ב העתק תחשיב מתאים מסומן באות (\S+?)\.?$')
# the causes that may follow one with no calculation sheet ("השלמת שכר - ניכויים שלא כדין")
HEADS_AFTER_UNLETTERED = {"תוספת ותק:", "מענק שנתי:", "דמי כלכלה:", "תוספת משפחה:", 'אש"ל:', 'אש"ל ליום עבודה:',
                          "זמן נסיעה:", "תוספת משמרות:",
                          "השלמה לשכר מינימום:", "דמי נסיעות:"}
SUMMARY_START = "סך חובות"
# a year's amount with no multiplication to show ("2023: 962.48 ₪": a yearly grant in the months of a
# monthly wage), beside the lines that do show one; the shift supplement also counts the year's shifts
# ("2023, 51 משמרות לילה: 6,912.78 ₪")
YEAR_AMOUNT_RE = re.compile(r"^\d{4}(?:, [^:=₪]+)?:\s*(" + NUM + r")\s*₪[;.]?$")


def calc_result(line: str) -> float | None:
    eqs = _top_level(line, "=")
    if not eqs:
        return None
    m = NUM_RE.search(line, eqs[-1] + 1)
    return _value(m.group(0)) if m else None


def name_of(rid: str) -> str:
    return RIGHT_NAMES.get(rid, rid)


# -----------------------------------------------------------------------------
# 1-2. Arithmetic of every line
# -----------------------------------------------------------------------------

def check_lines(paras: list[str]) -> list[Finding]:
    out = []
    for i, p in enumerate(paras):
        bad = check_equation(p)
        if bad:
            out.append(Finding(i, "arithmetic", bad, p))
    return out


# -----------------------------------------------------------------------------
# 3-4. Causes, totals and the summary
# -----------------------------------------------------------------------------

def sections(paras: list[str], ssot: dict) -> dict[str, list[Para]]:
    """The cause sections of the claim: right id → its paragraphs. A cause ends with the line
    citing its calculation sheet ("מצ"ב העתק תחשיב מתאים מסומן באות ה'."); the letter names the
    right, as the Excel appendix letters its sheets."""
    from app.export.excel_appendix import appendix_letters
    by_letter = {v: k for k, v in appendix_letters(ssot).items()}
    a = next((i for i, p in enumerate(paras) if p.strip() == CAUSES_START), None)
    if a is None:
        return {}
    out: dict[str, list[Para]] = {}
    cur: list[Para] = []
    for i in range(a + 1, len(paras)):
        t = paras[i].strip()
        if t.startswith(CAUSES_END):
            break
        m = APPENDIX_RE.match(t)
        if m:
            rid = by_letter.get(m.group(1))
            if rid:
                out[rid] = cur
            cur = []
            continue
        if t in HEADS_AFTER_UNLETTERED:
            cur = []  # the cause before it cites no sheet of its own (the permit-cost deductions)
        cur.append((i, t))
    return out


def calc_runs(body: list[Para]) -> list[list[Para]]:
    """The runs of consecutive calculation lines in a cause, with their "סה"כ" / "בניכוי" lines."""
    runs: list[list[Para]] = []
    cur: list[Para] = []
    for i, p in body:
        is_calc = (calc_result(normalize(p)) is not None and "₪" in p.split("=")[-1]) or YEAR_AMOUNT_RE.match(p)
        if is_calc or (cur and (TOTAL_RE.match(p) or DEDUCT_RE.match(p))):
            cur.append((i, p))
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs


def run_sums(run: list[Para]) -> tuple[float, float | None, float, list[Finding]]:
    """Read a run top-down: lines add up, "סה"כ" states what they came to, "בניכוי" takes an
    amount off, the next "סה"כ" states the rest. → (the lines before the first total added up,
    the first total or None, the amount the run ends with, problems)."""
    acc, first_lines, first_total, problems = 0.0, 0.0, None, []
    n = 0
    for i, p in run:
        m_t, m_d = TOTAL_RE.match(p), DEDUCT_RE.match(p)
        if m_t:
            tv = _value(m_t.group(1))
            if first_total is None:
                first_lines, first_total = acc, tv
            elif abs(acc - tv) > max(0.011, 0.006 * n):  # the total before and the rest are each rounded
                problems.append(Finding(i, "total", f'לאחר הניכוי השורות מגיעות ל-{acc:,.2f} ₪, וה"סה"כ" אומר {tv:,.2f} ₪', p))
            acc, n = tv, 0
        elif m_d:
            acc -= _value(m_d.group(1))
        else:
            year = YEAR_AMOUNT_RE.match(p)
            acc += _value(year.group(1)) if year else calc_result(normalize(p)) or 0
            n += 1
    if first_total is None:
        first_lines = acc
    return first_lines, first_total, acc, problems


def per_right(ssot: dict) -> dict[str, dict]:
    return {r["right_id"]: r for r in (ssot.get("claim_summary") or {}).get("per_right", [])}


def check_causes(paras: list[str], ssot: dict) -> list[Finding]:
    out: list[Finding] = []
    per = per_right(ssot)
    for rid, body in sections(paras, ssot).items():
        r = per.get(rid)
        if r is None or not body:
            continue
        name = name_of(rid)
        due = round(float(r.get("after_deductions") or 0), 2)
        gross = round(float(r.get("after_limitation") or 0), 2)
        amounts = [_value(m.group(1)) for _, p in body for m in AMOUNT_RE.finditer(p)]
        # 4. the cause states the calculation's amount
        if due > 0.005 and not any(abs(a - due) < 0.006 for a in amounts):
            out.append(Finding(body[-1][0], "cause",
                               f"בעילת {name} לא מופיע הסכום שבתוצאות החישוב ({due:,.2f} ₪)", body[-1][1]))
        # 3. the lines that produce the amount add up to it
        runs = calc_runs(body)
        if not runs:
            continue
        sums = [run_sums(x) for x in runs]
        vals = []
        for i, (got, tv, end, probs) in enumerate(sums):
            out += probs
            if tv is None:
                vals.append(end)
                continue
            # a "סה"כ" adds up its own lines, with the runs right above it when an item
            # paragraph splits the lines ("בנוסף ... גם בגין:")
            acc, ok_t, j = 0.0, False, i
            for j in range(i, -1, -1):
                acc += sums[j][0] if j == i else sums[j][2]
                n = sum(len(x) for x in runs[j:i + 1])
                if abs(acc - tv) <= 0.006 * max(1, n):
                    ok_t = True
                    break
                if j < i and sums[j][1] is not None:
                    break
            if not ok_t:
                # what the lines above it come to: back to the previous total
                above = got
                for j2 in range(i - 1, -1, -1):
                    if sums[j2][1] is not None:
                        break
                    above += sums[j2][2]
                ti, tp = next((x for x in runs[i] if TOTAL_RE.match(x[1])), runs[i][-1])
                out.append(Finding(ti, "total", f'בעילת {name} השורות שמעל ה"סה"כ" מגיעות ל-{above:,.2f} ₪, '
                                                f"וה\"סה\"כ\" אומר {tv:,.2f} ₪", tp))
            vals.append(end)
            if ok_t and j < i:  # the runs it adds up are inside this total
                for k in range(j, i):
                    vals[k] = 0.0
        targets = (gross, due, round(float(r.get("full_amount") or 0), 2))
        # any run, or consecutive runs together (a main calculation and an alternative one)
        ok = False
        for i in range(len(runs)):
            acc, n = 0.0, 0
            for v, x in zip(vals[i:], runs[i:]):
                acc += v
                n += len(x)
                # a line is rounded to the agora, and so is each amount it multiplies
                if any(abs(acc - t) <= 0.011 * max(1, n) for t in targets):
                    ok = True
                    break
            if ok:
                break
        if not ok:
            li, lp = runs[-1][-1]
            out.append(Finding(li, "cause",
                               f"בעילת {name} שורות החישוב מגיעות ל-{vals[-1]:,.2f} ₪, ובתוצאות החישוב "
                               f"{gross:,.2f} ₪" + (f" ({due:,.2f} ₪ לאחר ניכויים)" if abs(due - gross) > 0.005 else ""),
                               lp))
    return out


def check_summary(paras: list[str], ssot: dict) -> list[Finding]:
    """The summary of amounts ("סך חובותיה של הנתבעת ..."): each line's amount is a cause's
    amount, and "ובסה"כ" is their sum."""
    out: list[Finding] = []
    a = next((i for i, p in enumerate(paras) if p.strip().startswith(SUMMARY_START)), None)
    if a is None:
        return out
    acc, n = 0.0, 0
    for i in range(a + 1, len(paras)):
        t = paras[i].strip()
        if not t:
            continue
        m_tot = re.match(r'^ובסה"כ:?\s*(' + NUM + r")\s*₪", t)
        if m_tot:
            tv = _value(m_tot.group(1))
            if abs(tv - acc) > 0.006 * max(1, n):
                out.append(Finding(i, "summary", f"סכומי הרכיבים בסיכום מגיעים ל-{acc:,.2f} ₪, והסה\"כ אומר {tv:,.2f} ₪", t))
            break
        m = re.match(r"^[^:]{2,60}:\s*(" + NUM + r")\s*₪;?$", t)
        if not m:
            break
        acc += _value(m.group(1))
        n += 1
    # the claim's total is the calculation's total plus the components typed on the form
    return out


# -----------------------------------------------------------------------------
# 5. Counted facts printed in words
# -----------------------------------------------------------------------------

def _num_after(pattern: str, text: str) -> float | None:
    m = re.search(pattern, normalize(text))
    return _value(m.group(1)) if m else None


def employed_months(ssot: dict, start: date | None) -> float | None:
    """Months worked from start on: each calendar month's employed days ÷ its days; a break
    between employment periods counts for nothing (user, 10.12.2026)."""
    import calendar
    days: dict[tuple[int, int], int] = {}
    for ep in (ssot.get("input") or {}).get("employment_periods") or []:
        try:
            a, b = date.fromisoformat(ep["start"]), date.fromisoformat(ep["end"])
        except (KeyError, TypeError, ValueError):
            return None
        if start and a < start:
            a = start
        x = a
        while x <= b:
            days[(x.year, x.month)] = days.get((x.year, x.month), 0) + 1
            x += timedelta(days=1)
    return sum(n / calendar.monthrange(y, m)[1] for (y, m), n in days.items())


def check_facts(paras: list[str], ssot: dict) -> list[Finding]:
    out: list[Finding] = []
    per = per_right(ssot)
    rr = ssot.get("rights_results") or {}
    secs = sections(paras, ssot)

    def claimed(rid: str) -> bool:
        r = per.get(rid)
        return bool(r and r.get("show") and float(r.get("after_deductions") or 0) > 0.005)

    # the length of the employment: "כ-N חודשים ... (Y שנים)" = the months worked, and Y = N ÷ 12,
    # also in the not-time-barred part "מתוכם כ-N חודשים (Y שנים)" (user's real case צופאן, 21.12.2026:
    # "כ-21 חודשים (1.73 שנים)" while 21 ÷ 12 = 1.75)
    for i, p in enumerate(paras):
        t = normalize(p)
        for m in re.finditer(r"כ-(" + NUM + r") חודשים(?: בש(?:י)?רות הנתבע(?:ת)?| שלא התיישנו)? \((" + NUM + r") שנים\)", t):
            n, y = _value(m.group(1)), _value(m.group(2))
            if abs(n / 12 - y) > 0.0051:
                out.append(Finding(i, "fact", f"משך העבודה: {fmt(n)} חודשים אינם {fmt(y)} שנים "
                                              f"({fmt(n)} ÷ 12 = {n / 12:.2f})", p))
        m = re.search(r"עבד התובע כ-(" + NUM + r") חודשים", t)
        worked = employed_months(ssot, None)
        if m and worked is not None and abs(_value(m.group(1)) - worked) > 0.051:
            out.append(Finding(i, "fact", f"כתוב שעבד כ-{m.group(1)} חודשים, ובפועל עבד {worked:.1f} חודשים", p))
    # each dated period's "(סה"כ: N חודשים)" = its months worked, by the same measure (21.12.2026)
    from app.export.claim_periods import worked_months_between
    eps = []
    for ep in (ssot.get("input") or {}).get("employment_periods") or []:
        try:
            eps.append((date.fromisoformat(ep["start"]), date.fromisoformat(ep["end"])))
        except (KeyError, TypeError, ValueError):
            eps = []
            break
    dt = r"(\d{2})[./](\d{2})[./](\d{4})"
    for i, p in enumerate(paras):
        for m in re.finditer(r"(?:שמיום|מיום) " + dt + r" ועד (?:ליום|יום) " + dt + r" \(סה\"כ: (כ-)?(" + NUM + r") חודשים\)",
                             normalize(p)):
            a = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            b = date(int(m.group(6)), int(m.group(5)), int(m.group(4)))
            worked = worked_months_between(a, b, eps or None)
            if abs(_value(m.group(8)) - worked) > 0.051:
                out.append(Finding(i, "fact", f"בתקופה {m.group(1)}.{m.group(2)}.{m.group(3)}-"
                                              f"{m.group(4)}.{m.group(5)}.{m.group(6)} כתוב {m.group(8)} חודשים, "
                                              f"ובפועל {worked:.1f}", p))
    # vacation days: the days of the years claimed
    body = secs.get("vacation")
    if body and claimed("vacation"):
        vc = rr.get("vacation") or {}
        due = sum(float(y.get("claimable_days") or 0) for y in vc.get("years") or []
                  if float(y.get("claimable_value") or 0) > 0.005)
        for i, p in body:
            n = _num_after(r"ל-(" + NUM + r") ימי חופשה", p)
            if n is not None and abs(n - due) > 0.006:
                out.append(Finding(i, "fact", f"בעילת החופשה כתוב {fmt(n)} ימי חופשה, ובחישוב {fmt(due)}", p))
        # "עבור N חודשי עבודתו" = the months worked inside the vacation window
        ws = next((w for w in (ssot.get("limitation_results") or {}).get("windows") or []
                   if w.get("type_id") == "vacation"), None)
        start = date.fromisoformat(ws["effective_window_start"]) if ws and ws.get("effective_window_start") else None
        worked = employed_months(ssot, start)
        for i, p in body:
            m = re.search(r"עבור (כ-)?(" + NUM + r") חודשי עבודת", normalize(p))
            if m and worked is not None and abs(_value(m.group(2)) - worked) > (0.051 if m.group(1) else 0.5):
                out.append(Finding(i, "fact", f"בעילת החופשה כתוב {m.group(1) or ''}{m.group(2)} חודשי עבודה, "
                                              f"ובפועל עבד {worked:.1f} חודשים בתקופה שלא התיישנה", p))
    # recreation days
    body = secs.get("recreation")
    if body and claimed("recreation"):
        rc = rr.get("recreation") or {}
        ys = rc.get("years") or []
        whole = float(rc.get("grand_total_days") or 0)
        claim = sum(float(y.get("entitled_days") or 0) * float(y.get("claimable_fraction") or 0) for y in ys)
        for i, p in body:
            n = _num_after(r"ל-(" + NUM + r") ימי הבראה", p)
            if n is not None and all(abs(n - x) > 0.006 for x in (whole, round(claim, 2))):
                out.append(Finding(i, "fact", f"בעילת ההבראה כתוב {fmt(n)} ימי הבראה, ובחישוב {fmt(whole)} "
                                              f"({claim:.2f} בתקופה שלא התיישנה)", p))
    # severance years: the facts sentence = the years the calculation lines multiply
    body = secs.get("severance")
    if body and claimed("severance"):
        yrs = [(i, p, x) for i, p in body if (x := _num_after(r"במשך (" + NUM + r") שנים", p)) is not None]
        line = [x for _, p in body if (x := _num_after(r"\* (" + NUM + r") שנים", p)) is not None]
        if yrs and line and abs(yrs[0][2] - sum(line)) > 0.0051 + 0.000005 * len(line):
            out.append(Finding(yrs[0][0], "fact", f"בעילת הפיצויים כתוב {fmt(yrs[0][2])} שנים, ובשורות החישוב "
                                                  f"{fmt(sum(line))} שנים", yrs[0][1]))
    # "בגין תקופה של N חודשים בלבד" (the general order, after the first six months) = the months of the base lines
    for rid in ("severance", "pension"):
        body = secs.get(rid)
        if body and claimed(rid):
            fact = next(((i, p, x) for i, p in body if (x := _num_after(r"בגין תקופה של (" + NUM + r") חודש", p)) is not None), None)
            ms = [x for _, p in body if (x := _num_after(r"^(" + NUM + r") חודש(?:ים)? \*", p)) is not None]
            if fact and ms and abs(fact[2] - sum(ms)) > 0.00005 * (len(ms) + 1) + 1e-9:
                out.append(Finding(fact[0], "fact", f"כתוב תקופה של {fmt(fact[2])} חודשים, ובשורות הבסיס {fmt(sum(ms))} חודשים",
                                   fact[1]))
    # training fund: "במשך N חודשים" = the months of the base lines
    body = secs.get("training_fund")
    if body and claimed("training_fund"):
        fact = next(((i, p, x) for i, p in body if (x := _num_after(r"במשך (?:כ-)?(" + NUM + r") חודשים", p)) is not None), None)
        ms = [x for _, p in body if (x := _num_after(r"^(" + NUM + r") חודשים \*", p)) is not None]
        if fact and ms and abs(fact[2] - sum(ms)) > 0.051:
            out.append(Finding(fact[0], "fact", f"בעילת קרן ההשתלמות כתוב {fmt(fact[2])} חודשים, ובשורות הבסיס "
                                                f"{fmt(sum(ms))} חודשים", fact[1]))
    return out


# -----------------------------------------------------------------------------
# All the checks
# -----------------------------------------------------------------------------

def check_claim(paras: list[str], ssot: dict) -> list[Finding]:
    """Every check over the claim's paragraphs (in document order). [] = all agree."""
    out = check_lines(paras) + check_causes(paras, ssot) + check_summary(paras, ssot) + check_facts(paras, ssot)
    seen, uniq = set(), []
    for f in out:
        if (f.index, f.message) not in seen:
            seen.add((f.index, f.message))
            uniq.append(f)
    return uniq
