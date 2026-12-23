"""The sentences the editor of the claim's wording shows are the program's own (claim-export/SKILL.md,
"עורך הנוסחים"). A changed sentence stops here: until its line in claim_sentences.json is updated the
manager's edit of it would no longer apply, and the program could not tell them."""

import copy

from app.export.claim_docx import build_claim_docx_checked
from app.export.claim_rewording import Change, is_law, outdated, program_sentences

from tests.claim_sentence_cases import cases
from tests.test_affidavit import _calc, _lines


def _printed() -> set[str]:
    out = set()
    for case in cases():
        case = copy.deepcopy(case)
        # the editor's sentences speak of a male plaintiff and a company
        case["defendant_details"]["kind"] = "company"
        case["claim_document"] = (case.get("claim_document") or {}) | {"plaintiff_gender": "male"}
        ssot = _calc(case)
        if ssot:
            out |= set(_lines(build_claim_docx_checked(ssot)[0]))
    return out


def test_every_sentence_of_the_editor_is_printed_by_the_program():
    printed = _printed()
    missing = []
    for text in sorted(program_sentences()):
        c = Change(text, text)
        if not any(c._may_match(p) and c._rx.fullmatch(p) for p in printed):
            missing.append(text)
    assert not missing, ("משפטים בעורך הנוסחים שהתוכנה כבר לא כותבת. לעדכן את claim_sentences.json ואת עמוד העורך, "
                         "או להוסיף מקרה ב-claim_sentence_cases.py:\n" + "\n".join(missing))


def test_no_law_among_them():
    assert not [t for t in program_sentences() if is_law(t)]


def test_outdated_names_only_the_sentences_that_changed():
    known = sorted(program_sentences())[0]
    wording = {"sentences": [{"old": known, "new": "א"}, {"old": "משפט שהתוכנה כבר לא כותבת.", "new": "ב"},
                             {"old": "סעיף חוק", "new": "ג", "law": True}]}
    assert outdated(wording) == ["ב"]
