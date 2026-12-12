"""Write app/_calc_fingerprint.py before packaging the EXE (see app/calc_fingerprint.py).

Run from backend/:  poetry run python scripts/write_calc_fingerprint.py
"""

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app.calc_fingerprint import compute_from_sources  # noqa: E402

fingerprint = compute_from_sources()
if not fingerprint:
    sys.exit("calc fingerprint: source files missing")
(BACKEND / "app" / "_calc_fingerprint.py").write_text(
    '"""Generated while building the EXE (scripts/write_calc_fingerprint.py). Do not edit."""\n\n'
    f'FINGERPRINT = "{fingerprint}"\n',
    encoding="utf-8",
)
print(f"calc fingerprint: {fingerprint}")
