"""Encrypt the packaged program for the public update address (see app/update_crypto.py).

Run from backend/:  poetry run python scripts/encrypt_update.py <ClaimsWizard.exe> <ClaimsWizard.update>
"""

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app import __version__  # noqa: E402
from app.update_crypto import decrypt, embedded_key, encrypt  # noqa: E402

source, target = Path(sys.argv[1]), Path(sys.argv[2])
key = embedded_key()
if key is None:
    sys.exit("app/_update_key.py is missing: run scripts/write_update_key.py first")
program = source.read_bytes()
blob = encrypt(program, key, __version__)
if decrypt(blob, key, __version__) != program:  # what the installed programs will do with it
    sys.exit("the encrypted update does not open")
target.write_bytes(blob)
print(f"{target.name}: {len(blob)} bytes")
