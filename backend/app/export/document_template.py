"""A generated document → an empty template (affidavit SKILL §9א; user, 22.12.2026: "תבנית ריקה, בלי פרטים
בדויים"). Whatever belongs to the case turns into a yellow placeholder. The rule is the safe one: every
number goes, except the ones the law or the document's own structure sets (_KEEP)."""

import io
import re
import zipfile

from .claim_docx import _dump, _load, highlight_placeholders, q, replace_span

_NUM = r"\d[\d,]*(?:\.\d+)?"
_DATE = r"\d{2}\.\d{2}\.\d{4}"
_MONTH = "(?:ינואר|פברואר|מרץ|אפריל|מאי|יוני|יולי|אוגוסט|ספטמבר|אוקטובר|נובמבר|דצמבר)"
_COUNT = "(?:יומיים|שלושה|ארבעה|חמישה|שישה|שבעה)"

# Not the case's: a law's year and sections, a cross-reference, statutory rates and hours, the office.
_KEEP = re.compile("|".join((
    r"\[(?!\()[^\[\]]*\]",  # not "[(a) * b]", a yearly calculation
    r"^\"?\([12]\) .*",  # the notice law, quoted
    r"^(?:מרח'|טל:).*",
    r"(?<=מהכתובת )[^,]+,",
    r"[א-ת]+\"[א-ת]-\d{4}",
    r"(?:סעיף|תקנה) \d+(?: ?[א-ת]'?(?![א-ת]))?(?: ?\([^)]{1,2}\))*",
    r"(?<![\d.])(?:125|150|25|6|6\.5)%",
    r"42 שעות|182 שעות|8\.4 שעות בשבוע של חמישה ימים|8 שעות בשבוע של שישה ימים",
    r"(?:מ-)?200 ימים|166\.67 ימים|(?:מ-)?240 ימ(?:ים|י עבודה)|(?<![\d.,])9 ימי חג",
)))

# The case's, by kind; what is left after them is a plain "[מספר]".
_MASKS = tuple((re.compile(pattern), new) for pattern, new in (
    (r"(?<=לימי הבראה כדלהלן: ).*(?= ערך יום הבראה)",
     "בשנת העבודה שמיום [תאריך] ועד ליום [תאריך] (שנת ותק [מספר]) – [מספר] ימי הבראה."),
    (r"(?<=בתקופת התביעה עמד על ).*", "[סכום] ₪."),
    (r"בשנים \d{4}.*?ימי חופשה בכל שנה", "בשנת [שנה] (שנת ותק [מספר]) – [מספר] ימי חופשה"),
    (r"(?<=בבית הדין האזורי לעבודה ב)[א-ת\-]+(?: [א-ת\-]+)*", "[עיר]"),
    (r"(?<=יליד )\d{4}", "[שנת לידה]"),
    (_DATE, "[תאריך]"),
    (_MONTH + r" \d{4}", "[חודש ושנה]"),
    (r"(?<![\d.,])\d{1,2}:\d{2}", "[שעה]"),
    (r"^\d{4}(?=:)|(?<=^שנת )\d{4}(?=:)|(?<=בשנת )\d{4}", "[שנה]"),
    (_NUM + " ₪", "[סכום] ₪"),
    (r"(?<=שנת עבודה )\d+", "[מספר]"),
    (_NUM + " שנים(?: וחצי)? עבודה", "[מספר] שנות עבודה"),
    (r"בימים [א-ת]'-[א-ת]'", "ב[ימי העבודה]"),
    (_COUNT + r" ימים בשבוע(?! ו-8)", "[מספר] ימים בשבוע"),
    (r"(?<=אוכל בת )[^()]*(?= \()", "[משך ההפסקה]"),
    (r"(?<=בימי המנוחה \()[^()]*(?=\))", "[ימי המנוחה]"),
    (_NUM + "%", "[שיעור]%"),
    (_NUM, "[מספר]"),
))
# Lines that repeat once a year, a wage or a period: the template shows one.
_REPEATED = re.compile(r"^(שנת עבודה \[|שנת \[שנה\]:|\[שנה\]:|\[מספר\] חודשים \*|\[מספר\] חוד' \*)")
_HOLIDAY_ROW = ("[שנה]", "[שם החג]", "[תאריך]", "[יום]")


def _text(p) -> str:
    return "".join(t.text or "" for t in p.iter(q("t")))


def _mask(p) -> None:
    for pattern, new in _MASKS:
        text = _text(p)
        kept = [m.span() for m in _KEEP.finditer(text)]
        for m in reversed(list(pattern.finditer(text))):
            # a rule that rewrites a whole sentence is about the case even where it holds a legal number
            if new.startswith("[") and any(a < m.end() and m.start() < b for a, b in kept):
                continue
            replace_span(p, *m.span(), new)


def _empty_table(table) -> None:
    """The holidays table: its heading row and one row to fill."""
    rows = table.findall(q("tr"))
    for row in rows[2:]:
        table.remove(row)
    for cell, new in zip(rows[1].findall(q("tc")), _HOLIDAY_ROW):
        p = next(cell.iter(q("p")))
        replace_span(p, 0, len(_text(p)), new)


def _is_holidays(table) -> bool:
    first = table.find(q("tr"))
    return first is not None and [_text(c).strip() for c in first.findall(q("tc"))][:2] == ["שנה", "החג"]


def empty_template(content: bytes) -> bytes:
    """The Word file with every detail of the case replaced by a placeholder."""
    zin = zipfile.ZipFile(io.BytesIO(content))
    root, root_tag = _load(zin.read("word/document.xml").decode("utf-8"))
    for table in list(root.iter(q("tbl"))):
        if _is_holidays(table):
            _empty_table(table)
    parents = {child: parent for parent in root.iter() for child in parent}
    last = None
    for p in list(root.iter(q("p"))):
        if any(inner is not p for inner in p.iter(q("p"))):
            continue  # holds a text box: its own paragraphs come next
        _mask(p)
        repeated = _REPEATED.match(_text(p))
        if repeated and repeated.group(1) == last:
            parents[p].remove(p)
        last = repeated.group(1) if repeated else None
    highlight_placeholders(root)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item, _dump(root, root_tag) if item.filename == "word/document.xml" else zin.read(item.filename))
    return out.getvalue()
