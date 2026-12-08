"""Reference page data mirrors the values the calculation uses."""

from app.modules.pattern_translator import WEEKS_PER_MONTH
from app.reference import build_reference
from app.utils.static_data import get_static_data


def _all_values(ref):
    return [row["value"] for s in ref["sections"] for row in s["rows"]]


def test_every_section_has_rows():
    ref = build_reference()
    assert ref["sections"]
    for section in ref["sections"]:
        assert section["rows"], section["key"]


def test_values_come_from_settings_and_code():
    ref = build_reference()
    values = " | ".join(_all_values(ref))
    ot = get_static_data().settings.ot_config
    assert f"{ot.weekly_cap.normalize():f} שעות בשבוע" in values
    assert f"{WEEKS_PER_MONTH.normalize():f} שבועות בחודש" in values
