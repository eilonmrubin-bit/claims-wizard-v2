"""The workbook's own formulas, worked out as Excel does when the file is opened.

The appendix used to be checked by the amounts the sheets were built from, never by what their
formulas give, so a sheet could total more than the statement of claim (survey of 24.12.2026:
vacation, pension, severance contributions). build_appendix evaluates each sheet's final cell with
this module and compares it with claim_summary. It computes by design, like claim_check.py.
"""

from __future__ import annotations

import ast
import math
import re
from collections.abc import Iterable

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.cell import range_boundaries

_TOKEN = re.compile(r"(?:'([^']+)'!|([A-Za-z_\u0590-\u05FF]+)!)?(\$?[A-Z]{1,3}\$?\d+)(?::(\$?[A-Z]{1,3}\$?\d+))?(?![\w(])")
_PERCENT = re.compile(r"(\d(?:\.\d+)?)%")


class FormulaError(ValueError):
    """A formula with something this module does not know: the sheet cannot be checked."""


def _flat(args: Iterable) -> list[float]:
    out: list[float] = []
    for a in args:
        if isinstance(a, list):
            out.extend(a)
        else:
            out.append(a)
    return out


def _digits15(x: float) -> float:
    """Excel works with 15 significant digits."""
    return float(f"{x:.15g}")


def _rounddown(x: float, places: float = 0) -> float:
    k = 10 ** int(places)
    return math.trunc(_digits15(x * k)) / k


def _round(x: float, places: float = 0) -> float:
    k = 10 ** int(places)
    return math.copysign(math.floor(_digits15(abs(x) * k) + 0.5), x) / k


FUNCTIONS = {
    "SUM": lambda *a: math.fsum(_flat(a)),
    "SUBTOTAL": lambda kind, *a: math.fsum(_flat(a)),  # 9 = SUM, the only kind the files use
    "MAX": lambda *a: max(_flat(a)),
    "MIN": lambda *a: min(_flat(a)),
    "ROUNDDOWN": _rounddown,
    "ROUND": _round,
}
_BINARY = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
           ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b, ast.Pow: lambda a, b: a ** b}


class Sheets:
    """Values of a workbook's cells, each formula worked out once."""

    def __init__(self, wb: Workbook):
        self.wb = wb
        self._done: dict[tuple[str, str], float] = {}

    def cell(self, sheet: str, ref: str) -> float:
        key = (sheet, ref)
        if key not in self._done:
            self._done[key] = self._value(sheet, self.wb[sheet][ref].value)
        return self._done[key]

    def _value(self, sheet: str, v) -> float:
        if isinstance(v, str) and v.startswith("="):
            return self.formula(sheet, v[1:])
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
        return 0.0  # empty, a text or a date: Excel's SUM leaves them out

    def formula(self, sheet: str, text: str) -> float:
        """The value of a formula (without its "=") written in this sheet."""
        names: dict[str, float | list[float]] = {}
        # SUBTOTAL leaves out the cells of its range that are subtotals themselves
        subtotal = "SUBTOTAL(" in text

        def in_range(sh: str, ref: str) -> float:
            if subtotal and "SUBTOTAL(" in str(self.wb[sh][ref].value or ""):
                return 0.0
            return self.cell(sh, ref)

        def reference(m: re.Match) -> str:
            sh = m.group(1) or m.group(2) or sheet
            a, b = m.group(3).replace("$", ""), (m.group(4) or "").replace("$", "")
            name = f"ref{len(names)}"
            if b:
                c1, r1, c2, r2 = range_boundaries(f"{a}:{b}")
                names[name] = [in_range(sh, f"{get_column_letter(c)}{r}")
                               for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
            else:
                names[name] = self.cell(sh, a)
            return name

        source = _PERCENT.sub(r"(\1/100)", _TOKEN.sub(reference, text)).replace("^", "**")
        try:
            tree = ast.parse(source.strip(), mode="eval").body
        except SyntaxError as e:
            raise FormulaError(text) from e

        def work(n: ast.AST):
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
                return float(n.value)
            if isinstance(n, ast.Name) and n.id in names:
                return names[n.id]
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
                return -work(n.operand) if isinstance(n.op, ast.USub) else work(n.operand)
            if isinstance(n, ast.BinOp) and type(n.op) in _BINARY:
                return _BINARY[type(n.op)](work(n.left), work(n.right))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCTIONS:
                return FUNCTIONS[n.func.id](*(work(a) for a in n.args))
            raise FormulaError(text)

        return work(tree)
