"""The review of every sentence of the claim and the affidavit (23.12.2026): sentences that said what the
form does not say, sentences left in the third person in the affidavit, spelling and agreement."""

from __future__ import annotations

import copy
import re

import pytest

from app.export.affidavit_docx import build_affidavit_docx_checked
from app.export.claim_docx import build_claim_docx_checked
from tests.qa_cases import REGRESSION_CASES, _period_case
from tests.test_affidavit import _calc, _lines, _options, _varied

BAD = re.compile(r"פיטורין|לדוגמה(?! כאמור)(?!\);)|חוייב|הבניה|לחילופי|בצרוף|תמ\"ת|(?<![\d.,])1 (?:ימים|חודשים|שעות|שנים)"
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
        # the period's name is written only when another sentence uses it (user, 24.12.2026)
        assert "(להלן:" not in line or line.index("ובשבוע השני") < line.index('(להלן: "התקופה')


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


# ---------- the user's approval of 24.12.2026 ----------
_PAID = {rid: 300 for rid in ("severance", "pension", "training_fund", "vacation", "seniority_bonus", "overtime",
                              "annual_grant", "meal_money")}


def _paid(i: int, paid: bool, **claim_document) -> tuple[str, str]:
    return _both({**copy.deepcopy(_varied(i)), "deductions_input": dict(_PAID) if paid else {}}, **claim_document)


@pytest.mark.parametrize("payslips", ["none", "fictitious", "received", None])
def test_a_completion_only_when_something_was_paid(payslips):
    """"להשלמת" and "את מלוא" need a payment, "להפרשות" and "כל תשלום" need none, whatever the payslips."""
    for text in _paid(2, True, payslips=payslips, work_permit="with"):
        assert "להשלמת פנסיה" in text and "להשלמת ההפרשות לקרן השתלמות" in text
        assert "כל תשלום עבור פנסיה" not in text and "אף לא שכר הבסיס" not in text
        assert "את מלוא תוספת הוותק" in text and "ללא כל תוספת" not in text
        # the exception stands wherever the text says that nothing but the wage was received
        for ln in text.split("\n"):
            if ln.startswith('מעבר לשכר הנ"ל') or "תשלום מעבר לשכר היסוד" in ln:
                assert "למעט הסכומים שנוכו" in ln, ln
    claim, affidavit = _paid(2, False, payslips=payslips, work_permit="with")
    for text in (claim, affidavit):
        assert "להשלמת פנסיה" not in text and "להשלמת ההפרשות" not in text and "למעט" not in text.replace("למעט חריגים", "")
    assert "הפרשה חלקית" not in claim


def test_no_report_to_cite_without_a_permit():
    for text in _paid(13, True, work_permit="without"):
        assert "ריכוז" not in text and 'קופת אגף מת"ש' not in text and "אצל מדור" not in text
        assert "לקופת הפנסיה סך כולל של 300.00 ₪" in text and "עבור ימי חופשה, בסך של 300.00 ₪" in text


def test_used_vacation_days_are_not_nothing():
    case = copy.deepcopy(_varied(7))
    case["right_specific_inputs"] = {"vacation": {"deduct_used_days": True, "used_days_total": 3}}
    for text in _both(case):
        assert "כל תשלום עבור ימי חופשה" not in text


@pytest.mark.parametrize("i", [2, 13])
def test_employer_and_example_spelling(i):
    """"מעסיק" and "לדוגמא"; the quoted law and the orders' official names stay as written."""
    for text in _both(_varied(i), payslips="none", notice_law=True):
        for ln in text.split("\n"):
            if ln.startswith(('"(1)', "(1)", "(2)")):
                continue
            assert "לדוגמה" not in ln, ln
            assert "מעביד" not in ln.replace("השתתפות המעביד", ""), ln


# every person: a man and a woman suing a company, a man, a company with a man, a company with a woman
_MASCULINE = re.compile(r"(?<![א-ת])(?:זכאי התובעת|התובעת (?:קיבל|עבד|ביצע|זכאי)|שכרו של התובעת|אני זכאי)(?![א-ת])")
_FEMININE = re.compile(r"(?<![א-ת])(?:זכאית התובע|התובע (?:קיבלה|עבדה|ביצעה|זכאית)|שכרה של התובע|אני זכאית)(?![א-ת])")
_ONE_FEMALE_DEFENDANT = re.compile(r"הנתבעת(?! \d)|(?<![א-ת])(?:שילמה|הפרישה|העסיקה|הנפיקה|לחייבה)(?![א-ת])")
_ONE_MALE_DEFENDANT = re.compile(r"הנתבע(?! \d)(?![א-ת])|(?<![א-ת])(?:שילם|הפריש|העסיק|הנפיק)(?![א-ת])")


@pytest.mark.parametrize("plaintiff", ["male", "female"])
@pytest.mark.parametrize("first,second", [("company", None), ("male", None), ("company", "male"), ("company", "female")])
def test_every_person_in_both_documents(plaintiff, first, second):
    case = copy.deepcopy(_varied(3))
    case["defendant_details"] = {**(case.get("defendant_details") or {}), "kind": first}
    case["additional_defendants"] = [{"name": "ישראל", "role": "owner", "kind": second}] if second else []
    claim, affidavit = _both(case, plaintiff_gender=plaintiff)
    for text in (claim, affidavit):
        assert not (_MASCULINE if plaintiff == "female" else _FEMININE).search(text)
        assert ("(שכרו הרגיל" in text) <= (plaintiff == "male")
    assert "התובע" not in re.sub(r"(?m)^.*(?:בתיק|מטעם).*$", "", affidavit).replace("התובעים", "")
    if first == "male":
        assert not _ONE_FEMALE_DEFENDANT.search(claim + affidavit)
    elif not second:
        assert not _ONE_MALE_DEFENDANT.search(claim + affidavit)
    else:
        them = "הנתבעים" if second == "male" else "הנתבעות"
        assert them in claim and them in affidavit
        assert ("ולחייבו בכל" if second == "male" else "ולחייבה בכל") in claim


@pytest.mark.parametrize("wage_type, wage", [("monthly", 9000), ("hourly", 45), ("daily", 450)])
@pytest.mark.parametrize("payslips", ["none", "fictitious", "received"])
def test_overtime_wording_of_24_12_follows_what_was_paid(wage_type, wage, payslips):
    case = _period_case("2022-07-21", "2024-06-30", wage=wage, wage_type=wage_type, industry="general")
    case["work_patterns"][0]["default_shifts"] = [{"start_time": "07:00:00", "end_time": "18:00:00"}]
    for paid in (True, False):
        case["deductions_input"] = {"overtime": 300, "pension": 300, "severance": 300} if paid else {}
        for text in _both(case, payslips=payslips):
            i = text.index("השלמת שכר - שעות נוספות")
            cause = text[i:text.index("זכאי", i)]
            assert ("מלוא" in cause) == paid, cause
            assert ("בלבד, ללא" in cause or "כל תשלום" in cause) == (not paid), cause
            assert ("לתשלום השלמת הפרשות לפנסיה" in text) == paid and ("לתשלום הפרשות לפנסיה" in text) == (not paid)
