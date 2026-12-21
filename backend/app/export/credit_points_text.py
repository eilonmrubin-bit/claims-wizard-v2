"""Credit points in the gross-up appendix, worded per case (user, 21.12.2026).

Item vi of the assumptions says which points were counted and why: the worker type (resident,
legal foreign worker in care / in another sector, Palestinian area resident, no permit) with the
regulation that gives the points. The same type picks the provisions copied verbatim into the
"מקורות לגילום" tab (data/official_sources/legislation.json).
"""

from __future__ import annotations

from .claim_periods import num

ORD = "לפקודת מס הכנסה"
FW_REGS = "לתקנות מס הכנסה (זיכויים לעובד זר), התשע\"ה-2014"
AREA_ORDER = "לצו מס הכנסה (זיכויים לתושבי האזור), התשנ\"ה-1995"
PRO_RATA = "נקודות הזיכוי הובאו בחשבון בכל חודש עבודה בחלק השנים-עשר (תקנה 3(ג) לתקנות)"


def _status(personal: dict, residency: str) -> str:
    """The worker type of the case; a number entered by hand → "manual"."""
    if personal.get("worker_status"):
        return personal["worker_status"]
    return "palestinian" if residency == "area" else "manual"


def _points(rows) -> str:
    pts = {r.credit_points for r in rows}
    if len(pts) > 1:
        by_year = {}
        for r in rows:
            by_year.setdefault(r.tax_year, r.credit_points)
        return "; ".join(f"בשנת {y} – {num(p)}" for y, p in sorted(by_year.items()))
    p = pts.pop()
    return num(p) if p > 0 else "ללא"


def credit_points_item(rows, personal: dict, female: bool) -> str:
    """Item vi: the points and their legal basis, by the plaintiff's worker type."""
    residency = rows[0].residency
    status = _status(personal, residency)
    pts = _points(rows)
    woman = " ו-½ נקודה לתובעת לפי סעיף 36א " + ORD if female else ""
    who = "התובעת" if female else "התובע"
    if status == "resident":
        return (f"נקודות זיכוי – {pts}: שתי נקודות לפי סעיף 34 {ORD}, ¼ נקודה לפי סעיף 36 {ORD}{woman} "
                "(ללא נקודות זיכוי בעד ילדים או בעד נסיבות אישיות אחרות);")
    if status == "foreign_care":
        return (f"נקודות זיכוי – {pts}: {who} עובד{'ת' if female else ''} זר{'ה' if female else ''} חוקי{'ת' if female else ''} "
                f"בתחום הסיעוד, ולכן הובאו בחשבון נקודות הזיכוי לפי סעיפים 34, 36 ו-36א {ORD}, כאמור בתקנה 3(א) "
                f"{FW_REGS}. {PRO_RATA};")
    if status == "foreign_other":
        extra = (f", ½ נקודה לפי סעיף 36א {ORD} (תקנה 3(ב) לתקנות)" if female else "")
        early = ""
        if any(r.tax_year < 2018 for r in rows):
            early = (" בשנות המס 2015–2017 הובאו בחשבון הנקודות לפי נוסח התקנות שחל באותן שנים (בשנת 2017 – "
                     "חצי נקודה לפי הוראת השעה שבתקנה 3 לתקנות התיקון, התשע\"ז-2017).")
        return (f"נקודות זיכוי – {pts}: {who} עובד{'ת' if female else ''} זר{'ה' if female else ''} חוקי{'ת' if female else ''} "
                f"כהגדרתו בתקנה 2 {FW_REGS} (בעל{'ת' if female else ''} אשרה ורישיון מסוג ב/1), שאינ{'ה' if female else 'ו'} "
                f"מועסק{'ת' if female else ''} בתחום הסיעוד, ולכן הובאה בחשבון נקודת זיכוי אחת לפי סעיף 34 {ORD} "
                f"(תקנה 3(א1) לתקנות){extra}.{early} {PRO_RATA};")
    if status == "palestinian":
        return (f"נקודות זיכוי – {pts}: {who} תושב{'ת' if female else ''} האזור שאינ{'ה' if female else 'ו'} "
                f"אזרח{'ית' if female else ''} ישראלי{'ת' if female else ''}, ולכן הובאו בחשבון נקודות הזיכוי לפי סעיפים "
                f"34 ו-36 {ORD}{woman}, כאילו הי{'תה' if female else 'ה'} תושב{'ת' if female else ''} ישראל, כאמור בסעיף 1 {AREA_ORDER};")
    if status == "no_permit":
        return (f"נקודות זיכוי – ללא: {who} הועסק{'ה' if female else ''} ללא היתר, ולכן לא הובאו בחשבון נקודות "
                f"זיכוי. עובד זר שאין בידו היתר אינו \"עובד זר חוקי\" כהגדרתו בתקנה 2 {FW_REGS}, ולפי תקנה 3(ד) "
                "לתקנות, הוראות הפקודה בעניין זיכויים אינן חלות על הכנסתו;")
    # a number entered by hand
    if pts == "ללא" and residency != "resident":
        return (f"נקודות זיכוי – ללא: {who} עובד{'ת' if female else ''} זר{'ה' if female else ''}, ולפי תקנה 3(ד) "
                f"{FW_REGS} הוראות הפקודה בעניין נקודות זיכוי אינן חלות על הכנסתו, למעט האמור בתקנות;")
    return f"נקודות זיכוי – {pts} (לפי סעיפים 34, 36 ו-36א {ORD});"


def credit_points_source(personal: dict, residency: str) -> str:
    """The numbered legal note of the credit points, by the worker type."""
    status = _status(personal, residency)
    base = "סעיפים 34, 36 ו-36א לפקודת מס הכנסה"
    if status in ("foreign_care", "foreign_other", "no_permit") or (status == "manual" and residency != "resident"):
        return (base + "; סעיף 48א לפקודה; תקנות 2 ו-3 לתקנות מס הכנסה (זיכויים לעובד זר), התשע\"ה-2014 "
                "(נוסחן המלא בלשונית \"מקורות לגילום\")")
    if status == "palestinian":
        return (base + "; סעיף 1 לצו מס הכנסה (זיכויים לתושבי האזור), התשנ\"ה-1995 (נוסחו המלא בלשונית "
                "\"מקורות לגילום\")")
    return base + " (נוסחם המלא בלשונית \"מקורות לגילום\")"


def credit_acts(personal: dict, residency: str) -> list[str]:
    """The provisions on credit points to copy into the sources tab (keys of legislation.json)."""
    status = _status(personal, residency)
    if status in ("foreign_care", "foreign_other", "no_permit") or (status == "manual" and residency != "resident"):
        return ["ordinance_credits", "ordinance_48a", "fw_regs"]
    if status == "palestinian":
        return ["ordinance_credits", "area_order"]
    return ["ordinance_credits"]
