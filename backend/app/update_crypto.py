"""Encryption of the published update file (AES-256-GCM).

The update address is public, but the program holds office material, so what is published
there is encrypted. The key is a secret of the source repository (UPDATE_KEY), written into
the packaged program by scripts/write_update_key.py, so only an installed program opens it.
The version is authenticated too: a file published under another version is refused.
"""

import base64
import os

MAGIC = b"CWUPD1\n"
KEY_BYTES = 32
NONCE_BYTES = 12


def parse_key(text: str) -> bytes:
    """The key from its base64 text. Raises ValueError when it is not a 32-byte key."""
    key = base64.b64decode(text.strip(), validate=True)
    if len(key) != KEY_BYTES:
        raise ValueError("UPDATE_KEY must be 32 bytes in base64")
    return key


def embedded_key() -> bytes | None:
    """The key packaged with the program; None from source or in a build without one."""
    try:
        from ._update_key import KEY  # written while building the EXE
    except ImportError:
        return None
    return parse_key(KEY)


def encrypt(program: bytes, key: bytes, version: str) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = os.urandom(NONCE_BYTES)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, program, version.encode())


def decrypt(blob: bytes, key: bytes, version: str) -> bytes:
    """The program inside the update file. Raises ValueError when it is damaged or not ours."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    body = len(MAGIC) + NONCE_BYTES
    if not blob.startswith(MAGIC) or len(blob) <= body:
        raise ValueError("קובץ העדכון אינו תקין")
    try:
        return AESGCM(key).decrypt(blob[len(MAGIC):body], blob[body:], version.encode())
    except InvalidTag:
        raise ValueError("קובץ העדכון אינו תקין") from None
