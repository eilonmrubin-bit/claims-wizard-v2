"""Sending the intake questionnaire to a client on WhatsApp (שאלונים חדשים › שליחת שאלון ללקוח).

The user types the client's phone; WhatsApp opens a chat with the client and an Arabic message
that explains what to do. When the questionnaire has a web address (settings: page_url) the
message carries the link. Otherwise the wizard writes the client's questionnaire file
(Documents › אשף התביעות › שאלון ללקוח) and shows it in its folder, to drag into the chat.

The office WhatsApp numbers the client sends the answers to are kept only in this computer's
settings (the hub folder), never in the repository: the repository is public.
"""

from __future__ import annotations

import re
import urllib.request
import webbrowser
from typing import Any
from urllib.parse import quote, urlencode

from . import questionnaire_summary, winpaths
from .hub.jsonfile import read_json, write_json
from .hub.paths import hub_file
from .questionnaire_inbox import SETTINGS_FILE, InboxError

CLIENT_FILE = "استبيان - للزبون.html"
CLIENT_FOLDER = "שאלון ללקוח"
MAX_NUMBERS = 3
# The public page (.github/workflows/pages.yml); used until the user sets another address
DEFAULT_PAGE = "https://eilonmrubin-bit.github.io/claims-wizard-v2/"
# Palestinian mobile networks (Jawwal 059, Ooredoo 056): international code 970; other 0... = Israel
_PALESTINIAN = ("059", "056")


def _settings() -> dict:
    data = read_json(hub_file(SETTINGS_FILE))
    return data if isinstance(data, dict) else {}


def international(phone: Any) -> str:
    """A phone number as WhatsApp wants it: digits with the country code, no leading zero."""
    digits = re.sub(r"\D", "", phone) if isinstance(phone, str) else ""
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0"):
        digits = ("970" if digits.startswith(_PALESTINIAN) else "972") + digits[1:]
    return digits if 10 <= len(digits) <= 15 else ""


def get() -> dict:
    data = _settings()
    send = [r for r in data.get("send") or [] if isinstance(r, dict) and r.get("to")]
    url = data.get("page_url", DEFAULT_PAGE)
    return {"send": send[:MAX_NUMBERS], "page_url": url if isinstance(url, str) else DEFAULT_PAGE}


def page_is_up(url: str) -> bool:
    """The web page answers (a client must never get a dead link); no client data is sent."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=4) as r:
            return 200 <= r.status < 400
    except (OSError, ValueError):
        return False


def put(body: Any) -> dict:
    if not isinstance(body, dict):
        raise InboxError("הגדרות השליחה שגויות.")
    send = []
    for row in (body.get("send") or [])[:MAX_NUMBERS]:
        if not isinstance(row, dict) or not str(row.get("to") or "").strip():
            continue
        to = international(str(row.get("to")))
        if not to:
            raise InboxError(f"מספר הוואטסאפ \"{row.get('to')}\" לא תקין.")
        name = " ".join(str(row.get("ar") or "").split())[:40]
        send.append({"to": to, "ar": name or "المكتب", "he": name or "המשרד"})
    url = str(body["page_url"] if "page_url" in body else get()["page_url"] or "").strip()
    if url and not re.fullmatch(r"https://[^\s\"'<>]{4,300}", url):
        raise InboxError("כתובת דף השאלון צריכה להתחיל ב-https://.")
    data = _settings()
    data.update({"format": 1, "send": send, "page_url": url})
    write_json(hub_file(SETTINGS_FILE), data)
    return get()


def client_page(send: list[dict]) -> str:
    """The client's questionnaire as one HTML file: Arabic, the client's questions, and one
    WhatsApp button per office number (same as questionnaire/build_offline.py --client)."""
    html = questionnaire_summary.page(client=True, send=send)
    if html is None:
        raise InboxError("דף השאלון לא נמצא בהתקנה.")
    return html


def page_link(url: str, send: list[dict]) -> str:
    """The web questionnaire with the office numbers in the address (the page reads ?send=)."""
    if not send:
        return url
    value = ",".join(f"{r['to']}~{r['ar']}" for r in send)
    sep = "&" if "?" in url else "?"
    return url + sep + urlencode({"send": value}, quote_via=quote)


def message(link: str) -> str:
    if link:
        return ("مرحبا، هاد استبيان من مكتب المحامي. افتح الرابط وجاوب على الأسئلة، "
                "وبالآخر اضغط على الزر الأخضر عشان توصل الأجوبة للمكتب:\n" + link)
    return ("مرحبا، هاد استبيان من مكتب المحامي. رح نبعتلك ملف: افتحه وجاوب على الأسئلة، "
            "وبالآخر اضغط على الزر الأخضر عشان توصل الأجوبة للمكتب.")


def send(phone: Any) -> dict:
    """Open WhatsApp with the client; without a web address, also prepare and show the file."""
    to = international(phone)
    if not to:
        raise InboxError("מספר הטלפון של הלקוח לא תקין.")
    settings = get()
    if not settings["send"]:
        raise InboxError("עוד לא הוזנו מספרי הוואטסאפ של המשרד, שאליהם הלקוח שולח את התשובות.")
    file = ""
    url = settings["page_url"]
    link = page_link(url, settings["send"]) if url and page_is_up(url) else ""
    if not link:
        folder = winpaths.exports_dir() / CLIENT_FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / CLIENT_FILE
        path.write_text(client_page(settings["send"]), encoding="utf-8")
        file = str(path)
        winpaths.show_in_explorer(path)
    chat = f"https://wa.me/{to}?text={quote(message(link))}"
    webbrowser.open(chat)
    return {"chat": chat, "file": file, "link": link}
