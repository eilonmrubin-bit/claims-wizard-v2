"""Training fund toggle of a new client, by industry (training-fund/SKILL.md §Toggle)."""

import re
from pathlib import Path

import pytest

from app.new_client import industry_training_fund, right_toggles
from app.questionnaire_import import build_input

FRONTEND = Path(__file__).resolve().parents[2] / "frontend/src/app"
ON = {"construction", "cleaning", "agriculture", "gardening"}
OFF = {"general", "metal", "wood", "wood_large", "garages", "halls", "unknown", None}


def test_on_only_where_the_order_sets_a_personal_rate():
    assert all(map(industry_training_fund, ON)) and not any(map(industry_training_fund, OFF))


@pytest.mark.parametrize("industry", sorted(ON | {"general", "metal", "wood", "garages", "halls"}))
def test_imported_questionnaire(industry):
    inp = build_input({"q": 1, "a": {"industry": industry}})
    assert inp["industry"] == industry
    assert inp["right_toggles"]["training_fund"]["enabled"] is (industry in ON)


def test_the_form_has_the_same_rule_and_the_same_rights():
    section = (FRONTEND / "sections/SettingsSection.tsx").read_text(encoding="utf-8")
    listed = re.search(r"hasTrainingFund = \[([^\]]*)\]", section).group(1)
    assert set(re.findall(r"'(\w+)'", listed)) == ON
    helpers = (FRONTEND / "helpers.ts").read_text(encoding="utf-8")
    block = re.search(r"right_toggles: \{(.*?)\n  \},", helpers, re.S).group(1)
    form = {k: v == "true" for k, v in re.findall(r"(\w+): \{ enabled: (\w+) \}", block)}
    assert {k: v["enabled"] for k, v in right_toggles("general").items()} == form
