"""The arithmetic of a printed calculation line (claim_check.py): "a * b = c" multiplies out with
the figures as printed. An integer is exact, a decimal stands for the interval of its last digit."""


from __future__ import annotations

import re
from dataclasses import dataclass

NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
NUM_RE = re.compile(NUM)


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
    def of(text: str, percent: bool = False, result: bool = False) -> "Iv":
        t = text.replace(",", "")
        v = float(t)
        places = len(t.split(".")[1]) if "." in t else 0
        # a rate set by law or order (6.5%, 7.1%, 12.5%) is exact when it is multiplied; a longer
        # percentage (a job scope 47.619%), a result and every other decimal stand for the
        # interval of their last digit
        exact = places == 0 or (percent and places <= 2 and not result)
        h = 0.0 if exact else 0.5 * 10 ** -places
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
    rhs_iv = Iv.of(rhs_txt, rhs_pct, result=True)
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
        return f"התרגיל לפי המספרים שבשורה יוצא {fmt(mid)}, והשורה אומרת {rhs_txt}{'%' if rhs_pct else ''}"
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
        return f"ההסבר בסוגריים ({inner}) יוצא {fmt((iv.lo + iv.hi) / 2)}, והמספר שלפניו {fmt(mid_fig)}"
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




def fmt(x: float) -> str:
    s = f"{x:,.4f}".rstrip("0").rstrip(".")
    return s
