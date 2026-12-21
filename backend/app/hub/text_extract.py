"""Plain text from office documents, for the search index. Local only, read only.

Word (.docx and the old binary .doc), Excel (.xlsx), text (.txt/.md/.csv). Other kinds (PDF,
mail) are indexed by file name and folder only, for now. Every reader caps what it reads, so a huge
or broken file costs little and never stops the indexing.
"""

from __future__ import annotations

import html
import re
import struct
import zipfile
from pathlib import Path

MAX_CHARS = 1_000_000          # text kept per document
MAX_XML_BYTES = 30_000_000     # uncompressed part of a .docx read at most
MAX_CELLS = 100_000            # Excel cells read at most

TEXT_SUFFIXES = (".docx", ".doc", ".xlsx", ".txt", ".md", ".csv")
# Kinds that got a text reader after the first libraries were built: their documents indexed
# without text are read once more (library.py, meta "text_readers").
TEXT_READERS_VERSION = 2  # 2: .doc
NEW_TEXT_SUFFIXES = (".doc",)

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
    """Text of an old Word document (Word 97-2003 .doc): the pieces listed in its piece table.

    The file is an OLE compound file: the "WordDocument" stream holds the text and the FIB
    (file information block); the piece table (CLX) is in the "0Table" or "1Table" stream.
    Each piece is UTF-16 (Hebrew) or, when "compressed", one byte per character (cp1252).
    Paragraph marks (\\r) become new lines; cell and line-break marks become spaces/new lines.
    """
    import olefile

    with olefile.OleFileIO(str(path)) as ole:
        if not ole.exists("WordDocument"):
            return ""
        word = ole.openstream("WordDocument").read()
        if len(word) < 0x01AA or struct.unpack_from("<H", word, 0)[0] != 0xA5EC:
            return ""
        flags = struct.unpack_from("<H", word, 0x0A)[0]
        if flags & 0x0100:  # encrypted
            return ""
        table_name = "1Table" if flags & 0x0200 else "0Table"
        if not ole.exists(table_name):
            return ""
        table = ole.openstream(table_name).read()
    fc_clx, lcb_clx = struct.unpack_from("<II", word, 0x01A2)
    clx = table[fc_clx:fc_clx + lcb_clx]
    i = 0
    while i < len(clx) and clx[i] == 0x01:  # Prc entries (formatting), skipped
        i += 3 + struct.unpack_from("<H", clx, i + 1)[0]
    if i >= len(clx) or clx[i] != 0x02:
        return ""
    lcb = struct.unpack_from("<I", clx, i + 1)[0]
    plc = clx[i + 5:i + 5 + lcb]
    n = (len(plc) - 4) // 12  # (n + 1) CPs of 4 bytes + n PCDs of 8 bytes
    cps = struct.unpack_from(f"<{n + 1}I", plc, 0)
    parts: list[str] = []
    total = 0
    for k in range(n):
        fc = struct.unpack_from("<I", plc, 4 * (n + 1) + 8 * k + 2)[0]
        count = cps[k + 1] - cps[k]
        if count <= 0:
            continue
        if fc & 0x40000000:
            start = (fc & 0x3FFFFFFF) // 2
            piece = word[start:start + count].decode("cp1252", errors="replace")
        else:
            piece = word[fc:fc + 2 * count].decode("utf-16-le", errors="replace")
        parts.append(piece)
        total += len(piece)
        if total > MAX_CHARS:
            break
    text = "".join(parts)
    # Field codes (\x13 code \x14 result \x15): keep the result only
    text = re.sub(r"\x13[^\x13\x14\x15]*\x14", "", text)
    text = re.sub(r"\x13[^\x13\x14\x15]*\x15", "", text)
    text = text.replace("\r", "\n").replace("\x07", "\n").replace("\x0b", " ").replace("\x0c", "\n")
    return re.sub(r"[\x00-\x08\x0e-\x1f]", "", text)


def _plain(path: Path) -> str:
    raw = path.read_bytes()[: MAX_CHARS * 4]
    for enc in ("utf-8-sig", "cp1255"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def extract_text(path: Path) -> str:
    """The document's text ('' when the kind has no reader or the file cannot be read)."""
    suffix = path.suffix.lower()
    try:
        if suffix == ".docx":
            text = _docx(path)
        elif suffix == ".doc":
            text = _doc(path)
        elif suffix == ".xlsx":
            text = _xlsx(path)
        elif suffix in (".txt", ".md", ".csv"):
            text = _plain(path)
        else:
            return ""
    except Exception:  # a broken or locked file is indexed by name only
        return ""
    text = re.sub(r"[ \t]+", " ", text)
    return text[:MAX_CHARS]
