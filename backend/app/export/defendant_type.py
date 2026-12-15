"""Who the defendant is, for the wording of the statement of claim (כתב תביעה):
a company (נתבעת, ח.פ), a man (נתבע, ת.ז) or a woman (נתבעת, ת.ז).

The user can choose by hand in the form (the defendant's "kind"). When he did not, the type is
detected from the name and the id number (user, 15.12.2026):
  - a corporate marker in the name (בע"מ, חברה, עמותה, שותפות ...) → company;
  - a 9-digit id that starts with 5 (registrar numbers: companies 51/52, partnerships 55,
    cooperatives 57, associations 58 ...) → company;
  - a known first name → a man or a woman;
  - any other id number (ת.ז) or a first name used for both genders → a person whose gender
    is unknown: the form asks the user to choose.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

KINDS = ("company", "male", "female")

_HE = "א-ת"
_COMPANY_WORDS = (
    'בע"מ', "בע'מ", "בעמ", "בע״מ", "חברה", "חברת", "החברה", "עמותה", "עמותת", 'ע"ר', "ע״ר",
    "שותפות", "אגודה", "אגודת", 'אגש"ח', "קואופרטיב", "עירייה", "עיריית", "מועצה", "מועצת",
    "רשות", "תאגיד", "קבוצת", "אחזקות", "השקעות", "תעשיות", "קבלנות", "יזמות", "שירותי",
    "ltd", "inc", "llc", "limited", "group", "company", "co",
)
_COMPANY_RE = re.compile(
    "|".join(rf"(?<![{_HE}a-z]){re.escape(w)}(?![{_HE}a-z])" for w in _COMPANY_WORDS),
    re.IGNORECASE,
)
_YEAR_IN_PARENS = re.compile(r"\((?:19|20)\d\d\)")  # "ש.ב. בנייה (2008)"

MALE_NAMES = frozenset("""
אבי אביאל אבינועם אביעד אבישי אברהם אבנר אהרון אהרן אוהד אופיר אוריאל אורן אחמד אילן אייל איתי איתמר
איתן אלון אלחנן אליאב אליהו אליעזר אלירן אלכסנדר אלעד אלעזר אמיר אמנון אסף אפרים אריה ארז אשר בועז
בנימין בני ברק גבריאל גדעון גיא גיל גלעד דב דביר דוד דודי דור דורון דמיטרי דני דניאל הראל הלל זאב
זיו חגי חזי חיים חנוך חנן טוביה יאיר יגאל יהודה יהונתן יואב יואל יובל יוסי יוסף יחזקאל יחיאל יעקב
יצחק ירון ישי ישעיהו ישראל כפיר לאוניד מאור מאיר מוחמד מוטי מיכאל מנחם מרדכי משה נדב נחום נחמיה נתן
ניר ניסים סרגיי עוזי עומר עזרא עמוס עמי עמית עמנואל ערן פנחס צבי צחי ציון קובי ראובן רביד רון רונן
רועי רפאל שאול שגיא שלום שלמה שמואל שמעון שמשון תומר מחמוד מוסטפא מוסטפה מאג'ד מאהר מוחמאד מחמד
מונדר ג'מאל כמאל חוסאם חוסיין חסן חסין עלי עבד עבדאללה עבדאלרחמן עומאר עוסאמה אוסאמה איברהים אברהים
יוסוף סאמי סמיר סלים סאלח סאלם פאדי פואד פרג' ראמי ראאד רמי ראיד ואאל וליד זיאד זאהר ח'אלד חאלד טארק
נביל נאדר נאסר נזאר ניזאר עאדל עדנאן עמאד עמר עזאם ג'ריס בשארה אליאס מיכאיל ג'ורג' ויקטור ולדימיר
יבגני איגור אנדריי אלכס מקסים פאבל רומן ויטלי ואדים קונסטנטין ניקולאי אולג יורי בוריס גנאדי ארקדי
""".split())

FEMALE_NAMES = frozenset("""
אביגיל אביטל אדווה אורית אורנה אורלי אושרת איילת אילנה אסתר אפרת אתי בלה בתיה גאולה גילה דבורה דינה
דליה דנה הדס הילה הודיה ויקטוריה זהבה חגית חוה חיה חנה טובה טליה יהודית יעל יפה יפית יוכבד כרמית
כנרת לאה לבנה לימור לילך לירז מאיה מזל מיכל מירב מירי מרים נאוה נגה נועה נורית נחמה נטע נעמה נתלי
סיגל סיוון סמדר עדינה עינב ענבל ענבר עפרה פזית פנינה צביה ציפורה ציפי קרן רבקה רונית רות רותי רחל
רינה רעות שולמית שושנה שירה שירלי שירן שלומית שמחה שני שרה שרית תהילה תמר תמי פאטמה פאטימה עאישה
אמינה מריים ראניה רנא סמאח סמירה סלמא סועאד סוהא ג'מילה חנאן לינה ליילא לילא מונא נאדיה נוואל נסרין
עביר ריהאם רים רשא האלה הבה הנאא סאמיה סהאם וופא ייסמין יסמין אולגה אירינה אנה טטיאנה סבטלנה נטליה
ילנה מרינה לודמילה גלינה ולנטינה יוליה אלנה אנסטסיה
""".split())

# Names given to both men and women: a person whose gender is unknown
UNISEX_NAMES = frozenset(
    "טל שי עדי חן אור נועם שחר רוני גל הדר רז עדן אריאל שקד אביב ים ליאור מור גבי מורן לירון ירדן סתיו".split()
)


@dataclass(frozen=True)
class Detected:
    kind: str | None     # "company" | "male" | "female" | "person" (gender unknown) | None (unknown)
    basis: str | None    # "name" | "id" | "first_name" | None


def _digits(id_number: str | None) -> str:
    return re.sub(r"\D", "", id_number or "")


def _first_name_gender(name: str) -> str | None:
    tokens = [t.strip("\"'.,()") for t in name.split() if t.strip()]
    for t in tokens[:1] + tokens[-1:]:  # "דור סמבל", or "סמבל דור"
        if t in UNISEX_NAMES:
            return "person"
        if t in MALE_NAMES:
            return "male"
        if t in FEMALE_NAMES:
            return "female"
    return None


def detect(name: str | None, id_number: str | None) -> Detected:
    name = (name or "").strip()
    if name and (_COMPANY_RE.search(name) or _YEAR_IN_PARENS.search(name)):
        return Detected("company", "name")
    digits = _digits(id_number)
    if len(digits) == 9 and digits.startswith("5"):
        return Detected("company", "id")
    gender = _first_name_gender(name) if name else None
    if gender is not None:
        return Detected(gender, "first_name")
    if 5 <= len(digits) <= 9:
        return Detected("person", "id")
    return Detected(None, None)


@dataclass(frozen=True)
class PartyType:
    company: bool
    female: bool    # grammar: נתבעת (a company is always feminine)


def resolve(details: dict | None, legacy_gender: str | None = None, role: str = "employer") -> PartyType:
    """The defendant's type in the claim: the user's choice (details["kind"]); else a gender
    chosen by hand in an older version ("נתבע"/"נתבעת"); else detection. Not detected: a
    company (the template's default), or a man for a shareholder/manager or a person of
    unknown gender."""
    d = details if isinstance(details, dict) else {}
    kind = d.get("kind")
    if kind in KINDS:
        return PartyType(kind == "company", kind != "male")
    found = detect(d.get("name"), d.get("id_number"))
    if legacy_gender == "male":
        return PartyType(False, False)
    if legacy_gender == "female":  # a company or a woman
        return PartyType(found.kind not in ("male", "female", "person") and role != "owner", True)
    if found.kind == "company":
        return PartyType(True, True)
    if found.kind in ("male", "female"):
        return PartyType(False, found.kind == "female")
    if found.kind == "person" or role == "owner":
        return PartyType(False, False)
    return PartyType(True, True)
