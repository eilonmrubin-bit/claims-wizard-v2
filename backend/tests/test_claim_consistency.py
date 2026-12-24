"""The claim's consistency gate (user, 21.12.2026: "יסודיות מירבית").

Every number the statement of claim prints must agree with the calculation, and the Excel appendix
must agree with it too. The same checker that runs on every export in the program
(app/export/claim_check.py) runs here over:

1. Unit cases of the checker itself: a right line passes, a wrong one is caught.
2. Hundreds of generated cases (tests/qa_cases.py: every industry, wage type, pattern type,
   termination, payslips and permit facts, limitation, breaks, the pension waiting period and age).
   CLAIM_CHECK_CASES sets how many (default 200; the release workflow runs 400).
3. Every bug found on a real case, with its neighbours (REGRESSION_CASES), forever.

A failure here fails CI and stops the release workflow.
"""

import io
import os
import re
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.export.claim_check import check_claim, check_lines
from app.export.claim_check_arith import check_equation
from app.export.claim_docx import _load, build_claim_docx_checked, doc_paragraphs, para_text
from app.export.excel_appendix import build_appendix
from app.main import app
from tests.qa_cases import REGRESSION_CASES, make_case

client = TestClient(app)
N_CASES = int(os.environ.get("CLAIM_CHECK_CASES", "200"))


def _calc(case: dict) -> dict | None:
    r = client.post("/calculate", json=case)
    if r.status_code == 400:  # a generated case the form itself would refuse
        return None
    assert r.status_code == 200, r.text[:300]
    return r.json()["ssot"]


def _paras(data: bytes) -> list[str]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root, _ = _load(z.read("word/document.xml").decode("utf-8"))
    return [para_text(p) for p in doc_paragraphs(root)]


def _check(ssot: dict) -> list[str]:
    data, problems = build_claim_docx_checked(ssot)
    _, xl_problems = build_appendix(ssot)
    return [f"כתב תביעה: {p}" for p in problems] + [f"אקסל: {p}" for p in xl_problems]


# -----------------------------------------------------------------------------
# 1. The checker itself
# -----------------------------------------------------------------------------

@pytest.mark.parametrize("line", [
    "12 חודשים * 7,000.00 ₪ * 6.5% = 5,460.00 ₪",
    "8.5806 חודשים * 7,000.00 ₪ * 6.5% = 3,904.17 ₪",
    "יום אחד * 297.36 ₪ = 297.36 ₪",
    "297.36 ₪ (8.4 שעות * 35.40 ₪) * 2 = 594.72 ₪",
    "7,000.00 ₪ * 1.33606 = 9,352.42 ₪",
])
def test_checker_accepts_right_lines(line):
    assert check_equation(line) is None


@pytest.mark.parametrize("line", [
    "12 חודשים * 7,000.00 ₪ * 6.5% = 5,470.00 ₪",
    "16 חודשים * 7,000.00 ₪ * 6.5% = 5,460.00 ₪",
    "297.36 ₪ (8.4 שעות * 36.40 ₪) * 2 = 594.72 ₪",
])
def test_checker_catches_wrong_lines(line):
    assert check_equation(line)


def test_wrong_total_in_a_real_claim_is_caught():
    """Change a "סה\"כ" amount in the real case's claim: the self-check finds it."""
    ssot = _calc(REGRESSION_CASES[0])
    paras = _paras(build_claim_docx_checked(ssot)[0])
    idx = next(i for i, p in enumerate(paras) if p.startswith('סה"כ') and "₪" in p)
    bad = list(paras)
    bad[idx] = re.sub(r"(\d)(\.\d\d ₪)", lambda m: str((int(m.group(1)) + 1) % 10) + m.group(2), bad[idx], count=1)
    assert bad[idx] != paras[idx]
    assert any(f.index == idx for f in check_claim(bad, ssot))


def test_wrong_figure_in_a_real_claim_is_caught():
    """Change one month count in the real case's claim: the self-check finds it."""
    ssot = _calc(REGRESSION_CASES[0])
    data, problems = build_claim_docx_checked(ssot)
    assert problems == []
    paras = _paras(data)
    idx = next(i for i, p in enumerate(paras) if "חודשים *" in p and "=" in p)
    bad = list(paras)
    bad[idx] = paras[idx].replace(" * ", " * 2 * ", 1)
    found = check_claim(bad, ssot)
    assert any(f.index == idx for f in found)


def test_export_refuses_a_document_that_does_not_match(monkeypatch):
    """A mismatch is a bug in the program (user, 21.12.2026): no document, an internal-error
    message, the details in the log. Never yellow numbers for the lawyer to fix."""
    import app.export.claim_docx as cd
    ssot = _calc(REGRESSION_CASES[0])
    monkeypatch.setattr(cd, "build_claim_docx_checked", lambda s: (b"docx", ["שורה 7: 12 חודשים * ... אינו יוצא"]))
    r = client.post("/export/claim", json={"ssot": ssot})
    assert r.status_code == 500
    assert "תקלה פנימית" in r.json()["detail"] and "log.txt" in r.json()["detail"]
    import app.export.excel_appendix as xa
    monkeypatch.setattr(xa, "build_appendix", lambda s, **k: (b"xlsx", ["סיכום"]))
    for ep in ("/export/excel", "/export/excel/detailed"):
        r = client.post(ep, json={"ssot": ssot})
        assert r.status_code == 500 and "תקלה פנימית" in r.json()["detail"]


# -----------------------------------------------------------------------------
# 2. Generated cases
# -----------------------------------------------------------------------------

@pytest.mark.parametrize("i", range(N_CASES))
def test_generated_case_claim_agrees_with_calculation(i):
    ssot = _calc(make_case(i))
    if ssot is None:
        pytest.skip("case refused by the form's validation")
    assert _check(ssot) == []


# -----------------------------------------------------------------------------
# 3. Real-case bugs and their neighbours
# -----------------------------------------------------------------------------

@pytest.mark.parametrize("case", REGRESSION_CASES, ids=[c["case_metadata"]["case_name"] for c in REGRESSION_CASES])
def test_regression_case(case):
    ssot = _calc(case)
    assert ssot is not None
    assert _check(ssot) == []


def test_real_case_pension_months_after_waiting_period():
    """21.12.2026: started 21.07.2022, born 2002 (age 21 on 1.1.2023, before the waiting period
    ended on 21.01.2023): pension from 21.01.2023 only, 8.5806 months to 7.10.2023."""
    paras = _paras(build_claim_docx_checked(_calc(REGRESSION_CASES[0]))[0])
    assert any("8.5806 חודשים" in p for p in paras)


def test_real_case_vacation_months_are_months_worked():
    """21.12.2026: the vacation cause said 16 months for 14.6 months worked."""
    paras = _paras(build_claim_docx_checked(_calc(REGRESSION_CASES[0]))[0])
    text = "\n".join(paras)
    assert "16 חודשי עבודת" not in text
    assert "14.6" in text


def test_metal_first_months_at_the_usual_rate():
    """Metal: pension from day one, 6.5% from 1.1.2017 in the first 6 months too (user, 24.12.2026)."""
    paras = _paras(build_claim_docx_checked(_calc(REGRESSION_CASES[2]))[0])
    pension = paras[paras.index("חלף הפרשות לפנסיה:"):]
    assert any("* 6.5% =" in p for p in pension) and not any("* 6% =" in p for p in pension)


def test_employment_length_months_and_years_agree():
    """צופאן (21.12.2026): the months and the years of the employment are one measure (the months
    worked, years = months ÷ 12), and each dated period says its months."""
    import re
    by = {c["case_metadata"]["case_name"]: c for c in REGRESSION_CASES}
    paras = _paras(build_claim_docx_checked(_calc(by["employment length: two salary periods"]))[0])
    text = "\n".join(paras)
    m = re.search(r"עבד התובע כ-([\d.]+) חודשים בשירות הנתבע\S* \(([\d.]+) שנים\)", text)
    assert m, text[:2000]
    assert abs(float(m.group(1)) / 12 - float(m.group(2))) <= 0.0051
    assert 'בתקופה שמיום 12.01.2022 ועד ליום 31.05.2022 (סה"כ: כ-4.6 חודשים)' in text
    whole = "\n".join(_paras(build_claim_docx_checked(_calc(by["employment length: a whole year"]))[0]))
    assert "עבד התובע כ-12 חודשים בשירות הנתבעת (שנה אחת)" in whole and "1 שנים" not in whole
