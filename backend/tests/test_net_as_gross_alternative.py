"""Net/gross alternative (salary-conversion/SKILL.md §Net/gross alternative).

Case: 01.01.2023–31.12.2024, Sun–Thu 08:00–17:00, monthly 9,000 ₪ entered as net.
The claim takes 9,000 × 1.12 = 10,080 gross. The alternative is the very same case with
9,000 entered as gross: its totals must equal that run exactly.
"""

from datetime import date

from tests.test_golden_rules import run, near

S, E = date(2023, 1, 1), date(2024, 12, 31)


def _case(net):
    return run(S, E, shift=("08:00", "17:00"), amount=9000, stype="monthly", net=net,
               filing=date(2025, 6, 1), term="fired")


def test_gross_only_has_no_alternative():
    assert _case(net=False).net_as_gross_alternative is None


def test_alternative_equals_the_case_entered_as_gross():
    net, gross = _case(net=True), _case(net=False)
    alt = net.net_as_gross_alternative
    assert alt is not None
    assert alt.total_legal == net.claim_summary.total_after_deductions
    assert alt.total_alternative == gross.claim_summary.total_after_deductions
    assert alt.difference == alt.total_alternative - alt.total_legal
    assert alt.difference < 0
    gross_rows = {r.right_id: r.after_deductions for r in gross.claim_summary.per_right}
    for row in alt.per_right:
        assert row.alternative == gross_rows.get(row.right_id, 0)
    # severance follows the salary: exactly 1/1.12 of the claimed amount
    sev = next(r for r in alt.per_right if r.right_id == "severance")
    assert near(sev.alternative * 112 / 100, sev.legal)


def test_claim_summary_untouched():
    """The alternative never changes the claim itself."""
    net = _case(net=True)
    rows = {r.right_id: r.after_deductions for r in net.claim_summary.per_right}
    for row in net.net_as_gross_alternative.per_right:
        assert row.legal == rows[row.right_id]
