"""Amounts per group of defendants by period (claim_split, user 15.12.2026)."""

from app.export import claim_split as S
from app.export.claim_docx import Ctx
from tests.test_claim_export import _computed_ssot

RANGE = dict(employment_periods=[{"id": "ep1", "start": "2020-01-01", "end": "2023-06-30"}],
             work_patterns=[{"id": "wp1", "start": "2020-01-01", "end": "2023-06-30", "work_days": [0, 1, 2, 3, 4],
                             "default_shifts": [{"start_time": "07:00:00", "end_time": "17:00:00"}],
                             "default_breaks": [{"start_time": "12:00:00", "end_time": "12:30:00"}]}],
             salary_tiers=[{"id": "st1", "start": "2020-01-01", "end": "2023-06-30", "amount": "40",
                            "type": "hourly", "net_or_gross": "gross"}],
             filing_date="2023-09-01")
PERIODS = {"defendant_periods": [{"start": "2020-01-01", "end": "2021-12-31", "defendants": [0, 1]},
                                 {"start": "2022-01-01", "end": "2023-06-30", "defendants": [0, 1, 2]}]}


def _ctx(**kw):
    return Ctx(_computed_ssot(termination_reason="fired", **RANGE, **kw))


def test_segments_add_up_to_the_claimed_amount():
    c = _ctx()
    for rid in c.per_right:
        if rid == "severance":  # spread by the monthly base only: shares, not amounts
            assert S.segments(c, rid)
            continue
        total = sum(v for _, _, v in S.segments(c, rid))
        assert abs(total - float(c.per_right[rid]["after_limitation"])) < 0.05, rid


def test_groups_overlap_and_never_exceed_the_amount():
    c = _ctx()
    rs = S.ranges(PERIODS)
    amount = c.amount("overtime")
    g = S.groups(c, "overtime", [0, 1, 2], rs, amount)
    assert g[0] == ([0, 1], round(amount, 2))  # employed the whole time
    assert g[1][0] == [2] and 0 < g[1][1] < amount  # only the last period


def test_no_ranges_one_line_for_all():
    c = _ctx()
    assert S.groups(c, "overtime", [0, 1, 2], [], c.amount("overtime")) is None


def test_notice_from_the_last_days_defendants_and_section_26_from_all():
    c = _ctx()
    rs = S.ranges({"defendant_periods": [{"start": "2020-01-01", "end": "2021-12-31", "defendants": [0]},
                                         {"start": "2022-01-01", "end": "2023-06-30", "defendants": [1]}]})
    assert S.groups(c, "prior_notice", [0, 1], rs, 1000.0) == [([1], 1000.0)]
    assert S.groups(c, "section_26", [0, 1], rs, 5000.0) is None


SPLIT_PARTIES = {
    "defendant_details": {"name": "א.ב. אלומיניום בע\"מ", "id_number": "515000000", "address": "חולון"},
    "additional_defendants": [
        {"name": "יוסי כהן", "id_number": "012345678", "address": "ראשון לציון", "role": "owner"},
        {"name": "ג.ד. אירועים בע\"מ", "id_number": "516000000", "address": "ראשון לציון", "role": "employer"}],
}


def _claim_text(periods):
    from tests.test_claim_export import _export, _paragraphs
    s = _computed_ssot(termination_reason="fired", **RANGE, **SPLIT_PARTIES,
                       claim_document={"defendant_periods": periods})
    return [p for p in _paragraphs(_export(s)) if p.strip()]


def test_claim_shows_amounts_per_defendant_group():
    ps = _claim_text(PERIODS["defendant_periods"])
    assert any(p.startswith("מאת הנתבעים 1 ו-2:") for p in ps)
    assert any(p.startswith("מאת הנתבעת 3:") for p in ps)
    assert "סכומים אלה חופפים." in ps


def test_claim_without_periods_has_no_split_lines():
    ps = _claim_text([])
    assert not any(p.startswith("מאת הנתבע") for p in ps)
    assert "סכומים אלה חופפים." not in ps


def test_parse_defendant_periods_drops_bad_rows():
    from app.ssot_io.read_claim import parse_defendant_periods
    assert parse_defendant_periods([
        {"start": "2022-01-01", "end": "2021-01-01", "defendants": [0]},  # reversed
        {"start": "x", "end": "2021-01-01", "defendants": [0]},  # bad date
        {"start": "2020-01-01", "end": "2021-01-01", "defendants": []},  # nobody
        {"start": "2020-01-01", "end": "2021-01-01", "defendants": [1, 0, 1]},
    ]) == [{"start": "2020-01-01", "end": "2021-01-01", "defendants": [0, 1]}]
    assert parse_defendant_periods(None) == []
