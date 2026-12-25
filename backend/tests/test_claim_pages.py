"""Page breaks of the claim and the affidavit (claim-export/SKILL.md, "עימוד"; found in Word, 25.12.2026)."""

import io
import zipfile
import xml.etree.ElementTree as ET

from app.export.affidavit_docx import Options, build_affidavit_docx_checked
from app.export.claim_docx import build_claim_docx_checked
from tests.qa_cases import REGRESSION_CASES
from tests.test_claim_consistency import _calc


def _ssot(name: str) -> dict:
    return _calc(next(c for c in REGRESSION_CASES if c["case_metadata"]["case_name"].endswith(name)))


def qn(tag: str) -> str:
    return "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}" + tag.removeprefix("w:")


def _blocks(data: bytes) -> list:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        body = ET.fromstring(z.read("word/document.xml")).find(qn("w:body"))
    return [el for el in body if el.tag in (qn("w:p"), qn("w:tbl"))]


def _text(el) -> str:
    return "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()


def _has(el, tag: str) -> bool:
    return el.find(f"{qn('w:pPr')}/{qn(tag)}") is not None


def test_the_claim_ends_with_the_signature_and_keeps_headings_with_their_text():
    blocks = _blocks(build_claim_docx_checked(_ssot("youth, construction"))[0])
    assert _text(blocks[-1]).startswith('ב"כ התובע')
    heads = [b for b in blocks[:-1] if b.tag == qn("w:p") and _text(b).endswith(":")]
    assert len(heads) > 10 and all(_has(b, "w:keepNext") for b in heads)
    last = max(i for i, b in enumerate(blocks) if _has(b, "w:numPr"))
    assert all(_has(b, "w:keepNext") for b in blocks[last:-1])


def test_one_gap_reads_the_same_in_every_month():
    blocks = _blocks(build_claim_docx_checked(_ssot("youth, construction"))[0])
    rates = {_text(b).split(" * ")[1].split(" ₪")[0] for b in blocks if "שעות * 14.3" in _text(b)}
    assert len(rates) == 1


def test_the_lawyers_certification_is_not_cut():
    data, _ = build_affidavit_docx_checked(_ssot("youth, construction"), Options())
    blocks = _blocks(data)
    head = next(i for i, b in enumerate(blocks) if _text(b) == "אישור")
    assert _has(blocks[head], "w:keepNext")
    assert _has(blocks[head + 1], "w:keepLines") and _has(blocks[head + 1], "w:keepNext")
