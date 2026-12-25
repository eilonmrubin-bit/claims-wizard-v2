"""The permanent edge-case bank (edge_bank.py) against what must hold in every case (edge_checks.py).

EDGE_CASES sets how many cases run with all their documents (default 60; the release workflow runs
600). They are spread over the bank: the first cases set one field each, later ones combine up to
twelve. By hand, thousands at a time: python -m tests.edge_run --cases 5000
"""

import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.edge_bank import FACETS, SINGLES, edge_case
from tests.edge_checks import problems, waiting

N_CASES = int(os.environ.get("EDGE_CASES", "60"))
# half of the cases set one field, half combine several
HALF = N_CASES // 2
SPREAD = sorted({i * len(SINGLES) // HALF for i in range(HALF)} | {len(SINGLES) + i for i in range(N_CASES - HALF)})
client = TestClient(app)


def _new(i: int, documents: bool) -> list[str]:
    case = edge_case(i)
    return [p for p in problems(client, case, documents) if not waiting(case, p)]


@pytest.mark.parametrize("i", SPREAD)
def test_edge_case_with_its_documents(i):
    assert _new(i, documents=True) == [], edge_case(i)["case_metadata"]["case_name"]


@pytest.mark.parametrize("facet", FACETS)
def test_every_edge_value_is_calculated(facet):
    """Each value of the field alone, without the documents."""
    found = {v: p for n, ((f, v),) in enumerate(SINGLES) if f == facet and (p := _new(n, documents=False))}
    assert found == {}
