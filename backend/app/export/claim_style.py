"""The last pass over the text of the claim and the affidavit: spelling, agreement and set phrases.

The sentences that come from the Word template are corrected here and not in the .docx, because the
builders find their paragraphs by the template's text. Text only: the runs keep their formatting.
Runs before the gender pass (claim_grammar.py), so every rule is written for a masculine plaintiff
and a feminine defendant, as in the template; the affidavit runs it on its first-person sentences.

No rule here touches a number, except how a month is written (05/2023 -> 05.2023).
"""

from __future__ import annotations

Fixes = tuple[tuple[str, str], ...]

_NUM_START = r"(?<![\d.,])"  # the whole number, not the end of "12.1 ..."

# user approved all of these, 12-21.12.2026
_APPROVED: Fixes = (
    (r"משרה מלא(?!ה)", "משרה מלאה"),
    (r"לשנים, 2010", "לשנים 2010"),
    (r"17א ב'\)", "17א(ב)"),
    (r"26 ?א'? ?\(?\(ב\) ?\((\d)\)", r"26א(ב)(\1)"),
    (r"יכול שיעמדו על", "יכולים לעמוד על"),
    (r"לא הפרישה או שילמה הנתבעת", "לא הפרישה ולא שילמה"),
    (r"(נטו של [\d,.]+ ₪) נטו", r"\1"),
    (r"ביצע התובע ([\d,]+) יום(?= |\.|$)", r"ביצע התובע \1 ימי עבודה"),
    (r"החל מ- (?=[א-ת])", "החל מחודש "),
    (r"בשרות", "בשירות"),
    (r"במשך 1 חודשים", "במשך חודש אחד"),
    # one year in words (user, 21.12.2026: "שנה אחת")
    (_NUM_START + r"1 שנים", "שנה אחת"),
    (_NUM_START + r"1 שנות עבודתו", "שנת עבודתו"),
    (r"(\d) ?ש[\"״]ח", r"\1 ₪"),  # the ₪ sign, not the letters (user, 15.12.2026)
)

# the review of every sentence, 23.12.2026
_SPELLING: Fixes = (
    (r"פיטורין", "פיטורים"),
    # "דוגמא" with an alef, everywhere (user, 24.12.2026); the quoted section 5(ב) stays as the law writes it
    (r"(?<!להלן – פיצויים )לדוגמה(?! כאמור בפסקה)", "לדוגמא"),
    (r"חוייבה", "חויבה"),
    (r"ענף הבניה", "ענף הבנייה"),
    (r"בצרוף", "בצירוף"),
    (r"לחילופי(?=ן| )", "לחלופי"),
    (r"חילופין", "חלופין"),
    (r"בותק ענפי", "בוותק ענפי"),
    (r"חד צדדית", "חד-צדדית"),
    (r"חוק ההודעה לעובד", "חוק הודעה לעובד"),
    # "ל- 6%", "ו- 59.52 ₪": the hyphen belongs to the letter
    (r"(?<![א-ת])([ולבמכש])- (?=[\d\[])", r"\1-"),
    (r"(?<![\d./])(0[1-9]|1[0-2])/(\d{4})(?!\d)", r"\1.\2"),
)

_NUMBERS: Fixes = (
    (_NUM_START + r"1 ימים", "יום אחד"),
    (_NUM_START + r"1 יום(?= \*)", "יום אחד"),
    (r"כ-1 חודשים", "כחודש"),
    (_NUM_START + r"1 חודשים", "חודש אחד"),
    (_NUM_START + r"1 שעות נוספות (ש(?:לא )?[א-ת]+) בעדן", r"שעה נוספת אחת \1 בעדה"),
    (_NUM_START + r"1 שעות נוספות", "שעה נוספת אחת"),
    (_NUM_START + r"1 שעות עבודה", "שעת עבודה אחת"),
    (_NUM_START + r"1 שעות(?= \*)", "שעה אחת"),
    (r"(\d) יום(?= \*)", r"\1 ימים"),
)

_PHRASES: Fixes = (
    (r"(?<=[^,]) אז (?=פיטרה|התפטר|הופסקה|\[)", ", אז "),
    (r"ומענה למסירת כתבי בי דין יהיה במענו הנ\"ל", 'ומענו למסירת כתבי בי דין יהיה במען בא כוחו הנ"ל'),
    # "כאמור, עמד שכרו כמפורט בטבלה לעיל" referred twice to the same table
    (r"(?:כאמור|כמפורט לעיל), עמד (שכרו של התובע|שכרי)( \([^)]*\))? כמפורט בטבלה לעיל",
     r"\1\2 היה כמפורט בטבלה לעיל"),
    # "מעסיק", not "מעביד" (user, 24.12.2026), except in a quoted section and in an order's official name
    (r"כחלק מעביד", "כחלק המעסיק"),
    (r"ע\"ח המעביד", 'ע"ח המעסיק'),
    (r"אצל מעביד אחד", "אצל מעסיק אחד"),
    (r"מחייב מעביד", "מחייב מעסיק"),
    (r"(במקרה בו מצא בית הדין לעבודה כי )המעביד", r"\1המעסיק"),
    (r"(או כי )המעביד", r"\1המעסיק"),
    (r"(שלגביו פעל )המעביד", r"\1המעסיק"),
    (r"(והטלת[הו] על )המעביד", r"\1המעסיק"),
    # the office that keeps the reports, by the name the claim uses everywhere else
    (r"אישור התמ\"ת", 'אישור מדור מת"ש שברשות האוכלוסין'),
    (r"למשרד התמ\"ת", 'למדור מת"ש שברשות האוכלוסין'),
    (r"נקבעה זכותו של עובד (.*?) יהיה זכאי", r"נקבע כי עובד \1 יהיה זכאי"),
    (r"הפיכת נטל ההוכחה והטלתה", "היפוך נטל ההוכחה והטלתו"),
    (r"הודעה לעובד לתובע:", "הודעה לעובד:"),
    (r"^פדיון חופשה שנתית$", "פדיון חופשה שנתית:"),
    # the order gives so many days a year; the next sentence counts the days of the whole period
    (r"(הוראות צו ההרחבה,? (?:זכאי התובע|אני זכאי) ל-)(9|10) ימי חג(?=\.)", r"\1\2 ימי חג בשנה"),
    # right under "לא שילמה ... כל תשלום עבור קרן השתלמות"
    (r"לא הפרישה ולא שילמה לתובע כל תשלום עבור קרן השתלמות", "לא הפרישה עבור התובע כל סכום לקרן השתלמות"),
    (r"לא הפרישה ולא שילמה לי כל תשלום עבור קרן השתלמות", "לא הפרישה עבורי כל סכום לקרן השתלמות"),
)

STYLE_FIXES: Fixes = (*_APPROVED, *_SPELLING, *_NUMBERS, *_PHRASES)
