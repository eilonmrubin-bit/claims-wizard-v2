"""The export calculates nothing (architecture plan, step 8, 22.12.2026).

The claim, the affidavit and the Excel files read the SSOT (layer 8 `presentation` first). They may
not import a calculation module, the pipeline or the SSOT classes. The only exceptions quote the
tables of the law and the orders as they stand (a rate, a days table, an industry list); none of
them is a figure of the client. The list may only shrink: a new line here means a figure that
belongs in app/modules/presentation*.py.
"""

from tests.test_calc_isolation import APP, _imported

CALC = ("modules", "utils", "pipeline", "ssot", "ssot_io")

QUOTED_TABLES = {
    ("claim_allowances.py", "app.utils.static_data.get_static_data"),
    ("claim_docx.py", "app.modules.holidays.get_industry_rules"),
    ("claim_docx_causes.py", "app.modules.holidays.get_industry_rules"),
    ("claim_framework.py", "app.modules.pension.PENSION_RATES"),
    ("claim_framework.py", "app.utils.pension_eligibility.DAY_ONE_INDUSTRIES"),
    ("claim_framework.py", "app.utils.static_data.get_static_data"),
    ("claim_travel.py", "app.modules.travel_cost.FARE_INDUSTRIES"),
    ("claim_travel_time.py", "app.utils.static_data.get_static_data"),
    ("excel_net_gross_sources.py", "app.modules.net_to_gross.ni_rates"),
    ("excel_net_gross_sources.py", "app.modules.net_to_gross.tax_year"),
    ("rights.py", "app.modules.overtime.day_names.WEEKLY_REST_NAMES"),
    ("rights.py", "app.modules.holidays.get_industry_rules"),
    ("rights.py", "app.utils.static_data.get_static_data"),
    ("rights_travel_time.py", "app.utils.static_data.get_static_data"),
    # the days tables as they stand in the law and the orders (moved out of rights.py)
    ("rights_vacation.py", "app.modules.vacation_tables.VACATION_DAYS_TABLES"),
    ("rights_vacation.py", "app.modules.vacation_tables._lookup_table_days"),
}


def _calc_imports() -> set[tuple[str, str]]:
    out = set()
    for p in sorted((APP / "export").rglob("*.py")):
        names = {m for m in _imported(p) if m.startswith("app.") and m.split(".")[1] in CALC}
        # "from x import y" is listed as x and x.y: keep the full name only
        out |= {(p.name, m) for m in names if not any(o.startswith(m + ".") for o in names)}
    return out


def test_the_export_imports_no_calculation():
    assert _calc_imports() == QUOTED_TABLES, (
        "קוד הייצוא מייבא מודול חישוב. כל מספר של הלקוח בא מה-SSOT: יש לחשב אותו ב-app/modules/presentation*.py. "
        "שורה שכבר לא נחוצה יש למחוק מהרשימה.")
