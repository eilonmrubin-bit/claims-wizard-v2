"""One wording for the whole Excel appendix (user, 21.12.2026): "ביטוח לאומי" is written ב"ל (defined once,
at its first use: 'ביטוח לאומי (להלן: ב"ל)'), and every ש"ח is the ₪ sign.

Kept in full: the institution's name ("המוסד לביטוח לאומי"), the law's name ("חוק הביטוח הלאומי" does not
match), and the official source titles quoted in "מקורות לגילום" (cells naming "המוסד לביטוח לאומי –")."""
from __future__ import annotations

import re

from openpyxl.cell.rich_text import CellRichText, TextBlock

from .claim_grammar import feminine_text

# arithmetic inside right-to-left text reads left to right, as usual (user, 21.12.2026): each expression
# ("2,667.61 ₪ ÷ 79.13%", "35.00 ₪ × 71.5 שעות בשבוע × 52 שבועות ÷ 12 חודשים = 10,844.17 ₪") is
# embedded left-to-right (LRE ... PDF). Cells that start with LRM are already left-to-right as a whole.
LRE, PDF, LRM = "\u202a", "\u202c", "\u200e"
# Only pure arithmetic (numbers, ₪, %, operators) is embedded: an expression with Hebrew words inside
# ("100% - 20% מ"ה - 0.87% ב"ל") is garbled by the embedding in LibreOffice, so it stays as it is.
_HEB = re.compile(r"[\u0590-\u05FF]")
_TOK = r"(?:כ-)?\d[\d,]*(?:\.\d+)?(?:\s?[₪%])?(?:\s[\u0590-\u05FF][\u0590-\u05FF\"']*)*"
EXPR = re.compile(rf"{_TOK}(?:\s[-+×÷*=]\s{_TOK})+")


# In a left-to-right cell (it starts with LRM), a number right after Hebrew words would join them and be
# misplaced; an LRM after each Hebrew phrase keeps the arithmetic in order.
_PHRASE = re.compile(r"([\u0590-\u05FF][\u0590-\u05FF\"']*(?: [\u0590-\u05FF][\u0590-\u05FF\"']*)*)")


def ltr_cell(text: str) -> str:
    return _PHRASE.sub(lambda m: m.group(0) + LRM, text)


def ltr_math(text: str, ltr: bool = False) -> str:
    if ltr:
        return ltr_cell(text)
    if not text or text.startswith(LRM) or text.startswith("=") or LRE in text:
        return text
    return EXPR.sub(lambda m: m.group(0) if _HEB.search(m.group(0)) else LRE + m.group(0) + PDF, text)


NI = re.compile(r"(?<!המוסד ל)ביטוח לאומי")
SHEKEL = re.compile(r"ש\"ח|ש''ח|ש״ח")
DEFINED = 'ביטוח לאומי (להלן: ב"ל)'
SHORT = 'ב"ל'
OFFICIAL_TITLE = "המוסד לביטוח לאומי –"
# titles quoted as they are: the Ratner book cited in rule ב
KEEP = ("מיסוי שכר – מס הכנסה וביטוח לאומי",)


class _State:
    defined = False


def _fix(text: str, state: _State, formula: bool) -> str:
    text = SHEKEL.sub("₪", text)
    if OFFICIAL_TITLE in text:
        return text

    kept = {}
    for i, k in enumerate(KEEP):
        if k in text:
            kept[f"\x00{i}\x00"] = k
            text = text.replace(k, f"\x00{i}\x00")

    def repl(_m):
        if state.defined or formula:
            return SHORT
        state.defined = True
        return DEFINED
    text = NI.sub(repl, text)
    for mark, k in kept.items():
        text = text.replace(mark, k)
    return text


def feminine(wb, sources_sheet: str | None) -> None:
    """The file speaks of a female plaintiff in the feminine, as her claim does. The sources sheet is
    left out: its rulings and laws are verbatim (it words its own sentences)."""
    for ws in wb.worksheets:
        if ws.title == sources_sheet:
            continue
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, CellRichText):
                    hers = "תובע" in str(v)
                    c.value = CellRichText([TextBlock(p.font, feminine_text(p.text, hers)) if isinstance(p, TextBlock)
                                            else feminine_text(p, hers) for p in v])
                elif isinstance(v, str) and not v.startswith("="):
                    c.value = feminine_text(v)


def abbreviate(wb) -> None:
    state = _State()
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, CellRichText):
                    ltr = str(v).startswith(LRM)
                    parts = [TextBlock(p.font, ltr_math(_fix(p.text, state, False), ltr)) if isinstance(p, TextBlock)
                             else ltr_math(_fix(p, state, False), ltr) for p in v]
                    c.value = CellRichText(parts)
                elif isinstance(v, str) and v:
                    c.value = ltr_math(_fix(v, state, v.startswith("=")), v.startswith(LRM))
