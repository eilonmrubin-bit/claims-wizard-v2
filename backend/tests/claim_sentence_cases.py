"""Cases that between them print every sentence the editor of the claim's wording shows
(app/export/templates/claim_sentences.json): plain ones, each for the rare facts its sentences need, and
generated ones. A new sentence: add a case here that prints it (tests/test_claim_sentences.py)."""

from tests.qa_cases import REGRESSION_CASES, _net_case, _period_case, make_case
from tests.test_affidavit import _varied

_LODGING = {"periods": [{"id": "lp1", "start": "2023-01-01", "end": "2024-12-31", "pattern_type": "weekly",
                         "cycle_weeks": 1, "visit_groups": [{"id": "vg1", "nights_per_visit": 4, "count": 1}]}]}


def _case(claim: dict | None = None, make=_period_case, **kw) -> dict:
    c = make(kw.pop("start", "2023-01-01"), kw.pop("end", "2024-12-31"), **kw)
    c["claim_document"].update(claim or {})
    return c


def _person(c: dict, **kw) -> dict:
    c["personal_details"].update(kw)
    return c


def _global(c: dict) -> dict:
    c["salary_tiers"][0]["is_global"] = True
    return c


def _two_wages(c: dict, first: str, second: str) -> dict:
    t = c["salary_tiers"][0]
    c["salary_tiers"] = [{**t, "amount": first, "end": "2023-12-31"}, {**t, "id": "st1", "amount": second, "start": "2024-01-01"}]
    return c


def _long_days(c: dict) -> dict:
    c["work_patterns"][0]["default_shifts"] = [{"start_time": "07:00:00", "end_time": "17:00:00"}]
    return c


SPECIAL = [
    _case({"work_permit": "bought"}, termination_reason="other_stop", end="2023-10-07"),
    _case({"work_permit": "with"}, termination_reason="other_stop", end="2023-10-07"),
    _case({"work_permit": "bought"}, termination_reason="fired", end="2023-10-07"),
    _case({"work_permit": "with"}, termination_reason="fired", end="2023-10-07"),
    *[_case({"resignation_reason": x}, termination_reason="resigned_as_fired")
      for x in ("wage_withholding", "pay_cut", "no_payslips", "humiliation")],
    _case({"no_prior_notice": False}, start="2020-01-01"),
    _case({"manual_items": {"unpaid_wages": 4000}}),
    _case({"hours_full_version": "עבד עד השעה 20:00"}),
    *[_case({"lodging_place": x}, industry="construction", lodging_input=_LODGING)
      for x in ("sites", "employer_apartment", "own_apartment")],
    _long_days(_case(wage_type="hourly", wage=60)),
    _long_days(_case(wage_type="daily", wage=500)),
    _long_days(_global(_case(wage_type="daily", wage=500))),
    _global(_case(wage_type="daily", wage=500)),
    _case(wage_type="daily", wage=500),
    _two_wages(_long_days(_case(wage_type="hourly")), "60", "70"),
    _two_wages(_case(), "7000", "8000"),
    # below the order's tariff, not below the minimum: the grade rises after three years in the industry
    _case(industry="construction", wage_type="hourly", wage=30, start="2020-01-01", end="2022-10-31",
          seniority_input={"method": "prior_plus_pattern", "prior_months": 24}),
    _case(industry="construction", wage_type="hourly", wage=30, start="2020-01-01", end="2022-10-31",
          seniority_input={"method": "prior_plus_pattern", "prior_months": 35}),
    _case(industry="construction", wage_type="hourly", wage=50, seniority_input={"method": "prior_plus_pattern", "prior_months": 60}),
    _case(make=_net_case, wage_type="hourly", wage=60),
    _person(_case(make=_net_case, wage_type="hourly", wage=60), net_to_gross_method="fixed_12"),
    _person(_case(make=_net_case), net_to_gross_method="fixed_12"),
    _person(_case(industry="construction", wage_type="hourly", wage="60", start="2020-01-01"), net_to_gross_method="fixed_12"),
    _person(_case({"payslips": "received", "work_permit": "with"}, industry="construction",
                  deductions_input={"severance": 1000, "pension": 1000}), worker_status="palestinian"),
    {**_case(), "additional_defendants": [{"name": "ישראל ישראלי", "id_number": "000000026", "role": "owner", "kind": "person", "gender": "male"}]},
    {**_case(), "additional_defendants": [{"name": "דוגמה כוח אדם בע\"מ", "id_number": "000000026", "role": "manpower"}]},
]

GENERATED: list[tuple[str, int]] = [
    ("make", 157), ("varied", 3), ("make", 2), ("make", 15), ("make", 38), ("make", 20), ("make", 41), ("make", 50),
    ("make", 16), ("make", 19), ("make", 31), ("make", 37), ("regression", 12), ("varied", 0),
]

_MAKERS = {"make": make_case, "varied": _varied, "regression": lambda i: REGRESSION_CASES[i]}


def cases() -> list[dict]:
    return SPECIAL + [_MAKERS[k](i) for k, i in GENERATED]
