"""The review of every sentence of the claim and the affidavit (23.12.2026): sentences that said what the
form does not say, sentences left in the third person in the affidavit, spelling and agreement."""

from __future__ import annotations

import copy
import re

import pytest

from app.export.affidavit_docx import build_affidavit_docx_checked
from app.export.claim_docx import build_claim_docx_checked
from tests.qa_cases import REGRESSION_CASES
from tests.test_affidavit import _calc, _lines, _options, _varied

BAD = re.compile(r"פיטורין|לדוגמא(?![א-ת])|חוייב|הבניה|לחילופי|בצרוף|תמ\"ת|(?<![\d.,])1 (?:ימים|חודשים|שעות|שנים)"
                 r"|(?<![א-ת])[ולבמכש]- (?=\d)|(?<![\d./])\d{2}/\d{4}|שנים\), ובהתאם")


def _both(case: dict, **claim_document) -> tuple[str, str]:
    case = copy.deepcopy(case)
    case["claim_document"] = {**(case.get("claim_document") or {}), **claim_document}
    ssot = _calc(case)
    return ("\n".join(_lines(build_claim_docx_checked(ssot)[0])),
            "\n".join(_lines(build_affidavit_docx_checked(ssot, _options())[0])))


@pytest.mark.parametrize("i", [0, 4, 7, 8, 13, 28, 35, 40])
def test_spelling_and_agreement(i):
    for text in _both(_varied(i)):
        assert not BAD.search(text), [ln for ln in text.split("\n") if BAD.search(ln)][:3]


def test_a_contract_in_hebrew_is_a_contract():
    """The facts say he signed one: the causes do not say that none was signed."""
    for text in _both(REGRESSION_CASES[3], contract_hebrew_only=True, no_employment_notice=None):
        assert "הסכם עבודה הכתוב בעברית" in text
        assert "לא נחתם כל הסכם" not in text and "בהיעדר כל הסכם" not in text


def test_no_contract_only_when_the_form_says_so():
    claim, affidavit = _both(REGRESSION_CASES[3], contract_hebrew_only=None, no_employment_notice=None)
    assert "בהיעדר כל הסכם" not in claim + affidavit
    claim, affidavit = _both(REGRESSION_CASES[3], contract_hebrew_only=None, no_employment_notice=True)
    assert "בהיעדר כל הסכם" in claim and "בהיעדר כל הסכם" in affidavit


def test_a_two_week_cycle_is_named_after_its_last_week():
    for text in _both(_varied(8)):
        line = next(ln for ln in text.split("\n") if "ובשבוע השני" in ln)
        assert line.index("ובשבוע השני") < line.index('(להלן: "התקופה')


def test_the_affidavit_speaks_in_the_first_person():
    for i in (8, 9, 13):
        text = _both(_varied(i))[1]
        for left in ("קיבל הפסקת", "שסופקה לו", "שנערך שימוע"):
            assert left not in text
    text = _both(REGRESSION_CASES[3])[1]
    assert not re.search(r"(?m)^(?:במהלך התקופה שלא התיישנה אני|משכך, אני) זכאי", text)


def test_female_plaintiff_possessives():
    claim = _both(_varied(7), plaintiff_gender="female", lodging_place="sites")[0]
    assert "התובעת" in claim
    for left in ("היקף משרתו", "מקום לינתו", "במסגרת תחשיבו", "היה מבוטח התובעת", "בא כוחו"):
        assert left not in claim, left
