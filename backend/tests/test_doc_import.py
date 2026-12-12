"""Document import (docs/skills/document-import/SKILL.md): edge cases, anti-patterns, one
regular path and one integration through /calculate."""

import base64
import io
from datetime import date, datetime, time
from decimal import Decimal

from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.doc_import.attendance import read_attendance
from app.doc_import.payslips import PayslipMonth, derive_salary_tiers
from app.doc_import.summarize import propose_exact_patterns, summarize_attendance
from app.main import app
from tests.test_api import create_valid_input

client = TestClient(app)


def _xlsx(rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _week_rows(start: date, days: int, t_in: time = time(7, 0), t_out: time = time(16, 0)):
    """Sunday–Thursday work, as a typical attendance export lists every calendar day."""
    rows = []
    for i in range(days):
        d = date.fromordinal(start.toordinal() + i)
        works = (d.weekday() + 1) % 7 <= 4
        rows.append([d, t_in if works else None, t_out if works else None, 30 if works else None])
    return rows


# ─── reading ───

def test_regular_path_header_below_title_and_totals_row_skipped():
    rows = [["דוח נוכחות - עובד לדוגמה"], [], ["תאריך", "כניסה", "יציאה", "הפסקה"]]
    rows += _week_rows(date(2024, 1, 1), 31)
    rows += [['סה"כ', None, None, None]]
    rep = read_attendance(_xlsx(rows), "a.xlsx")
    assert rep.error is None
    assert rep.header_row == 3
    assert len(rep.days) == 23          # Sun–Thu in January 2024
    assert rep.days[0].shifts[0].start_time == time(7, 0)
    assert rep.days[0].break_minutes == 30
    assert rep.issues == []


def test_entry_without_exit_is_reported_not_guessed():
    rows = [["תאריך", "כניסה", "יציאה"], ["01.01.2024", "07:00", None], ["02.01.2024", "07:00", "15:00"]]
    rep = read_attendance(_xlsx(rows), "a.xlsx")
    assert [d.date for d in rep.days] == [date(2024, 1, 2)]
    assert len(rep.issues) == 1 and "כניסה בלי יציאה" in rep.issues[0].message
    assert rep.issues[0].row == 2


def test_two_in_out_pairs_and_overnight_shift():
    rows = [["תאריך", "כניסה 1", "יציאה 1", "כניסה 2", "יציאה 2"],
            [datetime(2024, 1, 1), "06:00", "10:00", "22:00", "02:00"]]
    rep = read_attendance(_xlsx(rows), "a.xlsx")
    d = rep.days[0]
    assert [(s.start_time, s.end_time) for s in d.shifts] == [(time(6), time(10)), (time(22), time(2))]
    s = summarize_attendance(rep.days)
    assert s.months[0].hours == Decimal(8)


def test_excel_time_fraction_and_csv_cp1255():
    rep = read_attendance(_xlsx([["תאריך", "כניסה", "יציאה"], ["2024-01-01", 0.3125, 0.6875]]), "a.xlsx")
    assert rep.days[0].shifts[0].start_time == time(7, 30)
    csv_bytes = "תאריך,כניסה,יציאה\n01/01/24,08:00,17:00\n".encode("cp1255")
    rep2 = read_attendance(csv_bytes, "a.csv")
    assert rep2.days[0].date == date(2024, 1, 1)


def test_hours_only_report_and_same_date_rows_merge():
    rows = [["תאריך", 'סה"כ שעות'], ["01.01.2024", "8:30"], ["02.01.2024", 9], ["02.01.2024", 1]]
    rep = read_attendance(_xlsx(rows), "a.xlsx")
    assert rep.days[0].hours_only == Decimal("8.5")
    assert rep.days[1].hours_only == Decimal(10)
    assert rep.days[1].source_rows == [3, 4]


def test_no_header_is_a_plain_error():
    rep = read_attendance(_xlsx([["a", "b"], [1, 2]]), "a.xlsx")
    assert rep.error and "תאריך" in rep.error
    assert read_attendance(b"not a workbook", "a.xlsx").error


# ─── averages and splits ───

def test_month_averages_with_explanations_and_missing_month():
    rows = [["תאריך", "כניסה", "יציאה", "הפסקה"]]
    rows += _week_rows(date(2024, 1, 1), 31)       # January
    rows += _week_rows(date(2024, 3, 1), 31)       # March (February missing)
    s = summarize_attendance(read_attendance(_xlsx(rows), "a.xlsx").days)
    assert s.missing_months == ["2024-02"]
    assert len(s.segments) == 2
    jan = s.months[0]
    assert jan.work_days == 23
    assert jan.hours == Decimal("195.5")           # 23 × 8.5 net
    assert jan.avg_days_per_week == Decimal(23) / (Decimal(31) / 7)   # not rounded
    assert "23 ימי עבודה" in jan.explain["avg_days_per_week"]
    assert "8.5 שעות ליום" in jan.explain["avg_hours_per_day"]
    assert s.total.work_days == jan.work_days + s.months[1].work_days


def test_first_and_last_month_cover_only_reported_days():
    rows = [["תאריך", "כניסה", "יציאה"], ["15.01.2024", "07:00", "15:00"], ["20.01.2024", "07:00", "15:00"]]
    s = summarize_attendance(read_attendance(_xlsx(rows), "a.xlsx").days)
    assert s.months[0].covered_days == 6


def test_rest_day_count_follows_client_rest_day():
    rows = [["תאריך", "כניסה", "יציאה"], ["05.01.2024", "07:00", "12:00"], ["06.01.2024", "07:00", "12:00"]]
    days = read_attendance(_xlsx(rows), "a.xlsx").days      # Fri 5.1, Sat 6.1
    sat = summarize_attendance(days, "saturday").months[0]
    assert (sat.rest_day_days, sat.eve_of_rest_days) == (1, 1)
    fri = summarize_attendance(days, "friday").months[0]
    assert (fri.rest_day_days, fri.eve_of_rest_days) == (1, 0)


# ─── proposal ───

def test_proposal_has_every_documented_day_and_nothing_else():
    rows = [["תאריך", "כניסה", "יציאה", "הפסקה"]] + _week_rows(date(2024, 1, 1), 31)
    rep = read_attendance(_xlsx(rows), "a.xlsx")
    pats = propose_exact_patterns(rep.days, summarize_attendance(rep.days), "a.xlsx")
    assert len(pats) == 1
    ov = pats[0]["daily_overrides"]
    assert len(ov) == 23 and "2024-01-06" not in ov        # Saturday not in the report
    assert ov["2024-01-01"]["breaks"] == [{"start_time": "11:15:00", "end_time": "11:45:00"}]
    assert pats[0]["default_shifts"] == []


def test_integration_documented_days_calculate_like_manual_entry():
    """Same weeks entered as a manual pattern and as documented days → same OT and job scope."""
    rows = [["תאריך", "כניסה", "יציאה", "הפסקה"]] + _week_rows(date(2023, 1, 1), 181, time(8), time(17))
    b64 = base64.b64encode(_xlsx(rows)).decode()
    res = client.post("/documents/attendance", json={"file_name": "a.xlsx", "content_base64": b64})
    assert res.status_code == 200
    body = res.json()
    assert body["error"] is None
    assert body["proposal"]["employment_period"] == {"start": "2023-01-01", "end": "2023-06-29"}

    manual = create_valid_input()
    manual["employment_periods"][0]["end"] = "2023-06-29"
    manual["work_patterns"][0]["end"] = "2023-06-29"
    manual["salary_tiers"][0]["end"] = "2023-06-29"
    manual["work_patterns"][0]["default_breaks"] = [{"start_time": "12:15:00", "end_time": "12:45:00"}]
    docs = create_valid_input()
    docs["employment_periods"][0]["end"] = "2023-06-29"
    docs["salary_tiers"][0]["end"] = "2023-06-29"
    docs["work_patterns"] = body["proposal"]["work_patterns"]

    a = client.post("/calculate", json=manual)
    b = client.post("/calculate", json=docs)
    assert a.status_code == 200 and b.status_code == 200, b.text
    sa, sb = a.json()["ssot"], b.json()["ssot"]
    assert sa["month_aggregates"] == sb["month_aggregates"]
    ot_a = sa["rights_results"]["overtime"]["total_claim"]
    ot_b = sb["rights_results"]["overtime"]["total_claim"]
    assert ot_a == ot_b


# ─── payslips ───

def test_payslip_tiers_split_on_rate_change_and_gap():
    m = [PayslipMonth("2023-01", "hourly", Decimal("30")), PayslipMonth("2023-02", "hourly", Decimal("30")),
         PayslipMonth("2023-03", "hourly", Decimal("32.3")), PayslipMonth("2023-05", "hourly", Decimal("32.3"))]
    r = derive_salary_tiers(m)
    assert [(t.tier["start"], t.tier["end"], t.tier["amount"]) for t in r.tiers] == [
        ("2023-01-01", "2023-02-28", "30"), ("2023-03-01", "2023-03-31", "32.3"),
        ("2023-05-01", "2023-05-31", "32.3")]
    assert r.missing_months == ["2023-04"]
    assert "2 תלושים" in r.tiers[0].explain
    assert all(t.tier["net_or_gross"] == "gross" for t in r.tiers)


def test_payslip_duplicate_month_with_other_rate_is_reported():
    r = derive_salary_tiers([PayslipMonth("2023-01", "monthly", Decimal("6000")),
                             PayslipMonth("2023-01", "monthly", Decimal("6500"))])
    assert len(r.tiers) == 1 and r.tiers[0].tier["amount"] == "6000"
    assert r.issues and "תעריף שונה" in r.issues[0]
