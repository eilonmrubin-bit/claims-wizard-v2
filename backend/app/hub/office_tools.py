"""The office's Claude tools opened from the wizard (user, 21.12.2026): the affidavit editor.

These are not programs on this computer: each is a page in the user's Claude
account (claude.ai), opened in the default browser. The links open only for the user who is
signed in to that account. Only the links listed here can be opened (never an address from a
request). Programs on this computer are registered in Settings › כלים (tools.py) instead.
"""
from __future__ import annotations

import webbrowser

# id -> claude.ai address
OFFICE_TOOLS: dict[str, str] = {
    # עורך תצהירים: page that converts a claim into an affidavit draft (Word)
    "affidavit-editor": "https://claude.ai/artifact/K8xnTufGXMfj4f3cH2obSh",
}


class UnknownTool(KeyError):
    pass


def open_office_tool(tool_id: str) -> str:
    url = OFFICE_TOOLS.get(tool_id)
    if url is None:
        raise UnknownTool(tool_id)
    webbrowser.open(url)
    return url
