"""The claim and the exhibits it cites, in one PDF for one print job (user, 25.12.2026;
docs/skills/claim-export "הדפסה עם הנספחים").

What is printed is decided by the claim's Word file itself, with the edits made in it: the exhibit
letters it cites, in the order of the alphabet. A letter that is a sheet of the calculation
appendix is printed from the Excel file; any other letter is a document the office attaches.
Nothing here is calculated and no number is written.
"""

from __future__ import annotations
import io
import re
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

from .excel_appendix import MTSH_REPORT, PAYSLIPS, appendix_letters, hebrew_letter

A4 = (595.28, 841.89)
STRIP = 36.0  # points kept free above an attached page for "נספח א'"

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_L = r"[א-ת](?:'|\"[א-ת])"
_SEP = r"(?:, ?| ו-?| ?- ?| עד )"
# "מסומן באות א'", "בנספח ג'", "מסומנים באותיות ב'-ד'"; "נספח ב' לצו" is the order's own appendix
_CITED = re.compile(rf"(?:נספח(?:ים)?|מסומ(?:ן|נת|נים|נות)(?: באות(?:יות)?)?) ({_L}(?:{_SEP}{_L})*)"
                    r"(?! ל(?:ו|צו|חוק|תקנות)(?![א-ת]))")
_RANGE = re.compile(rf"({_L})(?: ?- ?| עד )({_L})")
ORDER = {hebrew_letter(n): n for n in range(1, 100)}

TITLES = {PAYSLIPS: "תלושי שכר", MTSH_REPORT: 'ריכוז נתוני השתכרות (מת"ש)'}


class BundleError(ValueError):
    """The bundle cannot be made; the message is shown to the user."""


@dataclass
class Exhibit:
    letter: str
    title: str
    sheet: str | None  # a sheet of the calculation appendix; None = a file the user attaches


@dataclass
class Attached:
    name: str
    data: bytes


@dataclass
class Bundle:
    claim: bytes
    appendix: bytes | None
    exhibits: list[Exhibit]
    files: dict[str, list[Attached]] = field(default_factory=dict)
    duplex: bool = False


def _plain(text: str) -> str:
    text = re.sub("[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", text)
    for a, b in (("׳", "'"), ("’", "'"), ("‘", "'"), ("״", '"'), ("”", '"'), ("“", '"'), ("–", "-"), ("־", "-"), ("\xa0", " ")):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text).strip()


def _paragraphs(docx: bytes) -> list[str]:
    try:
        with zipfile.ZipFile(io.BytesIO(docx)) as z:
            root = ET.fromstring(z.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise BundleError("קובץ כתב התביעה אינו נקרא. יש לפתוח אותו בוורד ולשמור אותו שוב.")
    out = []
    for p in root.iter(f"{_W}p"):
        text = "".join(t.text or "" if t.tag == f"{_W}t" else " "
                       for t in p.iter() if t.tag in (f"{_W}t", f"{_W}tab", f"{_W}br"))
        if text.strip():
            out.append(_plain(text))
    return out


def cited_letters(docx: bytes) -> dict[str, str]:
    """Letter → the first sentence that cites it, in the order of the letters (א' to the last)."""
    found: dict[str, str] = {}
    for text in _paragraphs(docx):
        for m in _CITED.finditer(text):
            letters = re.findall(_L, m.group(1))
            for a, b in _RANGE.findall(m.group(1)):
                if a in ORDER and b in ORDER:
                    letters += [hebrew_letter(n) for n in range(ORDER[a], ORDER[b] + 1)]
            for x in letters:
                if x in ORDER:
                    found.setdefault(x, text)
    return dict(sorted(found.items(), key=lambda kv: ORDER[kv[0]]))


def sheet_letters(xlsx: bytes) -> dict[str, str]:
    """Letter → sheet name, as the appendix itself marks its sheets (the header of every page)."""
    # Read from the sheets' own XML: openpyxl loses a header with a quote mark in it (נספח י"א)
    ss = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    out = {}
    try:
        with zipfile.ZipFile(io.BytesIO(xlsx)) as z:
            files = {r.get("Id"): r.get("Target", "") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
            for sheet in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{ss}sheet"):
                target = files[sheet.get(rid)]
                part = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
                head = next(ET.fromstring(z.read(part)).iter(f"{ss}oddHeader"), None)
                left = re.search(r"&L(.*?)(?=&[CR]|$)", (head.text or "") if head is not None else "", re.S)
                text = re.sub(r'&"[^"]*"|&K[0-9A-F]{6}|&\d+|&[BIUESXY]', "", left.group(1)) if left else ""
                m = re.fullmatch(rf"נספח ({_L})", _plain(text))
                if m:
                    out[m.group(1)] = sheet.get("name")
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise BundleError("קובץ נספח החישובים אינו נקרא. יש לפתוח אותו באקסל ולשמור אותו שוב.")
    return out


def exhibits(docx: bytes, xlsx: bytes | None, ssot: dict) -> list[Exhibit]:
    """The exhibits the claim cites, and only them, in the order of their letters."""
    sheets = sheet_letters(xlsx) if xlsx else {}
    known = {letter: TITLES[rid] for rid, letter in appendix_letters(ssot).items() if rid in TITLES}
    out = []
    for letter, sentence in cited_letters(docx).items():
        if letter in sheets:
            out.append(Exhibit(letter, sheets[letter], sheets[letter]))
        else:
            short = sentence if len(sentence) <= 90 else sentence[:90].rsplit(" ", 1)[0] + "..."
            out.append(Exhibit(letter, known.get(letter) or short, None))
    return out


# ---- the PDF ---------------------------------------------------------------------------------

_IMAGES = (".jpg", ".jpeg", ".png")
_WORD = (".docx", ".doc")


def labels_docx(letters: list[str]) -> bytes:
    """A page for each attached exhibit with "נספח א'" alone in its top left corner, as the
    appendix's sheets carry it. Word draws it, so the Hebrew font is the claim's own."""
    paras = "".join(
        '<w:p><w:pPr>' + ("<w:pageBreakBefore/>" if i else "") + '<w:bidi/><w:spacing w:before="0" w:after="0"/><w:jc w:val="end"/></w:pPr>'
        '<w:r><w:rPr><w:rFonts w:ascii="David" w:hAnsi="David" w:cs="David"/><w:b/><w:bCs/><w:sz w:val="28"/>'
        f'<w:szCs w:val="28"/><w:rtl/></w:rPr><w:t>נספח {x}</w:t></w:r></w:p>' for i, x in enumerate(letters))
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", head + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                   'wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", head + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   f'<Relationship Id="rId1" Type="{rel}" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", head + f'<w:document {ns}><w:body>{paras}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                   '<w:pgMar w:top="284" w:right="576" w:bottom="284" w:left="576" w:header="0" w:footer="0" w:gutter="0"/>'
                   '</w:sectPr></w:body></w:document>')
    return buf.getvalue()


def _image_pdf(att: Attached) -> bytes:
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(att.data)))
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            white = Image.new("RGB", img.size, "white")
            white.paste(img, mask=img.getchannel("A"))
            img = white
        img = img.convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise BundleError(f'התמונה "{att.name}" אינה נקראת.')
    w, h = A4 if img.height >= img.width else A4[::-1]
    buf = io.BytesIO()
    img.save(buf, "PDF", resolution=max(img.width / w, img.height / h) * 72)
    return buf.getvalue()


def _reader(data: bytes, name: str):
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise BundleError(f'הקובץ "{name}" מוגן בסיסמה. יש לשמור אותו בלי סיסמה ולצרף שוב.')
        len(reader.pages)
        return reader
    except BundleError:
        raise
    except Exception:
        raise BundleError(f'הקובץ "{name}" אינו נקרא. יש לשמור אותו שוב כ-PDF ולצרף.')


def _flatten_annotations(page) -> None:
    """Draw stamps, signatures and filled form fields into the page itself: placing the page
    below its label moves the page's content only, and they would be left out of the print."""
    from pypdf import Transformation
    from pypdf.generic import ContentStream, DecodedStreamObject, DictionaryObject, NameObject

    ops, forms = [], {}
    for i, ref in enumerate(page.get("/Annots") or []):
        a = ref.get_object()
        if a.get("/Subtype") in ("/Popup", "/Link") or int(a.get("/F", 0)) & 0b100010:  # hidden, no view
            continue
        look = (a.get("/AP") or {}).get("/N")
        look = look.get_object() if look is not None else None
        if look is not None and "/BBox" not in look:  # a look per state (a check box)
            look = look.get(a.get("/AS", "/Off"))
            look = look.get_object() if look is not None else None
        if look is None or "/Rect" not in a:
            continue
        x0, y0, x1, y1 = (float(v) for v in look["/BBox"])
        own = Transformation(tuple(float(v) for v in look["/Matrix"])) if "/Matrix" in look else Transformation()
        pts = [own.apply_on(p) for p in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
        bx, by = min(p[0] for p in pts), min(p[1] for p in pts)
        bw, bh = max(p[0] for p in pts) - bx, max(p[1] for p in pts) - by
        r = [float(v) for v in a["/Rect"]]
        rx, ry, rw, rh = min(r[0], r[2]), min(r[1], r[3]), abs(r[2] - r[0]), abs(r[3] - r[1])
        if not (bw and bh and rw and rh):
            continue
        sx, sy = rw / bw, rh / bh
        forms[f"/CwAnnot{i}"] = look
        ops.append(f"q {sx:.6f} 0 0 {sy:.6f} {rx - bx * sx:.4f} {ry - by * sy:.4f} cm /CwAnnot{i} Do Q")
    if not ops:
        return
    res = DictionaryObject(page["/Resources"].get_object() if "/Resources" in page else {})
    xobj = DictionaryObject(res["/XObject"].get_object() if "/XObject" in res else {})
    for name, look in forms.items():
        xobj[NameObject(name)] = look.indirect_reference or look
    res[NameObject("/XObject")] = xobj
    page[NameObject("/Resources")] = res
    old = page.get_contents()
    stream = DecodedStreamObject()
    stream.set_data(b"q\n" + (old.get_data() if old is not None else b"") + b"\nQ\n" + "\n".join(ops).encode())
    page[NameObject("/Contents")] = ContentStream(stream, page.pdf)
    del page["/Annots"]


def _attach(out, reader, label) -> None:
    """The pages of an attached file, each on an A4 page under its label; nothing is covered."""
    from pypdf import PdfWriter, Transformation
    src = PdfWriter()
    src.append(reader, import_outline=False)
    for page in src.pages:
        _flatten_annotations(page)
        page.transfer_rotation_to_content()
        box = page.cropbox
        w, h = float(box.width), float(box.height)
        pw, ph = A4 if h >= w else A4[::-1]
        s = min(pw / w, (ph - STRIP) / h, 1.0)
        new = out.add_blank_page(pw, ph)
        new.merge_transformed_page(page, Transformation().translate(-float(box.left), -float(box.bottom)).scale(s)
                                   .translate((pw - w * s) / 2, (ph - STRIP - h * s)))
        new.merge_transformed_page(label, Transformation().translate(0, ph - A4[1]))


def build_pdf(b: Bundle, convert) -> bytes:
    """convert(word: {key: (suffix, bytes)}, workbook, sheet names) → {key or sheet name: PDF bytes}
    (office_pdf.convert). An exhibit without a file is left out: the screen says so before printing."""
    from pypdf import PdfWriter

    attached = [e for e in b.exhibits if e.sheet is None and b.files.get(e.letter)]
    word = {"claim": (".docx", b.claim)}
    if attached:
        word["labels"] = (".docx", labels_docx([e.letter for e in attached]))
    for e in attached:
        for i, att in enumerate(b.files[e.letter]):
            ext = "." + att.name.lower().rpartition(".")[2]
            if ext in _WORD:
                word[f"{e.letter}|{i}"] = (ext, att.data)
            elif ext != ".pdf" and ext not in _IMAGES:
                raise BundleError(f'אי אפשר לצרף את "{att.name}". אפשר לצרף קובצי PDF, וורד או תמונה (JPG, PNG).')
    sheets = [e.sheet for e in b.exhibits if e.sheet]
    pdfs = convert(word, b.appendix if sheets else None, sheets)

    labels = _reader(pdfs["labels"], "labels").pages if attached else []
    out = PdfWriter()
    out.append(_reader(pdfs["claim"], "כתב התביעה"), import_outline=False)
    for e in b.exhibits:
        if e.sheet is None and not b.files.get(e.letter):
            continue
        if b.duplex and len(out.pages) % 2:
            out.add_blank_page(*A4)  # printed on both sides, an exhibit starts on a new sheet
        if e.sheet:
            out.append(_reader(pdfs[e.sheet], e.sheet), import_outline=False)
            continue
        for i, att in enumerate(b.files[e.letter]):
            key = f"{e.letter}|{i}"
            data = pdfs.get(key) or (_image_pdf(att) if att.name.lower().endswith(_IMAGES) else att.data)
            _attach(out, _reader(data, att.name), labels[attached.index(e)])
    buf = io.BytesIO()
    out.write(buf)
    return buf.getvalue()
