"""Protection layer of the hub: only the wizard's own screens may call /hub.

The wizard's own screens are pages served by this server. Browsers mark their requests
"Sec-Fetch-Site: same-origin", which no other website can produce (the server-wide guard in
main.is_local_request already refuses other sites by Host and Origin). Anything else gets 401.

Other programs do not read the wizard's clients or library (user, 21.12.2026: the tool shelf,
tool keys and access log were removed).
"""

from __future__ import annotations

WIZARD = "wizard"


class AccessDenied(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def identify(headers) -> str:
    """The caller: the wizard's own screens, or AccessDenied."""
    if headers.get("sec-fetch-site") == "same-origin":
        return WIZARD
    raise AccessDenied(401, "הבקשה מותרת רק ממסכי אשף התביעות.")
