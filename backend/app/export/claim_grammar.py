"""Grammatical agreement of the parties in the statement of claim (כתב תביעה).

The template is written for ONE male plaintiff ("התובע") and ONE female defendant
("הנתבעת", a company). After the document is filled, every paragraph is rewritten word
by word to the chosen form of each party:

    plaintiff: תובע | תובעת | תובעים | תובעות
    defendant: נתבעת | נתבע | נתבעות | נתבעים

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
_POSSESSIVE = ("עבודת", "שכר", "ותק", "וותק", "זכות", "זכאות", "עבור", "כוח", "לותק")

Rules = list[tuple[str, str]]


def plaintiff_rules(female: bool, plural: bool) -> Rules:
    """masculine singular → the chosen form, for the plaintiff."""
    if not female and not plural:
        return []
    if not plural:
        return [
            (r"((?:ו|ש|מ)?ה|ו?ל)תובע", r"\1תובעת"),
            (r"יליד", "ילידת"), (r"תושב", "תושבת"),
            (r"זכאי היה", "זכאית הייתה"), (r"היה זכאי", "הייתה זכאית"), (r"היה(?= התובעת)", "הייתה"),
            (r"זכאי הוא", "זכאית היא"), (r"(?<!חודשי )זכאי", "זכאית"), (r"(?<=כבר )בעל", "בעלת"),
            (r"(ו?)עבד", r"\1עבדה"), (r"השתכר", "השתכרה"), (r"(ש?)ביצע", r"\1ביצעה"), (r"קיבל", "קיבלה"),
            (r"יטען", "תטען"), (r"יעתור", "תעתור"), (r"יעמוד", "תעמוד"), (r"יהא מיוצג", "תהא מיוצגת"),
            (r"פוטר", "פוטרה"), (r"התפטר", "התפטרה"), (r"הוצא", "הוצאה"), (r"החל(?= התובעת)", "החלה"),
            (r"(ש?)הוציא", r"\1הוציאה"), (r"לן", "לנה"),
        ] + [(f"({_PRE}){w}ו", rf"\1{w}ה") for w in _POSSESSIVE] + [
            (r"((?:ו|ל)?)פיטוריו", r"\1פיטוריה"), (r"המזכות אותו", "המזכות אותה"),
        ]
    pl = "ות" if female else "ים"      # תובעות / תובעים, זכאיות / זכאים
    adj = "ות" if female else "י"      # ילידות / ילידי (construct)
    sx = "ן" if female else "ם"        # עבודתן / עבודתם
    eligible = "זכאיות" if female else "זכאים"
    return [
        (r"((?:ו|ש|מ)?ה|ו?ל)תובע", rf"\1תובע{pl}"),
        (r"יליד", f"יליד{adj}"), (r"תושב", f"תושב{adj}"),
        (r"זכאי היה", f"{eligible} היו"), (r"היה זכאי", f"היו {eligible}"), (r"היה(?= התובע)", "היו"),
        (r"זכאי הוא", f"{eligible} " + ("הן" if female else "הם")), (r"(?<!חודשי )זכאי", eligible),
        (r"(?<=כבר )בעל", "בעלות" if female else "בעלי"),
        (r"(ו?)עבד", r"\1עבדו"), (r"השתכר", "השתכרו"), (r"(ש?)ביצע", r"\1ביצעו"), (r"קיבל", "קיבלו"),
        (r"יטען", "יטענו"), (r"יעתור", "יעתרו"), (r"יעמוד", "יעמדו"),
        (r"יהא מיוצג", "יהיו מיוצגות" if female else "יהיו מיוצגים"),
        (r"פוטר", "פוטרו"), (r"התפטר", "התפטרו"), (r"הוצא", "הוצאו"), (r"החל(?= התובע)", "החלו"),
        (r"(ש?)הוציא", r"\1הוציאו"), (r"לן", "לנו"),
    ] + [(f"({_PRE}){w}ו", rf"\1{w}{sx}") for w in _POSSESSIVE] + [
        (r"((?:ו|ל)?)פיטוריו", rf"\1פיטוריה{sx}"), (r"המזכות אותו", f"המזכות אות{sx}"),
    ]


def defendant_rules(male: bool, plural: bool) -> Rules:
    """feminine singular → the chosen form, for the defendant."""
    if not male and not plural:
        return []
    if not plural:
        return [
            (r"((?:ו|ש|מ|ל|ב)?ה|ו?ל)נתבעת", r"\1נתבע"),
            (r"(ש?)שילמה", r"\1שילם"), (r"הלינה(?= הנתבע)", "הלין"), (r"(?<=אשר )הלנה", "הלין"), (r"השיבה", "השיב"),
            (r"הפרישה", "הפריש"), (r"פיטרה", "פיטר"), (r"דיווחה", "דיווח"), (r"רשמה", "רשם"),
            (r"(ש?)שרשמה", r"\1שרשם"), (r"בשירותה", "בשירותו"), (r"חובותיה", "חובותיו"),
            (r"חיוביה", "חיוביו"), (r"ולחייבה", "ולחייבו"), (r"מטעמה", "מטעמו"),
        ]
    sx = "ם" if male else "ן"          # בשירותם / בשירותן
    return [
        (r"((?:ו|ש|מ|ל|ב)?ה|ו?ל)נתבעת", r"\1נתבעים" if male else r"\1נתבעות"),
        (r"(ש?)שילמה", r"\1שילמו"), (r"הלינה(?= הנתבע)", "הלינו"), (r"(?<=אשר )הלנה", "הלינו"),
        (r"השיבה", "השיבו"), (r"הפרישה", "הפרישו"), (r"פיטרה", "פיטרו"), (r"דיווחה", "דיווחו"),
        (r"רשמה", "רשמו"), (r"(ש?)שרשמה", r"\1שרשמו"), (r"בשירותה", f"בשירות{sx}"),
        (r"חובותיה", f"חובותיה{sx}"), (r"חיוביה", f"חיוביה{sx}"), (r"ולחייבה", f"ולחייב{sx}"),
        (r"מטעמה", f"מטעמ{sx}"),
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


def apply_parties_form(root: ET.Element, plaintiff_female: bool, plaintiff_plural: bool,
                       defendant_male: bool, defendant_plural: bool) -> None:
    plaintiff = _compile(plaintiff_rules(plaintiff_female, plaintiff_plural))
    defendant = _compile(defendant_rules(defendant_male, defendant_plural))
    for p in root.iter(_q("p")):
        _rewrite_para(p, _BASE_FIXES, scoped=False)
        _rewrite_para(p, defendant, scoped=False)
        _rewrite_para(p, plaintiff, scoped=True)
