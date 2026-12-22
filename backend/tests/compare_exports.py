"""Before/after comparison of everything the program shows, over generated and regression cases.

The architecture alignment plan (user, 21.12.2026) moves every number of the claim, the Excel appendix
and the results screen into SSOT layer 8. Each step must leave the output identical; a difference is
fixed but flagged and reported to the user at once (case, line before, line after).

    python -m tests.compare_exports dump before.json [--cases 400] [--jobs 4]
    python -m tests.compare_exports diff before.json after.json

dump: for every case, the calculation's claim_summary, the claim's paragraphs, and the cell values of
the Excel appendix and the detailed Excel (fixed date, so a run on another day compares too).
diff: prints every difference, grouped by case; exit code 1 when there is any.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from datetime import date

FIXED_TODAY = date(2026, 12, 21)


def _cells(data: bytes) -> dict[str, dict[str, str]]:
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(data))
    out: dict[str, dict[str, str]] = {}
    for ws in wb.worksheets:
        out[ws.title] = {
            c.coordinate: str(c.value)
            for row in ws.iter_rows() for c in row if c.value is not None
        }
    return out


def _paras(data: bytes) -> list[str]:
    from app.export.claim_docx import _load, doc_paragraphs, para_text
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root, _ = _load(z.read("word/document.xml").decode("utf-8"))
    return [para_text(p) for p in doc_paragraphs(root)]


def _one(client, case: dict) -> dict | None:
    from app.export.claim_docx import build_claim_docx_checked
    from app.export.excel_appendix import build_appendix
    r = client.post("/calculate", json=case)
    if r.status_code == 400:
        return None
    r.raise_for_status()
    ssot = r.json()["ssot"]
    claim, _ = build_claim_docx_checked(ssot)
    appendix, _ = build_appendix(ssot, today=FIXED_TODAY)
    detailed, _ = build_appendix(ssot, today=FIXED_TODAY, kind="detailed")
    return {
        "claim_summary": ssot.get("claim_summary"),
        "claim": _paras(claim),
        "appendix": _cells(appendix),
        "detailed": _cells(detailed),
    }


def _all_cases(n_cases: int) -> dict[str, dict]:
    from tests.qa_cases import REGRESSION_CASES, make_case
    cases = {f"generated:{i}": make_case(i) for i in range(n_cases)}
    return cases | {f"regression:{c['case_metadata']['case_name']}": c for c in REGRESSION_CASES}


def _dump_part(args: tuple[int, int, int]) -> dict[str, dict | None]:
    """Every jobs-th case, starting at part (runs in its own process)."""
    from fastapi.testclient import TestClient
    from app.main import app
    n_cases, part, jobs = args
    client = TestClient(app)
    return {k: _one(client, case) for k, case in list(_all_cases(n_cases).items())[part::jobs]}


def dump(path: str, n_cases: int, jobs: int = 1) -> None:
    if jobs > 1:
        from multiprocessing import get_context
        with get_context("spawn").Pool(jobs) as pool:
            parts = pool.map(_dump_part, [(n_cases, i, jobs) for i in range(jobs)])
    else:
        parts = [_dump_part((n_cases, 0, 1))]
    done = {k: v for p in parts for k, v in p.items()}
    out = {k: done[k] for k in _all_cases(n_cases)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, default=str)
    print(f"{len(out)} cases → {path}")


def _diff_list(a: list[str], b: list[str]) -> list[str]:
    import difflib
    return [
        ln for ln in difflib.unified_diff(a, b, "לפני", "אחרי", lineterm="", n=0)
        if not ln.startswith(("---", "+++", "@@"))
    ]


def _diff_cells(a: dict, b: dict) -> list[str]:
    out = []
    for sheet in sorted(set(a) | set(b)):
        sa, sb = a.get(sheet), b.get(sheet)
        if sa is None or sb is None:
            out.append(f"גיליון {sheet}: {'נוסף' if sa is None else 'נמחק'}")
            continue
        for cell in sorted(set(sa) | set(sb)):
            if sa.get(cell) != sb.get(cell):
                out.append(f"{sheet}!{cell}: לפני {sa.get(cell)!r} | אחרי {sb.get(cell)!r}")
    return out


def diff(path_a: str, path_b: str) -> int:
    with open(path_a, encoding="utf-8") as f:
        a = json.load(f)
    with open(path_b, encoding="utf-8") as f:
        b = json.load(f)
    n_bad = 0
    for k in sorted(set(a) | set(b)):
        ca, cb = a.get(k), b.get(k)
        if ca == cb:
            continue
        n_bad += 1
        print(f"=== {k}")
        if ca is None or cb is None:
            print("  התיק חושב רק באחת הריצות")
            continue
        if ca["claim_summary"] != cb["claim_summary"]:
            print("  סיכום התביעה השתנה")
        for ln in _diff_list(ca["claim"], cb["claim"]):
            print(f"  כתב תביעה {ln}")
        for part in ("appendix", "detailed"):
            for ln in _diff_cells(ca[part], cb[part]):
                print(f"  {'נספח' if part == 'appendix' else 'פירוט'} {ln}")
    print(f"{n_bad} תיקים עם הבדל מתוך {len(set(a) | set(b))}")
    return 1 if n_bad else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dump")
    d.add_argument("out")
    d.add_argument("--cases", type=int, default=400)
    d.add_argument("--jobs", type=int, default=1, help="processes to run side by side")
    c = sub.add_parser("diff")
    c.add_argument("a")
    c.add_argument("b")
    args = p.parse_args(argv)
    if args.cmd == "dump":
        dump(args.out, args.cases, args.jobs)
        return 0
    return diff(args.a, args.b)


if __name__ == "__main__":
    sys.exit(main())
