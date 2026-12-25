"""The "מקורות לגילום" sheet: after "גילום נטו לברוטו" (user, 20.12.2026) and "תחשיב שכר" (22.12.2026).

The case's normative sources, numbered for the affidavits (user, 21.12.2026): a list first, then
every source under its number (1א, 1ב...: a number per group, letters by publication date) with its
verbatim text and copies of the official pages. Between them, the values each tax year used, each
with the numbers of the sources it comes from. The list itself: normative_sources.py.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl.drawing.image import Image as XlImage
from openpyxl.styles import Alignment
from openpyxl.worksheet.pagebreak import Break

from .claim_grammar import feminine_text
from .layout import A_RIGHT, F_BOLD, F_BODY, F_LINK, F_NOTE, F_TITLE, Ctx, setup_print
from .net_gross import pct
from .normative_sources import Doc, claim_years, group_number, group_title, year_refs

SHEET = "מקורות לגילום"
DATA = Path(__file__).parent.parent.parent / "data" / "official_sources"
IMG_WIDTH = 640  # px on the sheet; A4 portrait at fit-width
ROW_PX = 20      # the default row height (15pt)

STATUS = {"resident": "תושב ישראל", "area": "תושב שטחים המועסק באזור", "non_resident": "תושב זר"}



# Why claimed rights are not in the gross-up base (user, 20.12.2026: keep the calc as it is and
# explain it here with the rulings found in Nevo the same day)
BASE_TITLE = "בסיס הגילום – הבהרה"
BASE_TEXT = (
    "הגילום חושב על שכר הנטו ששולם לתובע בפועל בכל חודש{paid}. "
    "הזכויות הנתבעות בתביעה זו{claimed}, אינן נכללות בבסיס הגילום. הן נתבעות "
    "בערכי ברוטו, והמס בגינן ינוכה במקור במועד תשלומן. ראו:"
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

# Why no accountant's opinion is attached (user, 24.12.2026). Nevo, same day: no National Labour Court
# ruling says so in terms, so only what these two rulings really held is written here
PROOF_TITLE = "הוכחת הגילום"
PROOF_TEXT = (
    "הגילום הוא תחשיב אריתמטי, הנערך על בסיס נתוני התובע ושיעורי הניכוי הרשמיים שפורסמו לכל שנת מס, ואינו חוות "
    "דעת מומחה. התחשיב המלא מפורט בגיליון \"גילום נטו לברוטו\", ומקורות הנתונים מצורפים בגיליון זה, כך שניתן "
    "לבדוק כל שלב בו. ראו:"
)
PROOF_RULINGS = (
    "סע\"ש (ת\"א) 22133-09-23 WOLDEGERGIS נ' באסיק אדריכלות ובנייה בע\"מ (15.6.2026), פסקה 46: בית הדין קיבל את "
    "תחשיב התובע, שגילם את שכר הנטו לשכר ברוטו, בהיעדר תחשיב נגדי מטעם הנתבעים.",
    "סע\"ש (ת\"א) 9105-07-23 מחאמיד נ' ג.מ. גרנוליט בע\"מ (14.7.2026), פסקה 20: תחשיב זכויות המוגש מטעם התובעים "
    "אינו חוות דעת מומחה הטעונה עמידה בדרישות פקודת הראיות, אלא סיכום חישובי של טענותיהם.",
)

LIST_TITLE = "רשימת המקורות הנורמטיביים"
LIST_INTRO = ("המקורות ממוספרים לפי קבוצות: לכל קבוצת מקורות מספר משלה, ובתוך כל קבוצה מסומנים המסמכים "
              "באותיות לפי סדר פרסומם, מהמוקדם למאוחר. מוצגים רק המקורות של שנות תקופת התביעה. לצד כל הוראת "
              "חיקוק מובא נוסחה המלא כלשונו, ולצד כל מסמך – העתק העמודים הרלוונטיים מהפרסום הרשמי והקישור אליו.")
LINE_CHARS = 100  # David 12 across A:H


def _lines_height(text: str) -> int:
    return 16 * max(1, -(-len(text) // LINE_CHARS)) + 4


def _text(ws, r: int, text: str, font=F_BODY, height: int | None = None) -> None:
    ws.merge_cells(f"A{r}:H{r}")
    c = ws.cell(r, 1, text)
    c.font = font
    c.alignment = A_RIGHT
    if height:
        ws.row_dimensions[r].height = height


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


def _doc(ws, r: int, doc: Doc) -> int:
    """One source under its number: title, publication, the verbatim provisions, the page copies."""
    ws.row_breaks.append(Break(id=r - 1))
    head = f"מקור {doc.no} – {doc.title}"
    _text(ws, r, head, F_BOLD, _lines_height(head))
    r += 1
    if doc.source:
        _text(ws, r, "מקור הנוסח: " + doc.source + ".", F_NOTE, _lines_height(doc.source))
        r += 1
    if doc.years and not doc.items:
        _text(ws, r, "שנות המס שבתחשיב שעבורן שימש המסמך: " + ", ".join(map(str, doc.years)) + ".", F_NOTE)
        r += 1
    for ind, label, title, text in doc.items:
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
    for k, page in enumerate(doc.pages):
        if k or doc.items:
            ws.row_breaks.append(Break(id=r - 1))
        _text(ws, r, f"{page['caption']} (עמוד {page['page']} בקובץ)", F_NOTE, _lines_height(page["caption"]))
        r += 1
        c = ws.cell(r, 1, "קישור למסמך המלא")
        c.hyperlink = page["url"]
        c.font = F_LINK
        r += 1
        r = _image(ws, r, page["file"])
    return r + 1


def _year_values(rows) -> list[tuple[int, dict]]:
    """The tax and NI values of every year of the claim: from the year's own row, else (a row that ran
    on into the year with the same gross) from the tables for the year's first month in that row."""
    from datetime import date
    from ..modules.net_to_gross import ni_rates, tax_year
    out = []
    for y in claim_years(rows):
        # a year in which the worker turned 18 has rows of both kinds: the rates come from an adult row
        of_year = [x for x in rows if x.tax_year == y or any(m[0] == y for m in x.months)]
        minors, adults = [x for x in of_year if x.ni_minor], [x for x in of_year if not x.ni_minor]
        flags = {"minor": bool(minors), "adult": bool(adults)}
        rows_y = adults or minors
        row = next((x for x in rows_y if x.tax_year == y), None)
        if row is not None:
            out.append((y, {"brackets": [(b["low"], b["high"], b["rate"]) for b in row.brackets],
                            "point": row.credit_point_value, "threshold": row.ni_threshold,
                            "ni": (row.ni_reduced_rate, row.ni_full_rate),
                            "health": (row.health_reduced_rate, row.health_full_rate), "residency": row.residency, **flags}))
            continue
        row = next(x for x in rows_y if any(m[0] == y for m in x.months))
        month = min(m for m in row.months if m[0] == y)
        ty, ni = tax_year(y), ni_rates(date(month[0], month[1], 1))
        brackets, low = [], 0.0
        for ceiling, rate in ty.brackets:  # up to the bracket of the row's annual income
            hi = None if ceiling is None else float(ceiling)
            brackets.append((low, hi, float(rate)))
            if hi is None or hi >= row.annual_income:
                break
            low = hi
        ni_r, ni_f, h_r, h_f = ni.rates(row.residency, row.ni_minor)
        out.append((y, {"brackets": brackets, "point": float(ty.credit_point), "threshold": float(ni.threshold),
                        "ni": (float(ni_r), float(ni_f)), "health": (float(h_r), float(h_f)),
                        "residency": row.residency, **flags}))
    return out


def _refs(nos: list[str]) -> str:
    return f" (מקור {', '.join(nos)})" if nos else ""


SHEET_GENERAL = "מקורות נורמטיביים"  # a case with sources but no gross-up (אש"ל only)


def base_text(ot: tuple[bool, bool]) -> str:
    """By what was paid for the overtime hours, as item ii of the gross-up sheet (base_item):
    ot = (the base was paid in some of them, some were not paid at all)."""
    premium, full = ot
    paid = ("" if not premium else ", לרבות שכר הבסיס ששולם בעד " + ("חלק משעות" if full else "שעות") + " העבודה הנוספות")
    claimed = {(True, False): ", לרבות תוספת השכר בגין העבודה בשעות העבודה הנוספות",
               (False, True): ", לרבות הגמול המלא בעד השעות הנוספות שלא שולם בעדן כל שכר",
               (True, True): ", לרבות תוספת השכר והגמול המלא בעד השעות הנוספות"}.get((premium, full), "")
    return BASE_TEXT.format(paid=paid, claimed=claimed).replace(", אינן" if not claimed else "\0", " אינן")


def build_sources_sheet(wb, ctx: Ctx, rows, docs: list[Doc], ot: tuple[bool, bool] = (False, False)) -> None:
    name = SHEET if rows else SHEET_GENERAL
    ws = wb.create_sheet(name)
    ctx.sources_sheet = name
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    for col in "ABCDEFGH":
        ws.column_dimensions[col].width = 13
    r = 1
    only_gross = all(d.group in ("income_tax", "social_security") for d in docs)
    _text(ws, r, "המקורות הנורמטיביים לגילום" if rows and only_gross else "המקורות הנורמטיביים", F_TITLE, 27)
    r += 1
    _text(ws, r, LIST_INTRO, F_NOTE, _lines_height(LIST_INTRO))
    r += 2
    # the list: one line a source, grouped (for the affidavits' annex list)
    _text(ws, r, LIST_TITLE, F_BOLD, 22)
    r += 1
    group = None
    for d in docs:
        if d.group != group:
            group = d.group
            _text(ws, r, f"{group_number(docs, group)}.  {group_title(docs, group)}", F_BOLD)
            r += 1
        line = f"{d.no}  {d.title}"
        _text(ws, r, line, F_BODY, _lines_height(line))
        ws.cell(r, 1).alignment = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2,
                                              indent=2)
        r += 1
    r += 1
    # the values of each tax year, with the numbers of their sources
    if rows:
        _text(ws, r, "הערכים ששימשו בתחשיב, לפי שנת מס", F_BOLD, 22)
        r += 1
    for y, v in _year_values(rows):
        _text(ws, r, f"שנת המס {y}", F_BOLD)
        r += 1
        tax = _refs(year_refs(docs, y, "income_tax"))
        ni = _refs(year_refs(docs, y, "social_security"))
        top = [f"{lo:,.0f}–{hi:,.0f} ₪: {rate * 100:g}%" if hi is not None else f"מעל {lo:,.0f} ₪: {rate * 100:g}%"
               for lo, hi, rate in v["brackets"]]
        values = [
            "מדרגות המס (לשנה) שבהן נמצאת ההכנסה: " + "; ".join(top) + tax + ".",
            f"שווי נקודת זיכוי: {v['point']:,.0f} ₪ לחודש{tax}.",
        ]
        if v["minor"]:
            values.append(f"דמי ביטוח לאומי ודמי ביטוח בריאות, בחודשים שבהם טרם מלאו לתובע 18 שנים: אין ניכוי משכר העובד{ni}.")
        if v["adult"]:
            values.extend([
                f"תקרת ההכנסה המופחתת בביטוח לאומי: {v['threshold']:,.0f} ₪ לחודש{ni}.",
                f"דמי ביטוח לאומי (חלק העובד, {STATUS.get(v['residency'], 'תושב זר')}): "
                f"{pct(v['ni'][0])} עד התקרה, {pct(v['ni'][1])} מעליה{ni}.",
            ])
        if v["residency"] == "resident" and v["adult"]:
            values.append(f"דמי ביטוח בריאות: {pct(v['health'][0])} עד התקרה, {pct(v['health'][1])} מעליה{ni}.")
        if not tax:
            values.append(f"לשנת המס {y} לא צורף לוח ניכויים של רשות המסים; הערכים שלעיל הם הערכים שפורסמו "
                          "לשנה זו.")
        for line in values:
            line = feminine_text(line) if ctx.female else line
            _text(ws, r, "•  " + line, F_BODY, _lines_height(line))
            r += 1
    r += 1
    if rows:
        for title, text, rulings in ((BASE_TITLE, base_text(ot), BASE_RULINGS), (PROOF_TITLE, PROOF_TEXT, PROOF_RULINGS)):
            _text(ws, r, title, F_BOLD, 22)
            r += 1
            text = feminine_text(text) if ctx.female else text  # our own words; the rulings below are verbatim
            _text(ws, r, text, F_BODY, _lines_height(text))
            r += 1
            for ruling in rulings:
                _text(ws, r, "•  " + ruling, F_BODY, _lines_height(ruling))
                r += 1
            r += 1
    # every source under its number
    group = None
    for d in docs:
        if d.group != group:
            group = d.group
            ws.row_breaks.append(Break(id=r - 1))
            _text(ws, r, f"מקור {group_number(docs, group)} – {group_title(docs, group)}", F_TITLE, 24)
            r += 2
        r = _doc(ws, r, d)
    ws.print_area = f"A1:H{r}"
    setup_print(ws, False, ctx, name, ctx.prefix)
