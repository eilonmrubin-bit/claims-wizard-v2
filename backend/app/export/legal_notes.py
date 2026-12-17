"""Legal explanations and case-law references for the Excel appendix (user, 17.12.2026).

The claim never cites case law; these notes go under each right's table in collapsed rows that
can be opened and printed (layout.RightSheet.legal_notes). Each note is written only when the
rule it explains was applied in the case. Sources were checked in Nevo on 17.12.2026.
"""

from __future__ import annotations

PENSION_GENERAL = (
    "צו ההרחבה הכללי לביטוח פנסיוני מקיף במשק (נוסח משולב, 2011), סעיף 6(ה): עובד שלא היה מבוטח בביטוח "
    "פנסיוני בתחילת עבודתו זכאי להפרשות מתום 6 חודשי עבודה, ללא תשלום רטרואקטיבי; עובד שהיה מבוטח זכאי "
    "מהיום הראשון. הצו חל על עובד מגיל 21 (אישה מגיל 20). על המעסיק לברר ולתעד אם לעובד הייתה קופה קודמת "
    "(ע\"ע 25181-03-19, 4.3.2021). אותה תקופה חלה על רכיב הפיצויים שבהפרשות."
)
PENSION_FAVOURABLE = {
    "construction": "צו ההרחבה בענף הבנייה (2015), סעיף 24: כל עובד מבוטח מתחילת עבודתו, ללא תנאי גיל. "
                    "הוחל על עובד מתחת לגיל 21: סע\"ש (ב\"ש) 68394-12-24 (22.10.2026).",
    "cleaning": "צו ההרחבה בענף הניקיון (2014), סעיף 9(א): כל עובד יבוטח מתחילת עבודתו, ללא תנאי גיל. "
                "בר\"ע 43036-12-17 פוירמן; סע\"ש (ת\"א) 11259-02-19.",
    "agriculture": "צו ההרחבה בחקלאות (2001), סעיף 43: העובד מבוטח מתחילת עבודתו, מגיל 17; ב-6 החודשים "
                   "הראשונים בשיעור 6%. ד\"מ (חי') 16297-06-22 ג'ומעה (9.2.2023).",
    "gardening": "צו ההרחבה בחקלאות (2001), החל גם על גננות ונוי, סעיף 43: העובד מבוטח מתחילת עבודתו, ללא "
                 "תנאי גיל; ב-6 החודשים הראשונים בשיעור 6%. ד\"מ (חי') 16297-06-22 ג'ומעה (9.2.2023).",
    "garages": "צו ההרחבה בענף המוסכים (1995): ביטוח פנסיוני ללא תקופת המתנה וללא תנאי גיל; ב-6 החודשים "
               "הראשונים בשיעור 6%. סע\"ש (ב\"ש) 10302-08-24 (11.10.2026).",
    "metal": "צו ההרחבה בענף המתכת (2004): עובד = מי שמלאו לו 18; ההפרשות מתחילת העבודה, ב-6 החודשים "
             "הראשונים בשיעור 6%. אין פסיקה ענפית; לפי הגדרת העובד בצו.",
}
PENSION_PRINCIPLE = (
    "עקרון: הגבלת הגיל ותקופת ההמתנה שבצו הכללי חלות רק בתחולתו; צו ענפי מיטיב שאינו מתנה גיל או המתנה גובר."
)

SECTION_3 = (
    "חוק פיצויי פיטורים, סעיף 3: פיטורים סמוך לפני השלמת שנה מקימים חזקה שנועדו למנוע פיצויים. "
    "אין חלון זמן קבוע; עובד שפוטר אחרי 11 חודשים ומעלה נחשב כמי שהשלים שנה. "
    "ע\"ע 122/03 וקסמן (7.1.2007); ע\"ע 420/06 קוגן (6.5.2007, 9 חודשים ו-3 שבועות); "
    "עע\"מ 9241/09 שלג לבן (8.7.2010)."
)
NOTICE = (
    "הודעה מוקדמת: לפי חוק הודעה מוקדמת לפיטורים ולהתפטרות, לפי החודשים שעבד בפועל עד הפיטורים. "
    "תקופת ההודעה שלא ניתנה אינה מאריכה את תקופת העבודה, ואין להוסיף אותה לוותק לשום זכות "
    "(ע\"ע 122/03 וקסמן, דעת הרוב; סע\"ש (חי') 16774-05-17 סאוצ'נקוב, 18.7.2019; סע\"ש (ת\"א) 7210-08-18 טל, 24.2.2022)."
)
RECREATION_NEAR_YEAR = (
    "הבראה לשנה הראשונה: עובד שפוטר אחרי 11 חודשים ומעלה, כשהפיטורים מנעו את השלמת השנה, זכאי לדמי הבראה "
    "לשנה הראשונה (ע\"ע 122/03 וקסמן, 7.1.2007; ד\"מ (ת\"א) 8577-09-12 ריימונוב). יש פסיקה אזורית אחרת "
    "(ד\"מ (חי') 3347/06 טאהא), ולכן ההחלה היא לפי בחירה בתיק."
)
RECREATION_AGRI = (
    "צו ההרחבה בחקלאות (2001), סעיף 32(ד): עובד זמני (6 החודשים הראשונים) מקבל 3% משכרו במקום דמי הבראה; "
    "מהחודש השביעי הוא עובד קבוע וזכאי לדמי הבראה ללא שנת המתנה."
)
HOLIDAY_DAY_OFF = (
    "חג שחל ביום שבו העובד ממילא לא עובד לפי סידור עבודתו הקבוע אינו מזכה בדמי חג, כי העובד לא הפסיד יום עבודה "
    "(ע\"ע 38313-03-18 איל\"ן נ' מוחדינוב, 1.6.2020, בהמשך להלכת דיאמנט צעצועים). חריג: עובד במשמרות לא קבועות "
    "שעשויות ליפול בכל ימי השבוע זכאי גם כשלא שובץ בחג (שם; ע\"ע 33793-12-16 אביגל, 6.12.2020)."
)
VACATION_PARTIAL = (
    "חוק חופשה שנתית, סעיף 3(ב)-(ג): בשנה שבה הקשר נמשך כל השנה, 200 ימי עבודה מזכים בחופשה מלאה, ופחות מכך "
    "בחלק יחסי (ימי העבודה ÷ 200); בשנה שבה הקשר נמשך רק חלק ממנה, 240 ימים (÷ 240). חלק של יום אינו בא במניין."
)
VACATION_REDEMPTION = (
    "חוק חופשה שנתית, סעיף 13: פדיון חופשה שווה לדמי החופשה שהיו משתלמים אילו יצא העובד לחופשה ביום שבו "
    "חדל לעבוד. לכן כל ימי החופשה מחושבים לפי השכר היומי במועד סיום העבודה: בשכר חודשי, שכר החודש האחרון "
    "(סעיף 10(ב)(1)); בשכר יומי או שעתי, ממוצע שלושת החודשים האחרונים (סעיף 10(ב)(2))."
)


def notes_for(right: str, s: dict) -> list[str]:
    """The notes of one right's sheet, by what the calculation applied (ssot dict)."""
    rr = s.get("rights_results") or {}
    inp = s.get("input") or {}
    industry = inp.get("industry") or "general"
    fired = inp.get("termination_reason") == "fired"
    out: list[str] = []
    contributions = right == "pension" or (
        right == "severance" and inp.get("termination_reason") in ("resigned", "other_stop"))
    if contributions:
        if industry in PENSION_FAVOURABLE:
            out += [PENSION_FAVOURABLE[industry], PENSION_PRINCIPLE]
        else:
            out.append(PENSION_GENERAL)
    if right == "severance":
        sv = rr.get("severance") or {}
        if sv.get("section_3_presumption"):
            out.insert(0, SECTION_3)
        if fired:
            out.append(NOTICE)
    if right == "recreation":
        rc = rr.get("recreation") or {}
        if rc.get("near_year_presumption"):
            out.append(RECREATION_NEAR_YEAR)
        if rc.get("temp_pay_months") or industry in ("agriculture", "gardening"):
            out.append(RECREATION_AGRI)
    if right == "holidays":
        h = rr.get("holidays") or {}
        if any(hd.get("exclude_reason") == "חג שחל ביום שאינו יום עבודה לפי הדפוס"
               for y in h.get("per_year") or [] for hd in y.get("holidays") or []):
            out.append(HOLIDAY_DAY_OFF)
    if right == "vacation":
        v = rr.get("vacation") or {}
        if any(y.get("partial_fraction") is not None for y in v.get("years") or []):
            out.append(VACATION_PARTIAL)
        out.append(VACATION_REDEMPTION)
        if fired:
            out.append(NOTICE)
    return out
