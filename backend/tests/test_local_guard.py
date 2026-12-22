"""The local server answers only the program's own window (see main.local_only)."""

from fastapi.testclient import TestClient

from app.main import app, is_local_request

client = TestClient(app)


def test_own_window_passes():
    assert is_local_request("127.0.0.1:8765", None)
    assert is_local_request("127.0.0.1:8765", "http://127.0.0.1:8765")
    assert is_local_request("localhost:8000", "http://localhost:5173")  # Vite dev server
    assert client.get("/health").status_code == 200


def test_dns_rebinding_host_is_refused():
    assert not is_local_request("evil.example:8765", None)
    r = client.get("/cases/list", headers={"Host": "evil.example:8765"})
    assert r.status_code == 403


def test_other_site_origin_is_refused():
    assert not is_local_request("127.0.0.1:8765", "https://evil.example")
    assert not is_local_request("127.0.0.1:8765", "null")
    r = client.post("/preferences/reset", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_export_cell_typed_text_is_not_a_formula():
    from openpyxl import Workbook
    from app.export.layout import parties_cell
    ws = Workbook().active
    parties_cell(ws["A1"], "=HYPERLINK(\"http://x\") נ' Y")
    assert ws["A1"].data_type == "s"


def _ctx(eff: str, end: str, filing: str):
    from app.export.layout import Ctx
    ssot = {
        "input": {"filing_date": filing, "employment_periods": [{"start": "2015-01-01", "end": end}]},
        "claim_summary": {"per_right": []},
        "limitation_results": {"windows": [{
            "type_id": "vacation", "type_name": "התיישנות חופשה", "base_window_start": eff,
            "effective_window_start": eff, "freeze_periods_applied": [],
        }]},
    }
    return Ctx(ssot, lambda *a: None)


def test_excel_vacation_period_ends_with_the_work():
    line = _ctx("2021-01-01", "2024-06-30", "2026-12-01").lim_line("vacation")
    assert "ועד סיום העבודה 30.06.2024" in line


def test_excel_vacation_lapsed_is_said_plainly():
    line = _ctx("2022-01-01", "2021-12-31", "2026-06-01").lim_line("vacation")
    assert "התיישנה" in line and "01.01.2022" not in line


def test_every_endpoint_is_behind_the_guard():
    """All the routers (app/api, the hub, the cases folder), not only those in main.py."""
    operations = [(m, p) for p, ms in app.openapi()["paths"].items() for m in ms]
    assert len(operations) > 60  # all the routers are loaded (67 after the code backup endpoints went, 22.12.2026)
    for method, path in operations:
        r = client.request(method, path.replace("{", "").replace("}", ""), headers={"Host": "evil.example"})
        assert r.status_code == 403, (method, path)
