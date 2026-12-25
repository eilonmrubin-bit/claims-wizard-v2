"""Gender of the parties in the statement of claim (כתב תביעה).

The template is written for a male plaintiff ("התובע") and a female defendant
("הנתבעת", a company). After the document is filled, every paragraph is rewritten word
by word for a female plaintiff (תובעת) and/or a male defendant (נתבע).

Plaintiff rules apply only in sentences that speak of the plaintiff. A sentence that
quotes a general rule about "עובד" ("עובד זכאי ל-9 ימי חג", "זכותו של העובד") and does
not mention the plaintiff is left as written.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"


def _q(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


_HE = "א-ת"
_B, _E = f"(?<![{_HE}])", f"(?![{_HE}])"
_PRE = "(?:ו|ב|ל|מ|כש|ש|מה|לה|ול|וב)?"  # prefixes before a possessive noun
# Nouns with the plaintiff's possessive suffix: עבודתו → עבודתה / עבודתם / עבודתן
_POSSESSIVE = ("עבודת", "שכר", "ותק", "וותק", "זכות", "זכאות", "עבור", "כוח", "לותק", "תביעת", "התפטרות", "העסקת", "משרת", "מענ", "לינת", "תחשיב", "מעמד", "הכנסת")

Rules = list[tuple[str, str]]


def plaintiff_rules(female: bool) -> Rules:
    """masculine → feminine, for the plaintiff."""
    if not female:
        return []
    return [
        (r"((?:ו|ש|מ)?ה|ו?ל|ב)תובע", r"\1תובעת"),
        (r"יליד", "ילידת"), (r"תושב", "תושבת"),
        (r"היה מבוטח", "הייתה מבוטחת"), (r"יתבע(?= התובעת)", "תתבע"),
        (r"זכאי היה", "זכאית הייתה"), (r"היה זכאי", "הייתה זכאית"), (r"היה(?= התובעת)", "הייתה"),
        (r"זכאי הוא", "זכאית היא"), (r"(?<!חודשי )זכאי", "זכאית"), (r"(?<=כבר )בעל", "בעלת"),
        (r"(?<=התובעת )בעל(?= ותק)", "בעלת"), (r"החזיק(?= התובעת)", "החזיקה"),
        (r"(ו?)עבד", r"\1עבדה"), (r"השתכר", "השתכרה"), (r"(ש?)ביצע", r"\1ביצעה"), (r"(ש?)קיבל", r"\1קיבלה"),
        (r"יטען", "תטען"), (r"יבקש", "תבקש"), (r"יחשב(?= התובעת)", "תחשב"), (r"שערך(?= התובעת)", "שערכה"), (r"בינו", "בינה"), (r"(?<=המוקנות )לו", "לה"), (r"(ו?)יבסס", r"\1תבסס"), (r"(ו?)ימיר", r"\1תמיר"), (r"יעתור", "תעתור"), (r"יעמוד", "תעמוד"), (r"היה מבוטח(?= התובעת)", "הייתה מבוטחת"), (r"יהא מיוצג", "תהא מיוצגת"),
        (r"פוטר", "פוטרה"), (r"(?<=בדין )מפוטר", "מפוטרת"), (r"התפטר", "התפטרה"), (r"הוצא", "הוצאה"), (r"העסיקוהו", "העסיקוה"), (r"מעסיקו", "מעסיקה"), (r"מעסיקתו", "מעסיקתה"), (r"מעסיקיו", "מעסיקיה"), (r"מעסיקותיו", "מעסיקותיה"), (r"(ביחסי(?:ו|ה|הם|הן)) עימו", r"\1 עימה"), (r"החל(?= התובעת)", "החלה"),
        (r"(ש?)הוציא", r"\1הוציאה"), (r"לן", "לנה"), (r"(ו?ש?)נסע(?= מ(?:ביתו|די))", r"\1נסעה"), (r"(מ|ב)ביתו", r"\1ביתה"), (r"ניכה(?= התובעת)", "ניכתה"),
        (r"הולן", "הולנה"), (r"יצא(?= (?:התובעת|לביתו))", "יצאה"), (r"(?<=לעבודה )וחזר", "וחזרה"), (r"(?<=שולם )לו", "לה"), (r"(?<=ניתן )לו", "לה"), (r"משרתו", "משרתה"), (r"(?<=שסופקה )לו", "לה"), (r"ששכר", "ששכרה"), (r"חשבונו", "חשבונה"), (r"בכספו", "בכספה"), (r"שרכש", "שרכשה"),
        (r"(ו?)היה שב", r"\1הייתה שבה"), (r"לביתו", "לביתה"), (r"והוא נדרש", "והיא נדרשה"), (r"(?<=ובכך )נדרש", "נדרשה"), (r"לא יכול היה(?= התובעת)", "לא יכולה הייתה"), (r"לשוב לביתו מדי יום ולהתייצב", "לשוב לביתה מדי יום ולהתייצב"), (r"מגוריו", "מגוריה"), (r"(?<=העמידה )לו", "לה"), (r"ולפיכך הוא", "ולפיכך היא"), (r"\"עובד שיפוצים\" כהגדרתו", '"עובדת שיפוצים" כהגדרתה'),
        (r"הועסק", "הועסקה"), (r"הופנה", "הופנתה"), (r"(ו?)הושם", r"\1הושמה"), (r"הוחתם", "הוחתמה"), (r"נוהל", "נוהלה"), (r"לידיו", "לידיה"), (r"זכויותיו", "זכויותיה"),
    ] + [(f"({_PRE}){w}ו", rf"\1{w}ה") for w in _POSSESSIVE] + [
        (r"((?:ו|ל)?)פיטוריו", r"\1פיטוריה"), (r"(?<=לדרוש )ממנו כי ימשיך", "ממנה כי תמשיך"), (r"ממנו", "ממנה"), (r"(?<=להנפיק )לו", "לה"),
        (r"נשוי", "נשואה"), (r"ובת זוגו אינה עובדת", "ובן זוגה אינו עובד"), (r"ובת זוגו עובדת", "ובן זוגה עובד"),
        (r"(?<=הוסבר )לו", "לה"), (r"בפיו", "בפיה"), (r"אינו קורא", "אינה קוראת"), (r"המזכות אותו", "המזכות אותה"),
    ]


# Feminine-singular verbs and suffixes of the defendant in the template, and their forms.
_DEFENDANT_WORDS = [
    # (feminine singular, masculine singular, plural masc, plural fem)
    (r"(ש?)שילמה", r"\1שילם", r"\1שילמו", r"\1שילמו"),
    (r"הלינה(?= הנתבע)", "הלין", "הלינו", "הלינו"),
    (r"(?<=אשר )הלנה", "הלין", "הלינו", "הלינו"),
    (r"השיבה", "השיב", "השיבו", "השיבו"),
    (r"([וש]?)הפרישה", r"\1הפריש", r"\1הפרישו", r"\1הפרישו"),
    (r"הפחיתה", "הפחית", "הפחיתו", "הפחיתו"),
    (r"חויבה(?= הנתבע)", "חויב", "חויבו", "חויבו"),
    (r"הפסיקה(?= את אישור)", "הפסיק", "הפסיקו", "הפסיקו"),
    (r"נטלה על עצמה", "נטל על עצמו", "נטלו על עצמם", "נטלו על עצמן"),
    (r"(?<=וככל )שרצתה", "שרצה", "שרצו", "שרצו"),
    (r"(?<=היה )עליה(?= לעשות)", "עליו", "עליהם", "עליהן"),
    (r"ומנהליה", "ומנהליו", "ומנהליהם", "ומנהליהן"),
    (r"פיטרה", "פיטר", "פיטרו", "פיטרו"),
    (r"ניכתה", "ניכה", "ניכו", "ניכו"),
    (r"דיווחה", "דיווח", "דיווחו", "דיווחו"),
    (r"רשמה", "רשם", "רשמו", "רשמו"),
    (r"(ש?)שרשמה", r"\1שרשם", r"\1שרשמו", r"\1שרשמו"),
    (r"בשירותה", "בשירותו", "בשירותם", "בשירותן"),
    (r"חובותיה", "חובותיו", "חובותיהם", "חובותיהן"),
    (r"חיוביה", "חיוביו", "חיוביהם", "חיוביהן"),
    (r"ולחייבה", "ולחייבו", "ולחייבם", "ולחייבן"),
    (r"מטעמה", "מטעמו", "מטעמם", "מטעמן"),
    (r"העמידה", "העמיד", "העמידו", "העמידו"),
    (r"(ש?)סיפקה", r"\1סיפק", r"\1סיפקו", r"\1סיפקו"),
    (r"עיסוקה", "עיסוקו", "עיסוקם", "עיסוקן"),
    (r"העסיקה", "העסיק", "העסיקו", "העסיקו"),
    (r"הנפיקה", "הנפיק", "הנפיקו", "הנפיקו"),
    (r"מסרה", "מסר", "מסרו", "מסרו"),
    (r"(?<=פיו )פעלה", "פעל", "פעלו", "פעלו"),
]


def defendant_rules(male: bool, plural: bool = False, plural_female: bool = False) -> Rules:
    """feminine singular → the defendant's form: masculine, or plural (several defendants,
    "הנתבעים"; all feminine: "הנתבעות")."""
    if plural:
        noun = "נתבעות" if plural_female else "נתבעים"
        col = 3 if plural_female else 2
        return [(r"((?:ו|ש|מ|ל|ב)?ה|ו?ל|ב)נתבעת", rf"\1{noun}")] + [(w[0], w[col]) for w in _DEFENDANT_WORDS]
    if not male:
        return []
    return [(r"((?:ו|ש|מ|ל|ב)?ה|ו?ל|ב)נתבעת", r"\1נתבע")] + [(w[0], w[1]) for w in _DEFENDANT_WORDS]


def _compile(rules: Rules) -> list[tuple[re.Pattern, str]]:
    return [(re.compile(_B + a + _E), b) for a, b in rules]


# The template once says "לתובעת" for the (male) plaintiff: normalised first.
_BASE_FIXES = _compile([("לתובעת", "לתובע")])
# The plaintiff's own wage in a line that calls him "עובד זמני" (a general-rule sentence otherwise)
_OWN_WAGE_FEMALE = _compile([("שכרו הרגיל בתקופה זו", "שכרה הרגיל בתקופה זו")])
# A sentence that states a general rule: speaks of "עובד" / "נער" and not of the plaintiff.
_FEMININE = _compile(plaintiff_rules(True))
_EMPLOYEE_RE = re.compile(_B + r"(?:ו|ה|ל|ש|של|לה|מ|מה|שה)?(?:עובד|נער)" + _E)
# A clause about employees at large at the end of a sentence about the plaintiff
_RULE_CLAUSE = re.compile(r"(?<=[ (])ועובד (?:ש|ב)(?:(?!תובע)[^)])*(?=\)|$)")
_SENTENCE_END = re.compile(r"(?<!\d)\.(?!\d)")


def feminine_text(text: str, about_plaintiff: bool = False) -> str:
    """A sentence about the plaintiff in plain text (an Excel cell), for a female plaintiff. A general
    rule about "עובד", and a text that does not mention the plaintiff, stay as written.
    about_plaintiff: a part of a text whose other parts mention the plaintiff."""
    if "תובע" not in text and not about_plaintiff:
        return text
    for rx, rep in _FEMININE:
        skip = _general_rule_spans(text)
        text = rx.sub(lambda m: m[0] if any(a <= m.start() < b for a, b in skip) else m.expand(rep), text)
    return text


def _replace_span(p: ET.Element, a: int, b: int, new: str) -> None:
    """Replace the characters [a, b) of the paragraph text, even across runs; the new
    text takes the formatting of the run where the span starts."""
    pos, done = 0, False
    for t in p.iter(_q("t")):
        txt = t.text or ""
        st, en = pos, pos + len(txt)
        pos = en
        if en <= a or st >= b or (a == b and not (st <= a <= en)):
            continue
        lo, hi = max(a, st) - st, min(b, en) - st
        t.text = txt[:lo] + ("" if done else new) + txt[hi:]
        t.set(f"{{{XML_NS}}}space", "preserve")
        done = True


def _general_rule_spans(text: str) -> list[tuple[int, int]]:
    """Sentences that speak of "עובד" and not of the plaintiff, and the sentences that go on from one
    ("זמן הנסיעה העולה על כך נחשב כחלק ממניין שעות עבודתו")."""
    spans, start, rule = [], 0, False
    for m in list(_SENTENCE_END.finditer(text)) + [None]:
        end = m.end() if m else len(text)
        s = text[start:end]
        # "תקופת עובד זמני" names a period of the plaintiff, not a rule about employees
        rule = "תובע" not in s and (rule or bool(_EMPLOYEE_RE.search(s.replace("עובד זמני", ""))))
        if rule:
            spans.append((start, end))
        elif m2 := _RULE_CLAUSE.search(s):
            # "..., ועובד שמקום עבודתו מרוחק ..." in a sentence that opens with the plaintiff
            spans.append((start + m2.start(), start + m2.end()))
        start = end
    return spans


def _rewrite_para(p: ET.Element, rules: list[tuple[re.Pattern, str]], scoped: bool) -> None:
    for rx, rep in rules:
        full = "".join(t.text or "" for t in p.iter(_q("t")))
        skip = _general_rule_spans(full) if scoped else []
        hits = [m for m in rx.finditer(full) if not any(a <= m.start() < b for a, b in skip)]
        for m in reversed(hits):
            _replace_span(p, m.start(), m.end(), m.expand(rep))


def apply_gender(root: ET.Element, plaintiff_female: bool, defendant_male: bool,
                 defendants_plural: bool = False, defendants_female: bool = False) -> None:
    plaintiff = _compile(plaintiff_rules(plaintiff_female))
    defendant = _compile(defendant_rules(defendant_male, defendants_plural, defendants_female))
    for p in root.iter(_q("p")):
        _rewrite_para(p, _BASE_FIXES, scoped=False)
        _rewrite_para(p, defendant, scoped=False)
        _rewrite_para(p, plaintiff, scoped=True)
        if plaintiff_female:
            _rewrite_para(p, _OWN_WAGE_FEMALE, scoped=False)
