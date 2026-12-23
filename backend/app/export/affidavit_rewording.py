"""The manager's wording ("עורך הנוסחים") in the affidavit: one wording in two voices (affidavit SKILL §0.4).

The manager edits the claim's sentences. Each paragraph of the affidavit was built from one paragraph of
the claim, so three texts are at hand: the claim's paragraph, the same paragraph after the manager's
changes, and the affidavit's. A change in words the two documents share is made in the affidavit too. A
change in words the affidavit says in its own way, or that speaks of the plaintiff, is not converted: the
affidavit keeps its approved sentence, wholly yellow, with a note of what was changed in the claim.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher

from .claim_docx import para_text
from .claim_grammar import _B, _E, plaintiff_rules
from .claim_rewording import replace_words

_WORD = re.compile(r"\S+")
# the plaintiff's own words, for a man and for a woman: they stand in the first person in an affidavit
_PLAINTIFF = [re.compile(_B + p + _E) for a, b in plaintiff_rules(True) for p in (a, re.escape(re.sub(r"\\\d", "", b)))]


_POINTS = re.compile(r"[\s.,:;]+")


def _of_plaintiff(text: str) -> bool:
    return "תובע" in text or any(rx.search(text) for rx in _PLAINTIFF)


def _edits(a: list[str], b: list[str]) -> list[tuple[str, int, int, int, int]]:
    return SequenceMatcher(None, a, b, autojunk=False).get_opcodes()


def merge(claim: str, changed: str, mine: str) -> tuple[list[tuple[int, int, str]], tuple[str, str] | None]:
    """(the replacements in the affidavit's text, from the last to the first; the change left to the lawyer).
    All or nothing: half of a sentence's change would leave a broken sentence."""
    a, b, c = _WORD.findall(claim), _WORD.findall(changed), _WORD.findall(mine)
    at = [m.span() for m in _WORD.finditer(mine)]
    shared: dict[int, int] = {}   # a word of the claim → the same word in the affidavit
    dropped: set[int] = set()     # a word of the claim that the affidavit does not say at all
    for op, i1, i2, j1, _ in _edits(a, c):
        if op == "equal":
            shared.update((i1 + k, j1 + k) for k in range(i2 - i1))
        elif op == "delete":
            dropped.update(range(i1, i2))
    spans: list[tuple[int, int, str]] = []
    left: list[tuple[int, int, int, int]] = []
    for op, i1, i2, j1, j2 in _edits(a, b):
        if op == "equal" or (i1 < i2 and dropped.issuperset(range(i1, i2))):
            continue
        new = " ".join(b[j1:j2])
        at_words = i1 < i2 and all(shared.get(i1 + k) == shared.get(i1, -9) + k for k in range(i2 - i1))
        beside = shared.get(i1 - 1) if i1 == i2 else None
        if (at_words or beside is not None) and not _of_plaintiff(new):
            if beside is not None:
                spans.append((at[beside][1], at[beside][1], f" {new}"))
                continue
            lo, hi = shared[i1], shared[i1] + i2 - i1
            if new:
                spans.append((at[lo][0], at[hi - 1][1], new))
            elif hi < len(c):
                spans.append((at[lo][0], at[hi][0], ""))
            else:
                spans.append((at[lo - 1][1] if lo else 0, at[hi - 1][1], ""))
            continue
        was, now = " ".join(a[max(0, i1 - 1):i2 + 1]), " ".join(b[max(0, j1 - 1):j2 + 1])
        if _POINTS.sub("", was) == _POINTS.sub("", now) or (now in mine and was not in mine):
            continue  # a point in words the affidavit does not share, or it already says so
        left.append((i1, i2, j1, j2))
    if not left:
        return sorted(spans, reverse=True), None
    (i1, _, j1, _), (_, i2, _, j2) = left[0], left[-1]
    return [], (" ".join(a[max(0, i1 - 1):i2 + 1]), " ".join(b[max(0, j1 - 1):j2 + 1]))


def carry(p: ET.Element, claim: str, changed: str) -> tuple[str, str] | None:
    """The manager's change of one paragraph, in the affidavit's paragraph p; or (was, is now) in the claim,
    when it is left to the lawyer."""
    spans, left = merge(claim, changed, para_text(p))
    replace_words(p, spans)
    return left
