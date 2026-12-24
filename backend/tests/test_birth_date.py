"""Workers who started under 18 (user, 24.12.2026): the optional full birth date and its one reader."""
import copy
from datetime import date

import pytest

from app.required_inputs import missing_required
from app.ssot_io.read_input import read_ssot_input
from app.utils.age import worker_birthday
from tests.qa_cases import REGRESSION_CASES

MINOR = next(c for c in REGRESSION_CASES if c["case_metadata"]["case_name"] == "started at 13-14, birth year only")


def test_birthday_is_the_full_date_or_1_january():
    assert worker_birthday(2006, date(2006, 6, 1)) == date(2006, 6, 1)
    assert worker_birthday(2006) == date(2006, 1, 1)
    assert worker_birthday(0) is None and worker_birthday(None) is None


@pytest.mark.parametrize("entered,birth_date,year", [
    ("2006-06-01", date(2006, 6, 1), 2006), (None, None, 2006), ("", None, 2006),
    ("2005-06-01", date(2005, 6, 1), 2005),  # the date decides, the year follows it
])
def test_read(entered, birth_date, year):
    case = copy.deepcopy(MINOR)
    case["personal_details"]["birth_date"] = entered
    p = read_ssot_input(case).personal_details
    assert (p.birth_date, p.birth_year) == (birth_date, year)


def test_a_minor_is_not_refused():
    assert missing_required(MINOR) == []
