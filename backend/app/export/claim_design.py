"""The general design of the statement of claim, chosen in "עורך הנוסחים" (claim-export/SKILL.md): size,
bold and underline by kind of paragraph, and the space between the lines. Only what differs from the
program's own design is applied. Looks only: no word and no figure changes here."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable

from .claim_docx import _order_rpr, para_text, q

# The program's design, as the claim is written today (David; sizes in points)
DEFAULTS = {
    "head": {"s": 12, "b": True, "u": True},    # תנאי עבודה, הפסקת העבודה, המסגרת הנורמטיבית
    "cause": {"s": 13, "b": True, "u": True},   # a cause, סעדים, כללי
    "text": {"s": 12, "b": False, "u": False},
    "calc": {"s": 12, "b": False, "u": False},
    "app": {"s": 12, "b": False, "u": False},   # מצ"ב העתק ...
}
SIZES = (10, 11, 12, 13, 14, 16, 18)
LINES = ("1", "1.15", "1.5", "2")
DEFAULT_LINES = "1.5"
_FACT_HEADS = ("תנאי עבודה", "הפסקת העבודה", "המסגרת הנורמטיבית")


def _kind(p: ET.Element, heading: str | None) -> str:
    from .claim_rewording import is_calculation
    text = para_text(p).strip()
    if heading:
        return "head" if heading.startswith(_FACT_HEADS) else "cause"
    if text.startswith('מצ"ב'):
        return "app"
    return "calc" if is_calculation(text) else "text"


def _run(r: ET.Element, was: dict, new: dict) -> None:
    rpr = r.find(q("rPr"))
    if rpr is None:
        rpr = ET.Element(q("rPr"))
        r.insert(0, rpr)
    if new["s"] != was["s"]:
        for tag in ("sz", "szCs"):  # an amount that is larger than its sentence stays larger
            el = rpr.find(q(tag))
            if el is None:
                el = ET.SubElement(rpr, q(tag), {q("val"): str(was["s"] * 2)})
            el.set(q("val"), str(int(float(el.get(q("val")))) + 2 * (new["s"] - was["s"])))
    for key, tags in (("b", ("b", "bCs")), ("u", ("u",))):
        if new[key] == was[key]:
            continue
        for tag in tags:
            for el in rpr.findall(q(tag)):
                rpr.remove(el)
            if new[key]:
                ET.SubElement(rpr, q(tag), {q("val"): "single"} if tag == "u" else {})
    _order_rpr(rpr)


def apply_design(root: ET.Element, design: dict, heading_of: Callable[[ET.Element], str | None]) -> None:
    kinds = design.get("kinds") or {}
    changed = {k: DEFAULTS[k] | kinds[k] for k in kinds if k in DEFAULTS and DEFAULTS[k] | kinds[k] != DEFAULTS[k]}
    lines = design.get("lines") or DEFAULT_LINES
    if not changed and lines == DEFAULT_LINES:
        return
    started = False
    for p in list(root.iter(q("p"))):
        text = para_text(p).strip()
        if text == "כתב תביעה":
            started = True
            continue
        if not started or not text:
            continue
        kind = _kind(p, heading_of(p))
        if kind in changed:
            for r in p.iter(q("r")):
                if r.find(q("t")) is not None:
                    _run(r, DEFAULTS[kind], changed[kind])
        spacing = p.find(f"{q('pPr')}/{q('spacing')}")
        if lines != DEFAULT_LINES and spacing is not None and spacing.get(q("line")) == "360":
            spacing.set(q("line"), str(round(240 * float(lines))))
