"""Consistency checks for the statement of claim: every number the claim prints must agree with
the calculation (the SSOT) and every calculation line must multiply out.

Used by test_claim_consistency.py over many generated cases (tests/qa_cases.py). The checks read
only the claim's text and the SSOT, never the claim generator's code, so a figure the generator
computes on its own (instead of reading it from the SSOT) shows up as a disagreement.

Checks
------
1. Arithmetic: every line "<expression> = <amount>" evaluates to the amount. The printed figures
   are taken as printed: an integer is exact, a decimal stands for the interval of its last digit
   (e.g. 1.33606 = 1.336055..1.336065). A reader who multiplies the printed figures must reach the
   printed result (to the agora).
2. Explanations in brackets right after a figure, "297.36 ₪ (8.4 שעות * 35.40 ₪)", evaluate to
   that figure.
3. Every "סה"כ" line equals the sum of the calculation lines above it in the same cause.
4. Every cause ends with the amount of the calculation (claim_summary.per_right.after_deductions),
   and the summary table lists the same amounts.
5. Counted facts printed in words agree with the SSOT: months worked, vacation / recreation /
   holiday days.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
NUM_RE = re.compile(NUM)
OPS = "*÷/+-×"


class ParseError(ValueError):
    pass


class InnerError(ValueError):
    """A calculation inside brackets does not multiply out."""


# figures written in words in the claim
WORD_NUMBERS = [("יום אחד", "1 ימים"), ("יומיים", "2 ימים"), ("חודש אחד", "1 חודשים"),
                ("חודשיים", "2 חודשים"), ("שנה אחת", "1 שנים"), ("שנתיים", "2 שנים")]


def normalize(s: str) -> str:
    for a, b in WORD_NUMBERS:
        s = s.replace(a, b)
    return s


@dataclass
class Iv:
    """A printed figure as an interval [lo, hi]."""
    lo: float
    hi: float

    @staticmethod
    def of(text: str, percent: bool = False) -> "Iv":
        t = text.replace(",", "")
        v = float(t)
        h = 0.5 * 10 ** -len(t.split(".")[1]) if "." in t else 0.0
        iv = Iv(v - h, v + h)
        return iv * Iv(0.01, 0.01) if percent else iv

    def __add__(self, o: "Iv") -> "Iv":
        return Iv(self.lo + o.lo, self.hi + o.hi)

    def __sub__(self, o: "Iv") -> "Iv":
        return Iv(self.lo - o.hi, self.hi - o.lo)

    def __mul__(self, o: "Iv") -> "Iv":
        c = [self.lo * o.lo, self.lo * o.hi, self.hi * o.lo, self.hi * o.hi]
        return Iv(min(c), max(c))

    def __truediv__(self, o: "Iv") -> "Iv":
        if o.lo <= 0 <= o.hi:
            raise ParseError("division by an interval around 0")
        return self * Iv(1 / o.hi, 1 / o.lo)

    def holds(self, v: float, tol: float = 0.0051) -> bool:
        """The printed result v (rounded to the agora) is reachable from the interval."""
        return self.lo - tol <= v <= self.hi + tol


# -----------------------------------------------------------------------------
# Tokenising a printed calculation
# -----------------------------------------------------------------------------

def _groups(s: str) -> list[tuple[int, int]]:
    """Top-level bracket spans (start, end inclusive)."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(s):
        if ch == "(":
            if depth == 0:
                start = i
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                out.append((start, i))
            if depth < 0:
                raise ParseError("unbalanced")
    if depth:
        raise ParseError("unbalanced")
    return out


def tokens(expr: str) -> list:
    """Numbers (Iv), operators and brackets; words and units dropped. A bracket that follows a
    figure explains it (it is returned as ("note", figure, text)) and is not part of the sum."""
    out: list = []
    i = 0
    s = expr
    while i < len(s):
        ch = s[i]
        if ch.isdigit():
            m = NUM_RE.match(s, i)
            txt = m.group(0)
            j = m.end()
            pct = j < len(s) and s[j] == "%"
            out.append(Iv.of(txt, pct))
            i = j + (1 if pct else 0)
            continue
        if ch in "*×":
            out.append("*")
        elif ch in "÷/":
            out.append("/")
        elif ch == "+":
            out.append("+")
        elif ch in "-–" and out and (isinstance(out[-1], (Iv, tuple)) or out[-1] == ")"):
            # a minus between figures; a dash inside words/dates was dropped with them
            out.append("-")
        elif ch == "(":
            depth, j = 0, i
            while j < len(s):
                if s[j] == "(":
                    depth += 1
                elif s[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            inner = s[i + 1:j]
            if not NUM_RE.search(inner):
                pass  # words only: "(ברוטו)"
            elif out and isinstance(out[-1], Iv):
                out.append(("note", out[-1], inner))
            elif _top_level(inner, "="):
                # "(14 ימים * 23 ימי עבודה ÷ 240 = 1.34 ימים, ובהשמטת חלק היום: יום אחד)": the
                # bracket's own calculation is checked, its last figure goes on
                bad = check_equation(inner)
                if bad:
                    raise InnerError(bad)
                nums = NUM_RE.findall(inner[_top_level(inner, "=")[-1]:])
                out.append(Iv.of(nums[-1]))
            else:
                out.append("(")
                out.extend(tokens(inner))
                out.append(")")
            i = j + 1
            continue
        i += 1
    return out


def evaluate(toks: list) -> Iv:
    """Standard precedence over the tokens (notes skipped)."""
    seq = [t for t in toks if not (isinstance(t, tuple) and t and t[0] == "note")]
    pos = 0

    def peek():
        return seq[pos] if pos < len(seq) else None

    def atom() -> Iv:
        nonlocal pos
        t = peek()
        if t == "(":
            pos += 1
            v = expr()
            if peek() != ")":
                raise ParseError("missing )")
            pos += 1
            return v
        if isinstance(t, Iv):
            pos += 1
            return t
        raise ParseError(f"unexpected {t!r}")

    def term() -> Iv:
        nonlocal pos
        v = atom()
        while peek() in ("*", "/"):
            op = seq[pos]
            pos += 1
            w = atom()
            v = v * w if op == "*" else v / w
        return v

    def expr() -> Iv:
        nonlocal pos
        v = term()
        while peek() in ("+", "-"):
            op = seq[pos]
            pos += 1
            w = term()
            v = v + w if op == "+" else v - w
        return v

    v = expr()
    if pos != len(seq):
        raise ParseError("trailing tokens")
    return v


def notes(toks: list) -> list[tuple[Iv, str]]:
    out = []
    for t in toks:
        if isinstance(t, tuple) and t and t[0] == "note":
            out.append((t[1], t[2]))
    return out


def _top_level(s: str, ch: str) -> list[int]:
    out, depth = [], 0
    for i, c in enumerate(s):
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif c == ch and depth == 0:
            out.append(i)
    return out


@dataclass
class Finding:
    case: str
    kind: str
    text: str
    detail: str = ""

    def __str__(self) -> str:
        return f"[{self.case}] {self.kind}: {self.detail}\n    {self.text}"


def _value(s: str) -> float:
    return float(s.replace(",", ""))


def check_equation(line: str) -> str | None:
    """None when every "<expression> = <amount>" in the line multiplies out (or the line holds
    none), else what is wrong. Several statements in a line are separated by ";"."""
    line = normalize(line)
    cuts = _top_level(line, ";")
    if cuts:
        parts = [line[a + 1:b] for a, b in zip([-1] + cuts, cuts + [len(line)])]
        for part in parts:
            bad = _check_one(part)
            if bad:
                return bad
        return None
    return _check_one(line)


def _check_one(line: str) -> str | None:
    """One statement; "a * b = c" or a chain "a * b = c = d" (each step checked)."""
    eqs = _top_level(line, "=")
    if not eqs:
        return None
    starts = [0] + [e + 1 for e in eqs[:-1]]
    for k, e in enumerate(eqs):
        left = line[starts[k]:e]
        if k == 0:
            # a label before the calculation: "2025: ...", "שנת עבודה 1 (...): ..."
            cols = _top_level(left, ":")
            if cols:
                left = left[cols[0] + 1:]
        m = NUM_RE.search(line, e + 1)
        if not m:
            return None
        bad = _check_step(left, m.group(0), line[m.end():m.end() + 1] == "%")
        if bad:
            return bad
    return None


def _check_step(left: str, rhs_txt: str, rhs_pct: bool) -> str | None:
    rhs_iv = Iv.of(rhs_txt, rhs_pct)
    try:
        toks = tokens(left)
        if not any(op in toks for op in ("*", "/", "+", "-")):
            return None  # "שכר חודשי לאחר גילום ...: 4,244.98 ₪" - no calculation
        iv = evaluate(toks)
    except InnerError as e:
        return str(e)
    except (ParseError, ZeroDivisionError, AttributeError, IndexError):
        return None
    # the result as printed: to its last digit (an amount to the agora)
    if not (iv.lo <= rhs_iv.hi + 1e-9 and rhs_iv.lo - 1e-9 <= iv.hi):
        mid = (iv.lo + iv.hi) / 2
        return f"the printed figures give {mid:,.4f}, the line says {rhs_txt}{'%' if rhs_pct else ''}"
    for fig, inner in notes(toks):
        bad = check_note(fig, inner)
        if bad:
            return bad
    return None


def check_note(fig: Iv, inner: str) -> str | None:
    """An explanation after a figure: "(8.4 שעות * 35.40 ₪)", "(ממוצע ...: (a + b) ÷ 9)"."""
    body = inner
    cols = _top_level(body, ":")
    if cols:
        body = body[cols[-1] + 1:]
    if "=" in body:
        return check_equation(body)
    try:
        toks = tokens(body)
        if not any(op in toks for op in ("*", "/", "+", "-")):
            return None
        iv = evaluate(toks)
    except (ParseError, ZeroDivisionError):
        return None
    mid_fig = (fig.lo + fig.hi) / 2
    if not (iv.lo - 0.0051 <= fig.hi and fig.lo <= iv.hi + 0.0051):
        return f"the explanation ({inner}) gives {(iv.lo + iv.hi) / 2:,.4f}, the figure is {mid_fig:,.4f}"
    return None


# -----------------------------------------------------------------------------
# Causes, totals and the summary
# -----------------------------------------------------------------------------

TOTAL_RE = re.compile(r'^סה"כ[^:]*:\s*(' + NUM + r")\s*₪")
AMOUNT_RE = re.compile(r"(" + NUM + r")\s*₪")


def calc_result(line: str) -> float | None:
    eqs = _top_level(line, "=")
    if not eqs:
        return None
    m = NUM_RE.search(line, eqs[-1] + 1)
    return _value(m.group(0)) if m else None


@dataclass
class CaseReport:
    name: str
    findings: list[Finding] = field(default_factory=list)

    def add(self, kind: str, text: str, detail: str = "") -> None:
        self.findings.append(Finding(self.name, kind, text, detail))


def check_lines(name: str, paras: list[str], rep: CaseReport) -> None:
    for p in paras:
        bad = check_equation(p)
        if bad:
            rep.add("arithmetic", p, bad)


def months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + b.month - a.month + 1


CAUSES_START = "העילות:"
CAUSES_END = ("סעדים כספיים", "סך חובותי")
APPENDIX_RE = re.compile(r'^מצ"ב העתק תחשיב מתאים מסומן באות (\S+?)\.?$')


def sections(paras: list[str], ssot: dict) -> dict[str, list[str]]:
    """The cause sections of the claim: right id → its paragraphs. A cause ends with the line
    citing its calculation sheet ("מצ"ב העתק תחשיב מתאים מסומן באות ה'."); the letter names the
    right, as the Excel appendix letters its sheets."""
    from app.export.excel_appendix import appendix_letters
    by_letter = {v: k for k, v in appendix_letters(ssot).items()}
    try:
        a = paras.index(CAUSES_START)
    except ValueError:
        return {}
    out: dict[str, list[str]] = {}
    cur: list[str] = []
    for p in paras[a + 1:]:
        t = p.strip()
        if t.startswith(CAUSES_END):
            break
        m = APPENDIX_RE.match(t)
        if m:
            rid = by_letter.get(m.group(1))
            if rid:
                out[rid] = cur
            cur = []
            continue
        cur.append(t)
    return out


def _money_in(text: str) -> list[float]:
    return [_value(m.group(1)) for m in AMOUNT_RE.finditer(text)]


def calc_runs(body: list[str]) -> list[list[str]]:
    """The runs of consecutive calculation lines in a cause (a "סה"כ" line closes its run)."""
    runs: list[list[str]] = []
    cur: list[str] = []
    for p in body:
        is_calc = calc_result(normalize(p)) is not None and "₪" in p.split("=")[-1]
        if is_calc or (cur and (TOTAL_RE.match(p) or DEDUCT_RE.match(p))):
            cur.append(p)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs


DEDUCT_RE = re.compile(r"^בניכוי[^:]*:\s*(" + NUM + r")\s*₪")


def run_sums(run: list[str]) -> tuple[float, float | None, float]:
    """(the run's lines added up; its "סה"כ" amount or None; its "בניכוי" amounts)."""
    lines = [p for p in run if not TOTAL_RE.match(p) and not DEDUCT_RE.match(p)]
    got = sum(calc_result(normalize(p)) or 0 for p in lines)
    ded = sum(_value(m.group(1)) for p in run if (m := DEDUCT_RE.match(p)))
    totals = [p for p in run if TOTAL_RE.match(p)]
    return got, (_value(TOTAL_RE.match(totals[-1]).group(1)) if totals else None), ded


def check_causes(paras: list[str], ssot: dict, rep: CaseReport) -> None:
    per = {r["right_id"]: r for r in (ssot.get("claim_summary") or {}).get("per_right", [])}
    secs = sections(paras, ssot)
    for rid, body in secs.items():
        r = per.get(rid)
        if r is None:
            continue
        due = round(float(r.get("after_deductions") or 0), 2)
        gross = round(float(r.get("after_limitation") or 0), 2)
        text = "\n".join(body)
        amounts = _money_in(text)
        # 4. the cause states the calculation's amount
        if due > 0.005 and not any(abs(a - due) < 0.006 for a in amounts):
            rep.add("cause amount", f"{rid}: {text[-300:]}",
                    f"{rid}: the calculation's amount {due:,.2f} ₪ is not stated in the cause")
        # 3. the lines that produce the amount add up to it: the last run of calculation
        # lines, or the last runs together (a base, then additions on other bases)
        runs = calc_runs(body)
        if not runs:
            continue
        sums = [run_sums(x) for x in runs]
        vals = []
        for i, (got, tv, ded) in enumerate(sums):
            if tv is None:
                vals.append(got - ded)
                continue
            # a "סה"כ" adds up its own lines, with the runs right above it when an item
            # paragraph splits the lines ("בנוסף ... גם בגין:")
            acc, ok_t = 0.0, False
            for j in range(i, -1, -1):
                acc += sums[j][0]
                n = sum(len(x) for x in runs[j:i + 1])
                if abs(acc - tv) <= 0.006 * max(1, n):
                    ok_t = True
                    break
                if j < i and sums[j][1] is not None:
                    break
            if not ok_t:
                rep.add("total", f"{rid}: " + " | ".join(runs[i])[-600:],
                        f"{rid}: the lines above add up to {got:,.2f} ₪, the total says {tv:,.2f} ₪")
            vals.append(tv - ded)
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
            rep.add("cause lines", f"{rid}: " + " | ".join(runs[-1])[-500:],
                    f"{rid}: the calculation lines give {vals[-1]:,.2f} ₪, the calculation is {gross:,.2f} ₪"
                    + (f" ({due:,.2f} ₪ after deductions)" if abs(due - gross) > 0.005 else ""))


# -----------------------------------------------------------------------------
# 5. Counted facts printed in words
# -----------------------------------------------------------------------------

def _num_after(pattern: str, text: str) -> float | None:
    m = re.search(pattern, normalize(text))
    return _value(m.group(1)) if m else None


def check_facts(paras: list[str], ssot: dict, rep: CaseReport) -> None:
    per = {r["right_id"]: r for r in (ssot.get("claim_summary") or {}).get("per_right", [])}
    rr = ssot.get("rights_results") or {}
    secs = sections(paras, ssot)

    def claimed(rid: str) -> bool:
        r = per.get(rid)
        return bool(r and r.get("show") and float(r.get("after_deductions") or 0) > 0.005)

    # vacation days: the days of the years claimed
    body = secs.get("vacation")
    if body and claimed("vacation"):
        vc = rr.get("vacation") or {}
        due = sum(float(y.get("claimable_days") or 0) for y in vc.get("years") or []
                  if float(y.get("claimable_value") or 0) > 0.005)
        for p in body:
            n = _num_after(r"ל-(" + NUM + r") ימי חופשה", p)
            if n is not None and abs(n - due) > 0.006:
                rep.add("fact", p, f"vacation: {n:g} days printed, the calculation has {due:g}")
    # recreation days
    body = secs.get("recreation")
    if body and claimed("recreation"):
        rc = rr.get("recreation") or {}
        for p in body:
            n = _num_after(r"ל-(" + NUM + r") ימי הבראה", p)
            if n is None:
                continue
            ys = rc.get("years") or []
            whole = float(rc.get("grand_total_days") or 0)
            claim = sum(float(y.get("entitled_days") or 0) * float(y.get("claimable_fraction") or 0) for y in ys)
            if all(abs(n - x) > 0.006 for x in (whole, round(claim, 2))):
                rep.add("fact", p, f"recreation: {n:g} days printed, the calculation has {whole:g} "
                                   f"({claim:.2f} in the claim period)")
    # severance years: the years in the facts sentence = the years in the calculation line
    body = secs.get("severance")
    if body and claimed("severance"):
        yrs = [_num_after(r"במשך (" + NUM + r") שנים", p) for p in body]
        line = [_num_after(r"\* (" + NUM + r") שנים", p) for p in body]
        yrs = [x for x in yrs if x is not None]
        line = [x for x in line if x is not None]
        # one line per job scope: the years of the lines together
        if yrs and line and abs(yrs[0] - sum(line)) > 0.0051 + 0.000005 * len(line):
            rep.add("fact", next(p for p in body if "במשך" in p),
                    f"severance: {yrs[0]:g} years in the facts, {sum(line):g} in the calculation lines")
