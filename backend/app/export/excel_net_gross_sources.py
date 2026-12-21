"""The "מקורות לגילום" sheet: right after "גילום נטו לברוטו" (user, 20.12.2026).

For every tax year of the gross-up, the values the calculation used and a copy of the official
pages they come from: the Tax Authority's annual deductions booklet (tax brackets, credit point)
and the National Insurance employers' circular / letter (reduced-rate threshold, rates).
The page images are in data/official_sources (index.csv: year, kind, file, title, url, page).
"""

from __future__ import annotations

import csv
from pathlib import Path

from openpyxl.drawing.image import Image as XlImage
from openpyxl.worksheet.pagebreak import Break

from .layout import A_RIGHT, F_BOLD, F_BODY, F_LINK, F_NOTE, F_TITLE, Ctx, setup_print
from .net_gross import pct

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
    intro = ("לכל שנת מס שבתחשיב: הערכים ששימשו בגיליון \"גילום נטו לברוטו\", והעתק העמודים הרלוונטיים "
             "מהפרסומים הרשמיים של רשות המסים ושל המוסד לביטוח לאומי, עם הקישור למסמך המלא.")
    _text(ws, r, intro, F_NOTE, 34)
    r += 2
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
            try:
                img = XlImage(str(DATA / doc["file"]))
            except (ImportError, OSError):  # no Pillow / missing file: the link stays, the copy is skipped
                r += 1
                continue
            scale = IMG_WIDTH / img.width
            img.width, img.height = IMG_WIDTH, int(img.height * scale)
            ws.add_image(img, f"A{r}")
            r += img.height // ROW_PX + 2
    ws.print_area = f"A1:H{r}"
    setup_print(ws, False, ctx, SHEET, ctx.prefix)
