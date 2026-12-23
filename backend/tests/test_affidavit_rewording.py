"""The manager's wording in the affidavit (affidavit SKILL §0.4, "נוסח אחד בשני קולות"): the same change in
both documents; what can't be said in the first person waits for the lawyer in yellow; figures never change."""

import json
import re
from pathlib import Path

import pytest

from app import cases, wording_store
from app.export.affidavit_docx import THIRD_PERSON, build_affidavit_in_wording
from app.export.affidavit_rewording import merge
from app.export.claim_rewording import numbers
from tests.test_affidavit import _calc, _case, _lines, _options, _varied, client

FILE = json.loads((Path(__file__).parent / "fixtures" / "wording.json").read_text(encoding="utf-8"))
OPTIONS = {"document": "main", "verification": "physical", "signed_on": "2026-12-22", "language": "hebrew"}


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path / "cases")
    monkeypatch.setenv("CLAIMS_WIZARD_HUB_DIR", str(tmp_path / "hub"))


def _file(**kw) -> dict:
    return {"kind": wording_store.KIND, "format": 1, "sentences": [], "phrases": [], "emphasis": [], "design": {}} | kw


def _both(ssot: dict, raw: dict, **opts) -> tuple[list[str], list[str], int | None]:
    wording = wording_store.clean(raw)[0]
    plain, problems, _ = build_affidavit_in_wording(ssot, _options(**opts), None)
    assert problems == []
    data, problems, left = build_affidavit_in_wording(ssot, _options(**opts), wording)
    assert problems == []
    return _lines(plain), _lines(data), left


@pytest.fixture(scope="module")
def ssot() -> dict:
    return _calc(_case())


def test_a_change_in_shared_words_reaches_the_affidavit(ssot):
    before, after, left = _both(ssot, _file(phrases=[{"f": "כל תשלום", "t": "תשלום כלשהו"}]))
    assert left == 0 and any("כל תשלום" in t for t in before)
    assert after == [t.replace("כל תשלום", "תשלום כלשהו") for t in before]


def test_a_change_about_the_plaintiff_waits_for_the_lawyer(ssot):
    """Words that speak of the plaintiff are never put in the affidavit as they are."""
    raw = _file(phrases=[{"f": "לא שילמה הנתבעת לתובע", "t": "לא קיבל התובע מהנתבעת"}])
    before, after, left = _both(ssot, raw)
    changed = [(a, b) for a, b in zip(before, after) if a != b]
    assert left and len(changed) == left
    for a, b in changed:
        assert b.startswith(a) and "[להשלמה: בכתב התביעה תוקן הנוסח:" in b


@pytest.mark.parametrize("claim, changed, mine, result", [
    ("א ב ג ד", "א ב ה ד", "א ב ג ד", "א ב ה ד"),                          # shared words
    ("עבד התובע שש שעות", "עבד התובע שבע שעות", "עבדתי שש שעות", "עבדתי שבע שעות"),
    ("התובע לא קיבל דבר", "התובע לא קיבל מאומה", "לא קיבלתי דבר", "לא קיבלתי מאומה"),
    ("א ב ג", "א ב ג ד", "א ב ג", "א ב ג ד"),                              # an added word
    ("א ב ג ד", "א ב ד", "א ב ג ד", "א ב ד"),                              # a removed word
    ("עבד התובע שש שעות", "הועסק התובע שש שעות", "עבדתי שש שעות", None),   # said in the affidavit's own way
    ("עבד שש שעות", "עבד התובע שש שעות", "עבד שש שעות", None),            # speaks of the plaintiff
    ("עבד התובע שש שעות", "הועסק התובע שבע שעות", "עבדתי שש שעות", None),  # all or nothing
])
def test_merge(claim, changed, mine, result):
    spans, left = merge(claim, changed, mine)
    assert (left is not None) == (result is None)
    out = mine
    for a, b, new in spans:
        out = out[:a] + new + out[b:]
    assert out == (result or mine)


@pytest.mark.parametrize("i", range(16))
def test_a_whole_file_of_changes(i):
    """44 sentences and 49 phrases on varied cases: no figure changes, no third person enters."""
    case = _varied(i)
    case["claim_document"]["plaintiff_gender"] = "female" if i % 2 else "male"
    ssot = _calc(case)
    if ssot is None:
        pytest.skip("אין חישוב לתיק הזה")
    before, after, left = _both(ssot, FILE)
    assert left is not None and before != after and len(before) == len(after)
    strip = lambda t: t.split(" [להשלמה: בכתב התביעה תוקן")[0]
    after = [strip(t) for t in after]
    assert [sorted(numbers(t)) for t in before] == [sorted(numbers(t)) for t in after]
    third = lambda lines: [t for t in lines if THIRD_PERSON.search(re.sub(r"\[[^\]]*\]", "", t))]
    assert len(third(after)) <= len(third(before))


def test_the_discovery_affidavit_is_not_touched(ssot):
    before, after, left = _both(ssot, FILE, document="discovery")
    assert left == 0 and before == after


def test_export_tells_what_waits(ssot):
    ask = {"ssot": ssot, "options": OPTIONS}
    plain = client.post("/export/affidavit", json=ask)
    assert plain.status_code == 200 and "X-Wording" not in plain.headers
    client.post("/wording", json=_file(phrases=[{"f": "לא שילמה הנתבעת לתובע", "t": "לא קיבל התובע מהנתבעת"}]))
    r = client.post("/export/affidavit", json=ask)
    assert re.fullmatch(r"affidavit-[1-9]\d*", r.headers["X-Wording"])
    client.request("DELETE", "/wording")
    assert _lines(client.post("/export/affidavit", json=ask).content) == _lines(plain.content)


def test_a_wording_that_fails_leaves_the_programs_own(ssot, monkeypatch):
    from app.export import affidavit_docx

    def broken(*a):
        raise ValueError("x")
    ask = {"ssot": ssot, "options": OPTIONS}
    plain = _lines(client.post("/export/affidavit", json=ask).content)
    client.post("/wording", json=FILE)
    monkeypatch.setattr(affidavit_docx, "reword_tree", broken)
    r = client.post("/export/affidavit", json=ask)
    assert r.headers["X-Wording"] == "not-applied" and _lines(r.content) == plain
