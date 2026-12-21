"""The office's Claude tools on the home screen's tool shelf (user, 21.12.2026).

These are not programs on this computer: each is a page or a project in the user's Claude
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
    # מחולל כתבי טענות: page that fills a pleading type and downloads Word
    "pleadings-generator": "https://claude.ai/artifact/AqD5zxHb3GvQUBVLQLJ3a3",
    # ניתוח תיק and צ'אט קליטת לקוחות are Claude projects: their own addresses are not known
    # yet, so the list of the account's projects opens
    "case-analysis": "https://claude.ai/projects",
    "intake-chat": "https://claude.ai/projects",
}


class UnknownTool(KeyError):
    pass


def open_office_tool(tool_id: str) -> str:
    url = OFFICE_TOOLS.get(tool_id)
    if url is None:
        raise UnknownTool(tool_id)
    webbrowser.open(url)
    return url
