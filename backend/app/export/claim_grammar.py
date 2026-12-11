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
_POSSESSIVE = ("עבודת", "שכר", "ותק", "וותק", "זכות", "זכאות", "עבור", "כוח", "לותק", "תביעת", "התפטרות", "העסקת")

Rules = list[tuple[str, str]]


def plaintiff_rules(female: bool) -> Rules:
    """masculine → feminine, for the plaintiff."""
    if not female:
        return []
    return [
        (r"((?:ו|ש|מ)?ה|ו?ל)תובע", r"\1תובעת"),
        (r"יליד", "ילידת"), (r"תושב", "תושבת"),
        (r"זכאי היה", "זכאית הייתה"), (r"היה זכאי", "הייתה זכאית"), (r"היה(?= התובעת)", "הייתה"),
        (r"זכאי הוא", "זכאית היא"), (r"(?<!חודשי )זכאי", "זכאית"), (r"(?<=כבר )בעל", "בעלת"),
        (r"(ו?)עבד", r"\1עבדה"), (r"השתכר", "השתכרה"), (r"(ש?)ביצע", r"\1ביצעה"), (r"(ש?)קיבל", r"\1קיבלה"),
        (r"יטען", "תטען"), (r"(ו?)יבסס", r"\1תבסס"), (r"(ו?)ימיר", r"\1תמיר"), (r"יעתור", "תעתור"), (r"יעמוד", "תעמוד"), (r"יהא מיוצג", "תהא מיוצגת"),
        (r"פוטר", "פוטרה"), (r"התפטר", "התפטרה"), (r"הוצא", "הוצאה"), (r"החל(?= התובעת)", "החלה"),
        (r"(ש?)הוציא", r"\1הוציאה"), (r"לן", "לנה"),
        (r"הולן", "הולנה"), (r"(?<=שסופקה )לו", "לה"), (r"ששכר", "ששכרה"), (r"חשבונו", "חשבונה"),
        (r"(ו?)היה שב", r"\1הייתה שבה"), (r"לביתו", "לביתה"), (r"והוא נדרש", "והיא נדרשה"),
        (r"הועסק", "הועסקה"), (r"הוחתם", "הוחתמה"), (r"נוהל", "נוהלה"), (r"לידיו", "לידיה"), (r"זכויותיו", "זכויותיה"),
    ] + [(f"({_PRE}){w}ו", rf"\1{w}ה") for w in _POSSESSIVE] + [
        (r"((?:ו|ל)?)פיטוריו", r"\1פיטוריה"), (r"ממנו", "ממנה"), (r"(?<=להנפיק )לו", "לה"),
        (r"(?<=הוסבר )לו", "לה"), (r"בפיו", "בפיה"), (r"אינו קורא", "אינה קוראת"), (r"המזכות אותו", "המזכות אותה"),
    ]


def defendant_rules(male: bool) -> Rules:
    """feminine → masculine, for the defendant."""
    if not male:
        return []
    return [
        (r"((?:ו|ש|מ|ל|ב)?ה|ו?ל)נתבעת", r"\1נתבע"),
        (r"(ש?)שילמה", r"\1שילם"), (r"הלינה(?= הנתבע)", "הלין"), (r"(?<=אשר )הלנה", "הלין"), (r"השיבה", "השיב"),
        (r"הפרישה", "הפריש"), (r"פיטרה", "פיטר"), (r"דיווחה", "דיווח"), (r"רשמה", "רשם"),
        (r"(ש?)שרשמה", r"\1שרשם"), (r"בשירותה", "בשירותו"), (r"חובותיה", "חובותיו"),
        (r"חיוביה", "חיוביו"), (r"ולחייבה", "ולחייבו"), (r"מטעמה", "מטעמו"),
        (r"העסיקה", "העסיק"), (r"הנפיקה", "הנפיק"), (r"מסרה", "מסר"),
    ]


def _compile(rules: Rules) -> list[tuple[re.Pattern, str]]:
    return [(re.compile(_B + a + _E), b) for a, b in rules]


# The template once says "לתובעת" for the (male) plaintiff: normalised first.
_BASE_FIXES = _compile([("לתובעת", "לתובע")])
# A sentence that states a general rule: speaks of "עובד" and not of the plaintiff.
_EMPLOYEE_RE = re.compile(_B + r"(?:ו|ה|ל|ש|של|לה)?עובד" + _E)
_SENTENCE_END = re.compile(r"(?<!\d)\.(?!\d)")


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
    """Sentences that speak of "עובד" and not of the plaintiff."""
    spans, start = [], 0
    for m in list(_SENTENCE_END.finditer(text)) + [None]:
        end = m.end() if m else len(text)
        s = text[start:end]
        if _EMPLOYEE_RE.search(s) and "תובע" not in s:
            spans.append((start, end))
        start = end
    return spans


def _rewrite_para(p: ET.Element, rules: list[tuple[re.Pattern, str]], scoped: bool) -> None:
    for rx, rep in rules:
        full = "".join(t.text or "" for t in p.iter(_q("t")))
        skip = _general_rule_spans(full) if scoped else []
        hits = [m for m in rx.finditer(full) if not any(a <= m.start() < b for a, b in skip)]
        for m in reversed(hits):
            _replace_span(p, m.start(), m.end(), m.expand(rep))


def apply_gender(root: ET.Element, plaintiff_female: bool, defendant_male: bool) -> None:
    plaintiff = _compile(plaintiff_rules(plaintiff_female))
    defendant = _compile(defendant_rules(defendant_male))
    for p in root.iter(_q("p")):
        _rewrite_para(p, _BASE_FIXES, scoped=False)
        _rewrite_para(p, defendant, scoped=False)
        _rewrite_para(p, plaintiff, scoped=True)
