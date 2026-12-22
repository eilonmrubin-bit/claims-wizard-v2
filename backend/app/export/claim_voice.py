"""One sentence, two voices (affidavit SKILL §0.4): the statement of claim speaks of the plaintiff in
the third person, the affidavit is the plaintiff's own first person.

Every sentence is written once in the code that builds the claim, as `say(claim, affidavit)`: the two
versions stand side by side and take the same variables, so a corrected word or number reaches both
documents. `say` returns the claim's version, unchanged, and notes its affidavit version for the
document being built; the affidavit builder (affidavit_docx.py) writes the noted version instead.
Nothing is converted by rule: a sentence without an affidavit version comes out of the affidavit as a
yellow paragraph for the lawyer, and tests/test_affidavit.py fails on it.

`fixed` is `say` for the constant sentences of a module (read once, when the module loads).
"""

from __future__ import annotations

import re
from contextvars import ContextVar

ADVICE = "בהתאם לייעוץ משפטי שקיבלתי"

_FIXED: dict[str, str] = {}
_noted: ContextVar[dict[str, str] | None] = ContextVar("affidavit_voice", default=None)
# the emphasis marks inside a sentence (claim_periods.E, the overtime cause's underline): the
# document holds them as formatting, not as characters
_MARKS = re.compile("[\u27e6\u27e7\u0001\u0002]")


def _plain(text: str) -> str:
    return _MARKS.sub("", text).strip()


def _pair(claim: str, affidavit: str) -> tuple[str, str]:
    """Without the full stop both end with: the claim may go on after it ("בתוספת ריבית")."""
    a, b = _plain(claim), _plain(affidavit)
    return (a[:-1], b[:-1]) if a.endswith(".") and b.endswith(".") else (a, b)


def start() -> None:
    """A new document: forget the sentences of the one before."""
    _noted.set({})


def say(claim: str, affidavit: str) -> str:
    """The claim's sentence (or part of one), noting how the affidavit says it."""
    noted = _noted.get()
    if noted is not None:
        a, b = _pair(claim, affidavit)
        noted[a] = b
    return claim


def fixed(claim: str, affidavit: str) -> str:
    a, b = _pair(claim, affidavit)
    _FIXED[a] = b
    return claim


def pairs() -> list[tuple[str, str]]:
    """(claim, affidavit) of the document being built, the longest sentence first."""
    return sorted({**_FIXED, **(_noted.get() or {})}.items(), key=lambda x: (-len(x[0]), x[0]))
