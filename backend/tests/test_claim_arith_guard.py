"""The claim generator may not gain new arithmetic without review (tests/claim_arith_guard.py)."""

import json
from pathlib import Path

from tests.claim_arith_guard import BASELINE, _counts, current, new_arithmetic


def test_no_new_arithmetic_in_the_claim_generator():
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    added = new_arithmetic(base, current())
    assert not added, (
        "קוד כתב התביעה מחשב מספרים חדשים. כל מספר בכתב התביעה בא מה-SSOT; אם החשבון רק מסדר את "
        "הנתונים להצגה, יש לבדוק זאת ולעדכן את קובץ הבסיס (python -m tests.claim_arith_guard --update):\n"
        + "\n".join(added))


def test_the_guard_sees_a_new_computation(tmp_path: Path):
    """A function that multiplies a salary by months is counted; text and index arithmetic are not."""
    src = tmp_path / "claim_x.py"
    src.write_text(
        "def f(sal, months, i):\n"
        "    label = 'a' + 'b'\n"
        "    j = i + 1\n"
        "    return sal * months\n", encoding="utf-8")
    assert _counts(src) == {"f": 1}
    assert new_arithmetic({"claim_x.py": {}}, {"claim_x.py": {"f": 1}}) == ["claim_x.py: f: 0 → 1"]
