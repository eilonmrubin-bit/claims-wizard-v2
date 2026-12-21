"""Plain text from office documents, for the search index. Local only, read only.

Word (.docx and the old .doc), PDF (its text layer), Excel (.xlsx), text (.txt/.md/.csv).
Other kinds (scans and photos without a text layer, mail) are indexed by file name and folder
only, for now (scans need OCR). Every reader caps what it reads, so a huge
or broken file costs little and never stops the indexing.
"""

from __future__ import annotations

import html
import re
import sys
import zipfile
from pathlib import Path

MAX_CHARS = 1_000_000          # text kept per document
MAX_XML_BYTES = 30_000_000     # uncompressed part of a .docx read at most
MAX_CELLS = 100_000            # Excel cells read at most

MAX_PDF_PAGES = 200            # PDF pages read at most

TEXT_SUFFIXES = (".docx", ".doc", ".pdf", ".xlsx", ".txt", ".md", ".csv")

_W_TEXT = re.compile(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>|</w:p>|<w:tab/>|<w:br/>")


def _docx(path: Path) -> str:
    parts: list[str] = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist()
                 if n == "word/document.xml" or re.match(r"word/(header|footer)\d*\.xml$", n)]
        for name in names:
            if z.getinfo(name).file_size > MAX_XML_BYTES:
                continue
            xml = z.read(name).decode("utf-8", errors="replace")
            for m in _W_TEXT.finditer(xml):
                token = m.group(0)
                if token == "</w:p>":
                    parts.append("\n")
                elif token in ("<w:tab/>", "<w:br/>"):
                    parts.append(" ")
                else:
                    parts.append(html.unescape(m.group(1)))
    return "".join(parts)


def _xlsx(path: Path) -> str:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    out: list[str] = []
    cells = 0
    try:
        for ws in wb.worksheets:
            out.append(str(ws.title))
            for row in ws.iter_rows(values_only=True):
                values = [str(v) for v in row if v is not None and str(v).strip()]
                if values:
                    out.append(" ".join(values))
                cells += len(row)
                if cells > MAX_CELLS:
                    return "\n".join(out)
    finally:
        wb.close()
    return "\n".join(out)


def _doc(path: Path) -> str:
    """Text of an old Word file (Word 97-2003 .doc): the pieces listed in its piece table.

    Format: [MS-DOC] (FIB -> Clx in the table stream -> PlcPcd). A piece is either UTF-16LE or
    "compressed" (one byte per character, Windows-1252). Field codes (between 0x13 and 0x14)
    are dropped, their shown text (0x14..0x15) is kept. Encrypted files give ''.
    """
    import olefile

    if not olefile.isOleFile(str(path)):
        return ""
    with olefile.OleFileIO(str(path)) as ole:
        if not ole.exists("WordDocument"):
            return ""
        word = ole.openstream("WordDocument").read()
        if len(word) < 0x200 or int.from_bytes(word[0:2], "little") != 0xA5EC:
            return ""
        flags = int.from_bytes(word[0x0A:0x0C], "little")
        if flags & 0x0100:  # fEncrypted
            return ""
        table_name = "1Table" if flags & 0x0200 else "0Table"
        if not ole.exists(table_name):
            return ""
        table = ole.openstream(table_name).read()
    # FIB: base (32 bytes), csw + fibRgW, cslw + fibRgLw, cbRgFcLcb + fibRgFcLcb
    pos = 32
    csw = int.from_bytes(word[pos:pos + 2], "little")
    pos += 2 + csw * 2
    cslw = int.from_bytes(word[pos:pos + 2], "little")
    pos += 2 + cslw * 4
    cb = int.from_bytes(word[pos:pos + 2], "little")
    pos += 2
    if cb <= 33:
        return ""
    fc_clx = int.from_bytes(word[pos + 33 * 8:pos + 33 * 8 + 4], "little")
    lcb_clx = int.from_bytes(word[pos + 33 * 8 + 4:pos + 33 * 8 + 8], "little")
    clx = table[fc_clx:fc_clx + lcb_clx]
    i = 0
    while i < len(clx) and clx[i] == 0x01:  # Prc: skip
        i += 3 + int.from_bytes(clx[i + 1:i + 3], "little")
    if i >= len(clx) or clx[i] != 0x02:
        return ""
    lcb = int.from_bytes(clx[i + 1:i + 5], "little")
    plc = clx[i + 5:i + 5 + lcb]
    n = (len(plc) - 4) // 12
    if n <= 0:
        return ""
    cps = [int.from_bytes(plc[k * 4:k * 4 + 4], "little") for k in range(n + 1)]
    parts: list[str] = []
    total = 0
    for k in range(n):
        pcd = plc[(n + 1) * 4 + k * 8:(n + 1) * 4 + k * 8 + 8]
        fc = int.from_bytes(pcd[2:6], "little")
        count = max(0, cps[k + 1] - cps[k])
        if fc & 0x40000000:
            start = (fc & ~0x40000000) // 2
            parts.append(word[start:start + count].decode("cp1252", errors="replace"))
        else:
            parts.append(word[fc:fc + count * 2].decode("utf-16-le", errors="replace"))
        total += count
        if total > MAX_CHARS:
            break
    return _clean_doc_text("".join(parts))


def _clean_doc_text(text: str) -> str:
    out: list[str] = []
    depth = 0          # inside a field's code (0x13 .. 0x14)
    for ch in text:
        o = ord(ch)
        if o == 0x13:
            depth += 1
        elif o == 0x14:
            depth = max(0, depth - 1)
        elif o == 0x15:
            depth = max(0, depth - 1) if depth else 0
        elif depth:
            continue
        elif ch in "\r\x0b\x0c":
            out.append("\n")
        elif ch in "\x07\t":
            out.append(" ")
        elif o >= 0x20 or ch == "\n":
            out.append(ch)
    return "".join(out)


_HEBREW_WORD = re.compile(r"[\u05d0-\u05ea]{2,}")
_FINALS = "ךםןףץ"


def _logical_order(text: str) -> str:
    """Some PDFs keep Hebrew in visual order (each word reversed: "ןסח" for "חסן"). A line whose
    Hebrew words mostly start with a final letter is turned back, so the search finds them."""
    lines = []
    for line in text.split("\n"):
        words = _HEBREW_WORD.findall(line)
        starts = sum(1 for w in words if w[0] in _FINALS and w[-1] not in _FINALS)
        ends = sum(1 for w in words if w[-1] in _FINALS and w[0] not in _FINALS)
        if starts >= 2 and starts > ends * 2:
            line = _HEBREW_WORD.sub(lambda m: m.group(0)[::-1], line)
        lines.append(line)
    return "\n".join(lines)


def _pdf(path: Path) -> str:
    """The text layer of a PDF (a scan without one gives '')."""
    import logging

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)  # broken files are common; not our log
    reader = PdfReader(str(path), strict=False)
    if reader.is_encrypted:
        try:
            if not reader.decrypt(""):
                return ""
        except Exception:
            return ""
    parts: list[str] = []
    total = 0
    for page in reader.pages[:MAX_PDF_PAGES]:
        try:
            t = page.extract_text() or ""
        except Exception:
            continue
        parts.append(t)
        total += len(t)
        if total > MAX_CHARS:
            break
    return _logical_order("\n".join(parts))


def _plain(path: Path) -> str:
    raw = path.read_bytes()[: MAX_CHARS * 4]
    for enc in ("utf-8-sig", "cp1255"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


_warned: set[str] = set()


def _warn_missing(exc: ImportError) -> None:
    name = getattr(exc, "name", None) or str(exc)
    if name not in _warned:
        _warned.add(name)
        print(f"[hub] text reader unavailable, library missing: {name}", file=sys.stderr)


def extract_text(path: Path) -> str:
    """The document's text ('' when the kind has no reader or the file cannot be read)."""
    suffix = path.suffix.lower()
    try:
        if suffix == ".docx":
            text = _docx(path)
        elif suffix == ".doc":
            text = _doc(path)
        elif suffix == ".pdf":
            text = _pdf(path)
        elif suffix == ".xlsx":
            text = _xlsx(path)
        elif suffix in (".txt", ".md", ".csv"):
            text = _plain(path)
        else:
            return ""
    except ImportError as exc:
        # A reader's library is missing from this installation (e.g. "poetry install" not run
        # after an update). Say so once instead of quietly indexing by name only.
        _warn_missing(exc)
        return ""
    except Exception:  # a broken or locked file is indexed by name only
        return ""
    text = re.sub(r"[ \t]+", " ", text)
    return text[:MAX_CHARS]
