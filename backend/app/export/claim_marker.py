"""Hidden marker in the statement of claim (כתב תביעה) that the wizard makes.

The home screen's "הכנה לתצהיר" card takes only claims made by the wizard (user, 16.12.2026).
The claim carries custom document properties (docProps/custom.xml, File › Info › Properties in
Word): the program, its version and the client's internal number. Nothing shows in the document,
and Word keeps them when the file is edited and saved again.
"""
from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape

APP = "ClaimsWizard"
P_APP = "ClaimsWizardDocument"   # value: "claim"
P_VERSION = "ClaimsWizardVersion"
P_CASE = "ClaimsWizardCaseId"

_CUSTOM = "docProps/custom.xml"
_CUSTOM_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties"
_CUSTOM_CT = "application/vnd.openxmlformats-officedocument.custom-properties+xml"
_FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"


def _custom_xml(props: dict[str, str]) -> str:
    items = "".join(
        f'<property fmtid="{_FMTID}" pid="{i}" name="{escape(k)}"><vt:lpwstr>{escape(v)}</vt:lpwstr></property>'
        for i, (k, v) in enumerate(props.items(), start=2)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        f"{items}</Properties>"
    )


def add_marker(docx: bytes, version: str, case_id: str | None) -> bytes:
    """The same document with the wizard's properties (replacing custom properties it had)."""
    props = {P_APP: "claim", P_VERSION: version, P_CASE: case_id or ""}
    src = zipfile.ZipFile(io.BytesIO(docx))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            if item.filename == _CUSTOM:
                continue
            data = src.read(item.filename)
            if item.filename == "[Content_Types].xml":
                text = data.decode("utf-8")
                if "/docProps/custom.xml" not in text:
                    text = text.replace(
                        "</Types>",
                        f'<Override PartName="/docProps/custom.xml" ContentType="{_CUSTOM_CT}"/></Types>',
                    )
                data = text.encode("utf-8")
            elif item.filename == "_rels/.rels":
                text = data.decode("utf-8")
                if _CUSTOM_REL_TYPE not in text:
                    text = text.replace(
                        "</Relationships>",
                        f'<Relationship Id="rIdClaimsWizard" Type="{_CUSTOM_REL_TYPE}" Target="docProps/custom.xml"/>'
                        "</Relationships>",
                    )
                data = text.encode("utf-8")
            dst.writestr(item, data)
        dst.writestr(_CUSTOM, _custom_xml(props))
    return out.getvalue()


def read_marker(docx: bytes) -> dict[str, str] | None:
    """The wizard's properties in a Word file, or None (not a docx, or not made by the wizard)."""
    try:
        with zipfile.ZipFile(io.BytesIO(docx)) as z:
            if _CUSTOM not in z.namelist():
                return None
            text = z.read(_CUSTOM).decode("utf-8", "replace")
    except (zipfile.BadZipFile, KeyError, OSError, ValueError):
        return None
    found: dict[str, str] = {}
    for name, value in re.findall(r'name="([^"]+)"[^>]*>\s*<vt:lpwstr>([^<]*)</vt:lpwstr>', text):
        found[name] = (value.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
                       .replace("&apos;", "'").replace("&amp;", "&"))
    if found.get(P_APP) != "claim":
        return None
    return {"version": found.get(P_VERSION, ""), "case_id": found.get(P_CASE, "")}
