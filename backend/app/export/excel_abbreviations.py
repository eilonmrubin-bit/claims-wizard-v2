"""One wording for the whole Excel appendix (user, 21.12.2026): "ביטוח לאומי" is written ב"ל (defined once,
at its first use: 'ביטוח לאומי (להלן: ב"ל)'), and every ש"ח is the ₪ sign.

Kept in full: the institution's name ("המוסד לביטוח לאומי"), the law's name ("חוק הביטוח הלאומי" does not
match), and the official source titles quoted in "מקורות לגילום" (cells naming "המוסד לביטוח לאומי –")."""
from __future__ import annotations

import re

from openpyxl.cell.rich_text import CellRichText, TextBlock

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


def abbreviate(wb) -> None:
    state = _State()
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, CellRichText):
                    parts = [TextBlock(p.font, _fix(p.text, state, False)) if isinstance(p, TextBlock)
                             else _fix(p, state, False) for p in v]
                    c.value = CellRichText(parts)
                elif isinstance(v, str) and v:
                    c.value = _fix(v, state, v.startswith("="))
