"""The manager's wording on the statement of claim (claim-export/SKILL.md, "עורך הנוסחים"): words and looks
change, figures never do."""

import io
import json
import re
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import cases, wording_store
from app.export.claim_check import check_claim
from app.export.claim_docx import _load, build_claim_docx_checked, doc_paragraphs, para_text, q
from app.export.claim_rewording import WordingError, gender_of, numbers, reword
from app.main import app
from tests.qa_cases import make_case

client = TestClient(app)
FILE = Path(__file__).parent / "fixtures" / "wording.json"  # downloaded from the editor: 44 sentences, 49 phrases


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path / "cases")
    monkeypatch.setenv("CLAIMS_WIZARD_HUB_DIR", str(tmp_path / "hub"))


def _file(**kw) -> dict:
    return {"kind": wording_store.KIND, "format": 1, "sentences": [], "phrases": [], "emphasis": [], "design": {}} | kw


def _ssot(i: int, **claim) -> dict:
    case = make_case(i)
    case["claim_document"] = (case.get("claim_document") or {}) | claim
    r = client.post("/calculate", json=case)
    assert r.status_code == 200, r.text[:300]
    return r.json()["ssot"]


def _root(data: bytes):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return _load(z.read("word/document.xml").decode("utf-8"))[0]


def _paras(data: bytes) -> list[str]:
    return [para_text(p) for p in doc_paragraphs(_root(data))]


def _apply(ssot: dict, raw: dict) -> tuple[list[str], list[str]]:
    data, _ = build_claim_docx_checked(ssot)
    wording, refused = wording_store.clean(raw)
    assert refused == []
    return _paras(data), _paras(reword(data, wording, gender_of(ssot["input"]))[0])


@pytest.mark.parametrize("i", range(24))
def test_figures_never_change(i):
    ssot = _ssot(i, plaintiff_gender="female" if i % 2 else "male")
    before, after = _apply(ssot, json.loads(FILE.read_text(encoding="utf-8")))
    assert before != after
    assert [sorted(numbers(t)) for t in before] == [sorted(numbers(t)) for t in after]
    lines = [(a, b) for a, b in zip(before, after) if "₪" in a and " = " in a and re.match(r"[\d,.]+ ", a)]
    assert all(a == b for a, b in lines)
    assert not check_claim(after, ssot) or check_claim(before, ssot)


def test_a_sentence_and_its_variations():
    ssot = _ssot(3)
    raw = _file(sentences=[{"old": "לבית הדין הנכבד הסמכות המקומית והעניינית לדון בתביעה.",
                            "new": "לבית הדין הנכבד מסורה הסמכות לדון בתביעה.", "marks": [[3, 4, 3]]}],
                phrases=[{"f": "כל תשלום", "t": "תשלום כלשהו"}])
    before, after = _apply(ssot, raw)
    assert "לבית הדין הנכבד מסורה הסמכות לדון בתביעה." in after
    changed = [b for a, b in zip(before, after) if "כל תשלום עבור" in a]
    assert len(changed) > 3 and all("תשלום כלשהו" in t for t in changed)
    data, _ = build_claim_docx_checked(ssot)
    root = _root(reword(data, wording_store.clean(raw)[0], gender_of(ssot["input"]))[0])
    word = next(r for r in root.iter(q("r")) if (r.findtext(q("t")) or "") == "מסורה")
    assert word.find(q("rPr")).find(q("b")) is not None and word.find(q("rPr")).find(q("u")) is not None


def test_the_gender_of_the_parties():
    raw = _file(sentences=[{"old": "ככלל, עבד התובע [מספר] ימים בשבוע וכדלהלן:", "new": "התובע עבד [מספר] ימים בשבוע, וכדלהלן:"}])
    before, after = _apply(_ssot(2, plaintiff_gender="female"), raw)
    assert "ככלל, עבדה התובעת שלושה ימים בשבוע וכדלהלן:" in before
    assert "התובעת עבדה שלושה ימים בשבוע, וכדלהלן:" in after


def test_legal_text_waits():
    ssot = _ssot(1)
    data, _ = build_claim_docx_checked(ssot)
    law = next(t for t in _paras(data) if t.startswith("על פי סעיף 2 לחוק שעות עבודה"))
    before, after = _apply(ssot, _file(sentences=[{"old": law, "new": law.replace("על פי", "לפי"), "law": True}],
                                       phrases=[{"f": "על פי סעיף", "t": "לפי סעיף"}]))
    assert law in after


@pytest.mark.parametrize("old, new", [
    ("סך של [סכום] ₪ בתוספת ריבית", "סך בתוספת ריבית"),
    ("סך של [סכום] ₪", "סך של [סכום] ₪ ו-[סכום] ₪"),
    ("על פי סעיף 26 לחוק", "על פי סעיף 27 לחוק"),
    ("זכאי התובע ל-9 ימי חג", "זכאי התובע לתשעה ימי חג"),
])
def test_refused(old, new):
    data, refused = wording_store.clean(_file(sentences=[{"old": old, "new": new}]))
    assert data["sentences"] == [] and len(refused) == 1


def test_not_a_wording_file():
    assert client.post("/wording", json={"input": {}}).status_code == 400
    assert client.post("/wording", json=[1]).status_code == 400


def test_load_export_and_back():
    ssot = _ssot(3)
    plain = _paras(client.post("/export/claim", json={"ssot": ssot}).content)
    s = client.post("/wording", json=json.loads(FILE.read_text(encoding="utf-8"))).json()
    assert s["loaded"] and s["sentences"] and s["refused"] == []
    r = client.post("/export/claim", json={"ssot": ssot})
    assert _paras(r.content) != plain
    assert client.request("DELETE", "/wording").json()["loaded"] is False
    assert _paras(client.post("/export/claim", json={"ssot": ssot}).content) == plain


def test_a_wording_that_fails_leaves_the_programs_own(monkeypatch):
    from app.api import wording

    def broken(*a):
        raise WordingError("x")
    ssot = _ssot(3)
    plain = _paras(client.post("/export/claim", json={"ssot": ssot}).content)
    client.post("/wording", json=json.loads(FILE.read_text(encoding="utf-8")))
    monkeypatch.setattr(wording, "reword", broken)
    r = client.post("/export/claim", json={"ssot": ssot})
    assert r.headers["X-Wording"] == "not-applied" and _paras(r.content) == plain


LAW_HELD = "ודוק, עפ\"י סעיף 26א(ב)(4) אין בפסיקת פיצויים לדוגמא"


def test_law_inside_a_cause_is_locked():
    """A sentence that states the law, in a cause and not in the framework: neither the file's sentence
    nor a phrase of another paragraph changes it."""
    ssot = _ssot(3, payslips="none")
    data, _ = build_claim_docx_checked(ssot)
    law = next(t for t in _paras(data) if t.startswith(LAW_HELD))
    before, after = _apply(ssot, _file(sentences=[{"old": law, "new": law.replace("ודוק", "ויודגש")}],
                                       phrases=[{"f": "אין בפסיקת", "t": "לא יהיה בפסיקת"}]))
    assert law in before and law in after
    assert wording_store.clean(_file(sentences=[{"old": law, "new": law + " כאמור"}]))[0]["sentences"][0]["law"] is True


def test_a_sentence_with_a_line_break_inside():
    """"...את התובע.<break>סה\"כ עבד...": a break in Word is no character, and the sentence is still found."""
    ssot = _ssot(3)
    data, _ = build_claim_docx_checked(ssot)
    joined = [t for t in _paras(data) if re.search(r'\.סה"כ עבד', t)]
    assert joined
    old = " ".join(re.sub(r"([.:])(?=[א-ת])", r"\1 ", joined[0]).split())
    before, after = _apply(ssot, _file(sentences=[{"old": old, "new": old.replace(old.split()[0], "אכן", 1)}]))
    assert [b for a, b in zip(before, after) if a == joined[0]][0].startswith("אכן")


def test_a_sentence_the_program_no_longer_writes_is_told():
    ssot = _ssot(3)
    s = client.post("/wording", json=_file(sentences=[{"old": "משפט שהתוכנה כבר לא כותבת.", "new": "נוסח של המנהל."}])).json()
    assert s["outdated"] == ["נוסח של המנהל."]
    assert client.get("/wording").json()["outdated"] == s["outdated"]
    assert client.post("/export/claim", json={"ssot": ssot}).headers["X-Wording"] == "outdated"


def test_design_only():
    ssot = _ssot(3)
    data, _ = build_claim_docx_checked(ssot)
    raw = _file(design={"kinds": {"text": {"s": 13, "b": False, "u": False}}, "lines": "2"})
    out = reword(data, wording_store.clean(raw)[0], gender_of(ssot["input"]))[0]
    assert _paras(out) == _paras(data)
    p = next(p for p in doc_paragraphs(_root(out)) if para_text(p).startswith("התובע, יליד") or para_text(p).startswith("התובעת, ילידת"))
    assert {r.find(q("rPr")).find(q("sz")).get(q("val")) for r in p.iter(q("r")) if r.find(q("t")) is not None} == {"26"}
    assert p.find(f"{q('pPr')}/{q('spacing')}").get(q("line")) == "480"
