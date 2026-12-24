"""The form's notes in the affidavit (docs/skills/affidavit §4א)."""

import copy

import pytest

from app.export.affidavit_docx import build_affidavit_docx_checked
from app.export.affidavit_notes import CASE, SECTIONS
from app.export.claim_docx import build_claim_docx_checked, doc_paragraphs, para_text, q, runs
from tests.test_affidavit import _calc, _case, _lines, _options, _root, _varied

# third person, a figure and an annex letter that are not the calculation's: a note is not reworded or checked
NOTES = {key: f"הערה {i}: התובע מסר ששכרו היה 98,765 ₪, ראו נספח ת'" for i, key in enumerate(SECTIONS)}


def _with_notes(case: dict, notes: dict) -> dict:
    case = copy.deepcopy(case)
    case["case_metadata"] |= {"notes": notes.get(CASE, ""), "section_notes": {k: v for k, v in notes.items() if k != CASE}}
    return case


@pytest.mark.parametrize("case", [_varied(i) for i in range(12)])
def test_every_note_stands_once_word_for_word_and_the_rest_does_not_change(case):
    plain, noted = _calc(_with_notes(case, {})), _calc(_with_notes(case, NOTES))
    if plain is None:
        pytest.skip("not calculated")
    data, problems = build_affidavit_docx_checked(noted, _options())
    assert problems == []
    lines, notes = _lines(data), [f"[{x}]" for x in NOTES.values()]
    assert [x for x in lines if x not in notes] == _lines(build_affidavit_docx_checked(plain, _options())[0])
    assert sorted(x for x in lines if x in notes) == sorted(notes)


def test_each_note_stands_beside_the_facts_of_its_section():
    lines = _lines(build_affidavit_docx_checked(_calc(_with_notes(_case(), NOTES)), _options())[0])

    def before(key: str) -> str:
        i = lines.index(f"[{NOTES[key]}]") - 1
        while lines[i].startswith("[הערה"):
            i -= 1
        return lines[i]
    starts = {"case": "איני בקיא", "personal": "אני יליד", "employment": "עבדתי בשירות", "seniority": "עבדתי בשירות",
              "claim_document": "נוהלתי בשוטף", "defendant": "[להשלמה: מה עושה", "deductions": 'מעבר לשכר הנ"ל'}
    for key, text in starts.items():
        assert before(key).startswith(text), key
    assert "עמד שכרי ברוטו" in before("salary")
    assert "שעות חודשיות" in before("patterns") and before("settings") == before("patterns")
    assert lines[lines.index(f"[{NOTES['toggles']}]") + 1] == "[להשלמה: נספחים נוספים]"


def test_the_hours_note_stands_before_the_minimum_wage():
    lines = _lines(build_affidavit_docx_checked(_calc(_with_notes(_varied(7), NOTES)), _options())[0])
    assert lines.index(f"[{NOTES['settings']}]") + 1 == lines.index("שכר מינימום:")


def test_a_note_is_wholly_yellow_keeps_its_lines_and_takes_no_number():
    text = "נקלט משאלון הקליטה.\nשורה ראשונה [בסוגריים]\n\nשורה שנייה"
    data = build_affidavit_docx_checked(_calc(_with_notes(_case(), {CASE: text})), _options())[0]
    p = next(p for p in doc_paragraphs(_root(data)) if "שורה ראשונה" in para_text(p))
    assert para_text(p) == "[שורה ראשונה [בסוגריים]שורה שנייה]" and len(list(p.iter(q("br")))) == 1
    assert all(r.find(f"{q('rPr')}/{q('highlight')}") is not None for r in runs(p))
    assert p.find(f"{q('pPr')}/{q('numPr')}") is None


def test_the_other_documents_hold_no_notes():
    ssot = _calc(_with_notes(_case(), NOTES))
    for data in (build_affidavit_docx_checked(ssot, _options(document="discovery"))[0], build_claim_docx_checked(ssot)[0]):
        assert not any("הערה" in x for x in _lines(data))
