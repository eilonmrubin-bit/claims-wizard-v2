"""The "מקורות לגילום" sheet: right after "גילום נטו לברוטו" (user, 20.12.2026).

For every tax year of the gross-up, the values the calculation used and a copy of the official
pages they come from: the Tax Authority's annual deductions booklet (tax brackets, credit point)
and the National Insurance employers' circular / letter (reduced-rate threshold, rates).
The page images are in data/official_sources (index.csv: year, kind, file, title, url, page).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from openpyxl.drawing.image import Image as XlImage
from openpyxl.styles import Alignment
from openpyxl.worksheet.pagebreak import Break

from .layout import A_RIGHT, F_BOLD, F_BODY, F_LINK, F_NOTE, F_TITLE, Ctx, setup_print
from .net_gross import pct
from .credit_points_text import credit_acts

SHEET = "מקורות לגילום"
DATA = Path(__file__).parent.parent.parent / "data" / "official_sources"
IMG_WIDTH = 640  # px on the sheet; A4 portrait at fit-width
ROW_PX = 20      # the default row height (15pt)

STATUS = {"resident": "תושב ישראל", "area": "תושב שטחים המועסק באזור", "non_resident": "תושב זר"}

KIND_TITLES = {
    "tax_brackets": "מדרגות מס הכנסה",
    "tax_credit": "שווי נקודת זיכוי",
    "ni_rates": "תקרת ההכנסה המופחתת בביטוח לאומי",
    "ni_foreign": "שיעורי דמי ביטוח לתושב זר (תושב חוץ)",
    "ni_area": "שיעורי דמי ביטוח לתושב שטחים המועסק באזור (ביישובים או באתרים צבאיים)",
    "ni_resident": "שיעורי דמי ביטוח לאומי ודמי ביטוח בריאות לעובד שכיר תושב ישראל",
}


# Why claimed rights are not in the gross-up base (user, 20.12.2026: keep the calc as it is and
# explain it here with the rulings found in Nevo the same day)
BASE_TITLE = "בסיס הגילום – הבהרה"
BASE_TEXT = (
    "הגילום חושב על שכר הנטו ששולם לתובע בפועל בכל חודש, לרבות שכר הבסיס ששולם בעד שעות העבודה הנוספות. "
    "הזכויות הנתבעות בתביעה זו, לרבות תוספת השכר בגין העבודה בשעות העבודה הנוספות, אינן נכללות בבסיס הגילום. הן נתבעות "
    "בערכי ברוטו, והמס בגינן ינוכה במקור במועד תשלומן. לא נמצאה פסיקה המורה לצרף סכומים נתבעים להכנסה "
    "לצורך גילום שכר הנטו ששולם. ראו:"
)
BASE_RULINGS = (
    "ע\"ע (ארצי) 3393-02-17 יונתן גב נ' ג.מ. מעיין אלפיים (07) בע\"מ (24.6.2018): דרך המלך היא לפסוק את "
    "הזכויות בערכי ברוטו; הסכמה על שכר נטו אינה חלה בהכרח על כל רכיבי התביעה.",
    "סע\"ש (ת\"א) 20040-03-17 הקודחים שבת (29.1.2021): המס על סכום שנפסק מנוכה במקור במועד התשלום.",
    "ע\"ע (ארצי) 20793-10-23 גידולי חוות מרים (2025): הבחנה בין מה ששולם בפועל, שבו מתחשבים בערכי ברוטו, "
    "לבין זכויות שנפסקו ולא שולמו.",
    "סע\"ש (ת\"א) 46143-08-21 מואס (4.5.2025): גמול שעות נוספות חושב בברוטו בנפרד, ולא נוסף לשכר הנטו "
    "לצורך הגילום.",
)


# The statutes themselves, verbatim (user, 21.12.2026: "לצרפם כלשונם"): the consolidated text and copies of
# the official publications (Reshumot, the NI law as published by the NI Institute)
LAW_TITLE = "הוראות החיקוק"
LAW_INTRO = ("להלן נוסחן המלא של הוראות החיקוק שעליהן מבוסס הגילום: נקודות הזיכוי של התובע, מדרגות המס, דמי "
             "ביטוח לאומי ודמי ביטוח בריאות. הנוסח המשולב מובא כלשונו, ולצדו העתק הפרסום הרשמי.")
LINE_CHARS = 100  # David 12 across A:H


def _legislation() -> dict:
    with open(DATA / "legislation.json", encoding="utf-8") as f:
        return json.load(f)


def _lines_height(text: str) -> int:
    return 16 * max(1, -(-len(text) // LINE_CHARS)) + 4


def _image(ws, r: int, file: str) -> int:
    """A page copy at A{r}; returns the next free row (the same row when the image is missing)."""
    try:
        img = XlImage(str(DATA / file))
    except (ImportError, OSError):  # no Pillow / missing file: the link stays, the copy is skipped
        return r
    scale = IMG_WIDTH / img.width
    img.width, img.height = IMG_WIDTH, int(img.height * scale)
    ws.add_image(img, f"A{r}")
    return r + img.height // ROW_PX + 2


def _act(ws, r: int, act: dict) -> int:
    """One statute: its title and source, the verbatim provisions, then the official page copies."""
    _text(ws, r, act["title"], F_BOLD, _lines_height(act["title"]))
    r += 1
    _text(ws, r, "מקור הנוסח: " + act["source"] + ".", F_NOTE, _lines_height(act["source"]))
    r += 1
    for ind, label, title, text in act["items"]:
        if title:  # the marginal title above its section, as in the official text
            main = label.split()[0] if label else ""
            _text(ws, r, f"{main} {title}".strip(), F_BOLD)
            r += 1
            label = label[len(main):].strip()
        if label.isdigit():  # the database numbers definitions; the official text does not
            label = ""
        line = f"{label}  {text}".strip()
        _text(ws, r, line, F_BODY, _lines_height(line))
        ws.cell(r, 1).alignment = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2,
                                              indent=max(0, ind - 1) * 2)
        r += 1
    for page in act["images"]:
        ws.row_breaks.append(Break(id=r - 1))
        _text(ws, r, f"{page['caption']} (עמוד {page['page']} בקובץ)", F_BOLD, _lines_height(page["caption"]))
        r += 1
        c = ws.cell(r, 1, "קישור למסמך המלא")
        c.hyperlink = page["url"]
        c.font = F_LINK
        r += 1
        r = _image(ws, r, page["file"])
    return r + 1


def _law_keys(ctx: Ctx, rows) -> list[str]:
    """The statutes of this case: its credit points (by the worker type), the tax rates, NI and health."""
    personal = ((ctx.s.get("input") or {}).get("personal_details") or {})
    residency = rows[0].residency if rows else "resident"
    keys = credit_acts(personal, residency) + ["ordinance_rates", "ni_law"]
    if any(r.tax_year >= 2025 for r in rows):
        keys.append("ni_temp_2025")
    if residency == "resident":
        keys.append("health_law")
    return keys


def _index() -> dict[tuple[int, str], dict]:
    with open(DATA / "index.csv", encoding="utf-8") as f:
        return {(int(r["year"]), r["kind"]): r for r in csv.DictReader(f)}


def _text(ws, r: int, text: str, font=F_BODY, height: int | None = None) -> None:
    ws.merge_cells(f"A{r}:H{r}")
    c = ws.cell(r, 1, text)
    c.font = font
    c.alignment = A_RIGHT
    if height:
        ws.row_dimensions[r].height = height


def _nearest(idx, year: int, kind: str):
    """The document of the year, or of the nearest year that has one (the rates did not change)."""
    years = sorted({y for y, k in idx if k == kind}, key=lambda y: (abs(y - year), -y))
    return (years[0], idx[(years[0], kind)]) if years else (None, None)


def build_sources_sheet(wb, ctx: Ctx, rows) -> None:
    idx = _index()
    ws = wb.create_sheet(SHEET)
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    for col in "ABCDEFGH":
        ws.column_dimensions[col].width = 13
    r = 1
    _text(ws, r, "מקורות הנתונים לגילום", F_TITLE, 27)
    r += 1
    intro = ("בלשונית זו: נוסח הוראות החיקוק שעליהן מבוסס הגילום, ולכל שנת מס שבתחשיב – הערכים ששימשו בגיליון "
             "\"גילום נטו לברוטו\" והעתק העמודים הרלוונטיים מהפרסומים הרשמיים של רשות המסים ושל המוסד לביטוח "
             "לאומי, עם הקישור למסמך המלא.")
    _text(ws, r, intro, F_NOTE, 34)
    r += 2
    _text(ws, r, LAW_TITLE, F_TITLE, 24)
    r += 1
    _text(ws, r, LAW_INTRO, F_BODY, _lines_height(LAW_INTRO))
    r += 2
    laws = _legislation()
    for key in _law_keys(ctx, rows):
        r = _act(ws, r, laws[key])
    ws.row_breaks.append(Break(id=r - 1))
    _text(ws, r, BASE_TITLE, F_BOLD, 22)
    r += 1
    _text(ws, r, BASE_TEXT, F_BODY, 68)
    r += 1
    for ruling in BASE_RULINGS:
        _text(ws, r, "•  " + ruling, F_BODY, 34)
        r += 1
    r += 1
    by_year = {}
    for row in rows:
        by_year.setdefault(row.tax_year, row)
    for y, row in sorted(by_year.items()):
        _text(ws, r, f"שנת המס {y}", F_BOLD, 22)
        r += 1
        top = [f"{b['low']:,.0f}–{b['high']:,.0f} ₪: {b['rate'] * 100:g}%" if b["high"] is not None
               else f"מעל {b['low']:,.0f} ₪: {b['rate'] * 100:g}%" for b in row.brackets]
        values = [
            "מדרגות המס (לשנה) שבהן נמצאת ההכנסה: " + "; ".join(top) + ".",
            f"שווי נקודת זיכוי: {row.credit_point_value:,.0f} ₪ לחודש.",
            f"תקרת ההכנסה המופחתת בביטוח לאומי: {row.ni_threshold:,.0f} ₪ לחודש.",
            f"דמי ביטוח לאומי (חלק העובד, {STATUS.get(row.residency, 'תושב זר')}): "
            f"{pct(row.ni_reduced_rate)} עד התקרה, {pct(row.ni_full_rate)} מעליה.",
        ]
        if row.residency == "resident":
            values.append(f"דמי ביטוח בריאות: {pct(row.health_reduced_rate)} עד התקרה, "
                          f"{pct(row.health_full_rate)} מעליה.")
        for v in values:
            _text(ws, r, "•  " + v, F_BODY)
            r += 1
        kinds = ["tax_brackets", "tax_credit", "ni_rates",
                 {"resident": "ni_resident", "area": "ni_area"}.get(row.residency, "ni_foreign")]
        for kind in kinds:
            doc_year, doc = _nearest(idx, y, kind)
            if kind.startswith("tax") and doc_year != y:
                _text(ws, r, f"{KIND_TITLES[kind]}: החוברת השנתית של רשות המסים לשנת {y} אינה מפורסמת באתר "
                             f"gov.il. הערכים שלעיל הם הערכים שפורסמו לשנה זו.", F_NOTE, 34)
                r += 1
                continue
            if doc is None:
                continue
            ws.row_breaks.append(Break(id=r - 1))
            note = "" if doc_year == y else f" (לשנת {y} לא פורסם חוזר; השיעורים לא השתנו, ולכן מוצג המסמך של {doc_year})"
            _text(ws, r, f"{KIND_TITLES[kind]} – {doc['title']}, עמוד {doc['page']}{note}", F_BOLD, 34)
            r += 1
            c = ws.cell(r, 1, "קישור למסמך המלא")
            c.hyperlink = doc["url"]
            c.font = F_LINK
            r += 1
            r = _image(ws, r, doc["file"]) if (DATA / doc["file"]).exists() else r + 1
    ws.print_area = f"A1:H{r}"
    setup_print(ws, False, ctx, SHEET, ctx.prefix)
