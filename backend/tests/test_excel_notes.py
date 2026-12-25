"""The one-line notes and sources of the Excel sheets (user, 25.12.2026; legal-sources/SKILL.md §ההערות באקסל)."""

import io
import re
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.export import rules_used
from app.export.excel_appendix import build_appendix
from app.export.legal_text import legal_text
from app.export.rule_sources import is_ruling, join_sources, short_source, topic_rules
from app.export.rules_used import _USED
from tests.qa_cases import _friday_case, _on_site_case, _period_case
from tests.test_claim_consistency import _calc


def _sheets(case: dict) -> dict[str, str]:
    data, problems = build_appendix(_calc(case))
    assert problems == []
    return {ws.title: "\n".join(str(c.value) for row in ws.iter_rows() for c in row if isinstance(c.value, str))
            for ws in load_workbook(io.BytesIO(data))}


def _source(text: str) -> str:
    return next(line for line in text.split("\n") if line.startswith("מקור: "))


def _rest_case():
    c = _period_case("2022-01-02", "2024-06-30", wage=50, wage_type="hourly")
    c["work_patterns"][0]["work_days"] = [0, 1, 2, 3, 4, 6]
    c["work_patterns"][0]["per_day"] = {
        "6": {"shifts": [{"start_time": "07:00:00", "end_time": "19:00:00"}], "breaks": []}}
    return c


class TestJoinSources:
    def test_sections_of_one_law_are_listed_together_the_whole_section_wins(self):
        assert join_sources(["סעיף 16(א) לחוק א", "סעיפים 16 ו-17 לחוק א", "סעיף 7 לחוק א"]) == \
            "סעיפים 7, 16 ו-17 לחוק א"

    def test_a_law_cited_whole_and_by_a_section(self):
        assert join_sources(["חוק א; תקנה 4(1) לתקנות ב", "סעיף 14 לחוק א"]) == \
            "חוק א, לרבות סעיף 14; תקנה 4(1) לתקנות ב"

    def test_rulings_are_not_in_the_line(self):
        assert join_sources(["סעיף 1 לחוק א; ע\"ע (ארצי) 300175/97 כהן (30.10.2001)"]) == "סעיף 1 לחוק א"

    def test_every_ruling_in_the_file_is_recognized(self):
        names = legal_text().names
        assert not [v for k, v in names.items() if k.startswith(("law.", "order.")) and is_ruling(v)]
        # the gross-up sheet has its own numbered sources (excel_net_gross.py)
        sources = [p for k, t in legal_text().topics.items() if k != "net_gross" for r in
                   [*t["general"], *(x for rs in t["byIndustry"].values() for x in rs)] for p in r["source"].split("; ")]
        cases = {v for k, v in names.items() if k.startswith("case.")}
        assert not [p for p in sources if p in cases and not is_ruling(p)]

    def test_no_yalkut_number_and_no_leftover(self):
        for v in legal_text().names.values():
            assert 'י"פ' not in short_source(v) and "()" not in short_source(v) and "עמ'" not in short_source(v)


def test_every_used_key_exists():
    """A key renamed in LEGAL_TEXT.md would silently drop its source from the sheet."""
    text = Path(rules_used.__file__).read_text(encoding="utf-8")
    # stated in the method with their source, next to what they explain (section_14.py, wage_supplements.py, _due_note,
    # ot_method_notes.py)
    stated = {"s14", "supplements", "due", "due_monthly", "rest_saturday_night"}
    named = set(re.findall(r'"(\w+)"', text))
    industries = {i for t in legal_text().topics.values() for i in t["byIndustry"]} | {"general"}
    for rid in _USED:
        topic = "salary" if rid == "salary_completion" else rid
        known = {x["key"] for ind in industries for x in topic_rules(topic, ind)}
        # not cited in the sheet: a minor's hour and day are explained at the end of the salary sheet
        # lodging: who demanded it is argued in the claim (demand, way_home)
        # severance: a wage that rose or was reduced is explained with its source next to the figure
        assert known - named <= {"youth_month", "youth_day", "last_wage", "wage_cut",
                                 "demand", "way_home", *stated}, rid


@pytest.mark.parametrize("key", ["overtime.rest_ot", "overtime.youth", "recreation.near_year", "vacation.five_day",
                                 "travel.lodging", "recreation.restart"])
def test_a_ruling_note_is_less_than_a_line(key):
    x = legal_text().excel[key]
    assert is_ruling(x["source"]) and "; " not in x["source"]  # one ruling
    assert len(x["rule"]) <= 80


def test_every_excel_note_is_used():
    assert set(legal_text().excel) == {"overtime.rest_ot", "overtime.youth", "recreation.near_year",
                                       "vacation.five_day", "travel.lodging", "recreation.restart",
                                       "shift_supplement.overtime", "shift_supplement.whole_shift"}


def test_adult_fired_no_foreign_sources():
    """An adult's overtime sheet cited the youth law, a fired worker's severance sheet the resignation section."""
    s = _sheets(_rest_case())
    ot = s["שעות נוספות"]
    assert "עבודת הנוער" not in ot and "גמול המנוחה השבועית וגמול השעות הנוספות מצטברים (ראו ע\"ע (ארצי) 300175/97" in ot
    assert "11(א)" not in s["פיצויי פיטורין"]
    for name, text in s.items():
        if name != "סיכום":
            assert "מחושבת מכוח" not in text


def test_no_rest_day_work_no_rest_ruling():
    s = _sheets(_long_sunday())
    assert "300175/97" not in s["שעות נוספות"]


def _long_sunday():
    c = _period_case("2022-01-02", "2024-06-30", wage=45, wage_type="hourly")
    c["work_patterns"][0]["per_day"] = {
        "0": {"shifts": [{"start_time": "07:00:00", "end_time": "19:00:00"}], "breaks": []}}
    return c


def test_temporary_agriculture_worker():
    s = _sheets(_period_case("2022-02-01", "2024-05-31", wage=9000, industry="agriculture"))["דמי חגים"]
    assert "נתבעים 2% מהשכר החודשי במקום דמי חגים (סעיף 28(ג) לצו ההרחבה בענף החקלאות 2001)." in s
    assert "28(ג)" not in _source(s) and "28(א)" in _source(s)


def test_resigned_before_a_year():
    s = _sheets(_period_case("2023-03-01", "2023-12-31", wage=8000, termination_reason="resigned"))["פיצויי פיטורין"]
    assert "התובע התפטר לפני תום שנת עבודה, ולכן נתבעות ההפרשות לפיצויים בלבד." in s


def test_near_year_and_lodging():
    assert "פוטר סמוך לתום שנת העבודה הראשונה" in _sheets(_period_case("2023-03-01", "2024-02-20", wage=8000))["הבראה"]
    assert "צאלח" in _sheets(_on_site_case("general", "weekly", 5, cost="40"))["נסיעות"]


def test_seniority_after_a_long_break():
    """The table restarts the seniority after a break of more than six months; the note above it said it
    counts from the start of the work. Neighbours: a break in the claim period, before it, and a short one."""
    def case(*spans):
        c = _period_case(spans[0][0], spans[-1][1], wage=8000)
        c["employment_periods"] = [{"id": f"ep{i}", "start": a, "end": b} for i, (a, b) in enumerate(spans)]
        return _sheets(c)
    inside = case(("2019-01-01", "2021-12-31"), ("2022-09-01", "2025-12-31"))
    before = case(("2014-01-01", "2016-01-31"), ("2017-01-01", "2025-12-31"))
    short = case(("2015-01-01", "2021-12-31"), ("2022-03-01", "2025-12-31"))
    for sheet in ("הבראה", "חופשה"):
        assert "הוותק אצל המעסיק נספר מחדש, מיום 01.09.2022 (ראו סע\"ש (אזורי ת\"א) 28651-07-21 נבהאן" in inside[sheet]
        assert "הוותק אצל המעסיק נספר מחדש, מיום 01.01.2017 (ראו סע\"ש" in before[sheet]
        assert "הוותק נספר מתחילת העבודה אצל המעסיק" in short[sheet] and "מחדש" not in short[sheet]
        assert "הוותק נספר מתחילת העבודה אצל המעסיק" not in inside[sheet] + before[sheet]


def test_limitation_sections():
    s = _sheets(_period_case("2022-01-02", "2024-06-30", wage=8000))["נסיעות"]
    assert "לפי סעיפים 5(1) ו-15א לחוק ההתיישנות, התשי\"ח-1958." in s


def test_the_orders_friday_is_cited_only_when_paid():
    """Agriculture, order §17(ג): a five-day worker who also works on some Fridays."""
    paid = _friday_case("agriculture", "hourly", 50)
    not_paid = _friday_case("agriculture", "hourly", 50, friday=(0, 1, 2, 3, 4))
    assert "17(ג)" in _source(_sheets(paid)["שעות נוספות"])
    assert "17(ג)" not in _source(_sheets(not_paid)["שעות נוספות"])


def test_the_regular_day_ruling_appears_once():
    c = _period_case("2023-03-01", "2024-08-20", wage=50, wage_type="hourly")
    c["work_patterns"][0]["default_shifts"] = [{"start_time": "08:00:00", "end_time": "18:00:00"}]
    assert _sheets(c)["שעות נוספות"].count("4771-02-23") == 1


def test_a_renovation_worker_is_cited_by_his_own_chapter():
    c = _period_case("2021-02-01", "2025-10-31", industry="construction", wage=25, wage_type="hourly", birth_year=1985,
                     is_renovation_worker=True, employer_meal_days=0)
    sheets = _sheets(c)
    assert "60–62" in _source(sheets["השלמת שכר"])
    meals = _source(sheets['אש"ל ליום עבודה'])
    assert "65" in meals and "47(ד)" not in meals


@pytest.mark.parametrize("demand", ["employer", "no_way_home"])
def test_the_dispute_on_who_demanded_the_lodging_is_not_in_the_excel(demand):
    c = _on_site_case("construction", "weekly", 3, travel_distance_km=60)
    c["claim_document"] |= {"lodging_demand": demand, "employer_transport": False}
    c["work_patterns"][0]["default_shifts"] = [{"start_time": "07:00:00", "end_time": "17:30:00"}]
    text = _sheets(c)["אשל"]
    assert "הערת אגב" not in text and "על העובד להראות" not in text


def test_shift_supplement_cites_only_what_it_used():
    """Overtime ruling only with overtime, the night ruling only with night shifts."""
    def sheet(begins, ends):
        c = _period_case("2022-01-02", "2022-12-31", wage=45, wage_type="hourly", industry="metal",
                         right_specific_inputs={"industry": {"employer_size": "large", "shift_work": True}})
        c["work_patterns"][0]["default_shifts"] = [{"start_time": begins, "end_time": ends}]
        return _sheets(c)["תוספת משמרות"]
    night, second = sheet("21:00:00", "07:00:00"), sheet("14:00:00", "21:30:00")
    assert "למפל" in night and "צדקה" in night and "למפל" not in _source(night)
    assert "למפל" not in second and "צדקה" not in second
