"""Structural guard for the claim generator (user, 21.12.2026: "האם לא ניתן לחסום זאת בעתיד?").

The bugs of 21.12.2026 came from the claim generator working out figures (months, bases) on its own
instead of reading them from the calculation (SSOT). The rule: the claim code takes its figures
from the SSOT; arithmetic there only lays them out (rows by salary and job scope, a month's share
inside the claim period, totals of printed lines).

This module counts the arithmetic (* / + - //, +=, sum()) in every function of app/export (the
claim, the affidavit and the Excel files; since 22.12.2026, architecture plan step 8), leaving out
string building and the checker itself. The counts are frozen
in tests/data/claim_arith_baseline.json. test_claim_arith_guard fails when a function gains
arithmetic or a new function does arithmetic: the change must then be reviewed (does the figure
come from the SSOT?) and the baseline updated on purpose with
    python -m tests.claim_arith_guard --update
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT / "app" / "export"
BASELINE = Path(__file__).resolve().parent / "data" / "claim_arith_baseline.json"
SKIP = {"claim_check.py", "claim_check_arith.py", "excel_check.py"}  # the checkers compute by design
OPS = (ast.Mult, ast.Div, ast.Add, ast.Sub, ast.FloorDiv)


def _is_text(n: ast.AST) -> bool:
    return isinstance(n, ast.JoinedStr) or (isinstance(n, ast.Constant) and isinstance(n.value, str))


def _is_small_int(n: ast.AST) -> bool:
    """i + 1, len(x) - 1: index arithmetic, not a figure."""
    return isinstance(n, ast.Constant) and isinstance(n.value, int) and not isinstance(n.value, bool) and abs(n.value) <= 2


def _counts(path: Path) -> dict[str, int]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: dict[str, int] = {}

    def visit(node: ast.AST, scope: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                visit(child, f"{scope}.{child.name}" if scope else child.name)
                continue
            n = 0
            if isinstance(child, ast.BinOp) and isinstance(child.op, OPS):
                if not (_is_text(child.left) or _is_text(child.right)
                        or _is_small_int(child.left) or _is_small_int(child.right)):
                    n = 1
            elif isinstance(child, ast.AugAssign) and isinstance(child.op, OPS):
                if not (_is_text(child.value) or _is_small_int(child.value)):
                    n = 1
            elif isinstance(child, ast.Call) and getattr(child.func, "id", None) == "sum":
                n = 1
            if n:
                out[scope or "<module>"] = out.get(scope or "<module>", 0) + n
            visit(child, scope)

    visit(tree, "")
    return out


def current() -> dict[str, dict[str, int]]:
    return {p.name: _counts(p) for p in sorted(EXPORT.glob("*.py")) if p.name not in SKIP}


def new_arithmetic(base: dict, now: dict) -> list[str]:
    out = []
    for f, funcs in now.items():
        for fn, n in funcs.items():
            was = base.get(f, {}).get(fn, 0)
            if n > was:
                out.append(f"{f}: {fn}: {was} → {n}")
    return out


if __name__ == "__main__" and "--update" in sys.argv:
    BASELINE.write_text(json.dumps(current(), ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("baseline updated:", BASELINE)
