"""Run the edge bank (edge_bank.py) outside pytest, as many cases as wanted.

    python -m tests.edge_run --cases 5000 --jobs 4 [--from 0] [--no-documents] [--out found.json]

Prints the problems grouped by kind, each with the smallest case that shows it (fewest fields set).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from collections import defaultdict


def _part(args: tuple[list[int], bool, bool]) -> dict[int, list[str]]:
    os.environ["CLAIMS_WIZARD_HUB_DIR"] = tempfile.mkdtemp()
    from fastapi.testclient import TestClient

    from app.main import app
    from tests.edge_bank import edge_case
    from tests.edge_checks import problems, waiting
    numbers, documents, everything = args
    client = TestClient(app)
    out = {}
    for i in numbers:
        case = edge_case(i)
        if found := [p for p in problems(client, case, documents) if everything or not waiting(case, p)]:
            out[i] = found
    return out


def kind_of(problem: str) -> str:
    """The problem without its own figures, dates and quoted text."""
    return re.sub(r"[-\d][\d,.\-:]*", "#", re.sub(r"'[^']*'", "'…'", problem))[:110]


def main() -> int:
    from tests.edge_bank import chosen_for
    p = argparse.ArgumentParser()
    p.add_argument("--cases", type=int, default=1000)
    p.add_argument("--from", type=int, default=0, dest="first")
    p.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    p.add_argument("--no-documents", action="store_true", help="the calculation and the screen only (about 8 times faster)")
    p.add_argument("--all", action="store_true", help="also the differences that wait for the user (edge_checks.WAITING)")
    p.add_argument("--out", help="write every problem to this JSON file")
    a = p.parse_args()
    numbers = list(range(a.first, a.first + a.cases))
    parts = [(numbers[k:k + 25], not a.no_documents, a.all) for k in range(0, len(numbers), 25)]
    from multiprocessing import get_context
    found: dict[int, list[str]] = {}
    with get_context("spawn").Pool(a.jobs) as pool:
        for part in pool.imap_unordered(_part, parts):
            found |= part
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump({str(i): {"case": chosen_for(i), "problems": x} for i, x in sorted(found.items())}, f, ensure_ascii=False, indent=1)
    kinds: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for i, xs in found.items():
        for x in xs:
            kinds[kind_of(x)].append((i, x))
    for kind, xs in sorted(kinds.items(), key=lambda k: -len({i for i, _ in k[1]})):
        i, example = min(xs, key=lambda x: (len(chosen_for(x[0])), x[0]))
        print(f"[{len({i for i, _ in xs})}] {example}\n      תיק {i}: {chosen_for(i)}")
    print(f"{len(found)} תיקים עם בעיה מתוך {len(numbers)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
