"""The office's document templates, seen from the guide (affidavit SKILL §9א): the affidavits and the
statement of claim, empty: every detail is a yellow placeholder. They are written by the same generators
as a client's documents, from one internal case (template_case.json) whose details are then taken out:
the Word file the claim starts from still holds sentences the generator replaces, so it is not what
comes out."""

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.encoders import jsonable_encoder

from ..calc_fingerprint import calc_stamp
from ..pipeline import run_full_pipeline
from ..ssot_io.read_input import read_ssot_input
from ..ssot_io.serialize import serialize_calculation_result
from ..wording_store import load, stamp
from .exports import _deliver_export, _refuse_mismatch
from .wording import in_office_wording

router = APIRouter()

CASE = Path(__file__).resolve().parents[1] / "export" / "templates" / "template_case.json"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
# kind → the export window's choices; None = the statement of claim
TEMPLATES: dict[str, dict[str, Any] | None] = {
    "main": {},
    "discovery": {"document": "discovery"},
    "remote_in_israel": {"verification": "remote", "in_israel": True},
    "remote_abroad": {"verification": "remote", "in_israel": False},
    "claim": None,
}


@router.post("/export/template")
def export_template_endpoint(payload: dict[str, Any] = Body(...)):
    """{"kind": one of TEMPLATES, "open", "file_name"}. Answers the docx file."""
    kind = payload.get("kind")
    if kind not in TEMPLATES:
        raise HTTPException(status_code=404, detail="התבנית לא נמצאה.")
    from ..export.affidavit_docx import Options, build_affidavit_in_wording
    from ..export.claim_docx import build_claim_docx_checked
    from ..export.document_template import empty_template

    result = run_full_pipeline(read_ssot_input(json.loads(CASE.read_text(encoding="utf-8"))))
    ssot = json.loads(json.dumps(serialize_calculation_result(result.ssot), ensure_ascii=False, default=jsonable_encoder))
    choices = TEMPLATES[kind]
    if choices is None:
        content, problems = build_claim_docx_checked(ssot)
    else:
        wording = load()
        content, problems, _ = build_affidavit_in_wording(ssot, Options(**choices), wording)
    _refuse_mismatch(f"template {kind}", ssot, problems)
    if choices is None:
        content, wording, _ = in_office_wording(content, ssot)
    request = {k: payload.get(k) for k in ("open", "file_name")} | {"kind": kind, "calc_stamp": calc_stamp(),
                                                               "wording": stamp(wording)}
    return _deliver_export(empty_template(content), DOCX, request, kind=f"template-{kind}")
