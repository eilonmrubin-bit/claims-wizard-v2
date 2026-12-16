"""Plain text from office documents, for the search index. Local only, read only.

Word (.docx), Excel (.xlsx), text (.txt/.md/.csv). Other kinds (PDF, old .doc, mail) are
indexed by file name and folder only, for now. Every reader caps what it reads, so a huge
or broken file costs little and never stops the indexing.
"""

from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path

MAX_CHARS = 1_000_000          # text kept per document
MAX_XML_BYTES = 30_000_000     # uncompressed part of a .docx read at most
MAX_CELLS = 100_000            # Excel cells read at most

TEXT_SUFFIXES = (".docx", ".xlsx", ".txt", ".md", ".csv")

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
