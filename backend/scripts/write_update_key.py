"""Write app/_update_key.py from the UPDATE_KEY secret before packaging the EXE (see app/update_crypto.py).

Run from backend/:  poetry run python scripts/write_update_key.py
"""

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app.update_crypto import parse_key  # noqa: E402

key = os.environ.get("UPDATE_KEY", "").strip()
try:
    parse_key(key)
except ValueError:
    sys.exit("UPDATE_KEY is missing or is not 32 bytes in base64")
(BACKEND / "app" / "_update_key.py").write_text(
    f'"""Generated while building the EXE (scripts/write_update_key.py). Never commit."""\n\nKEY = "{key}"\n',
    encoding="utf-8",
)
print("update key: written")
