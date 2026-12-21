"""One self-contained HTML file of the questionnaire for the office (staff mode, no server).

The staffer opens it by double-click, fills the questionnaire with the client on the phone,
and saves the answers with "הורדת קובץ" ("<name> - שאלון קליטה.txt") into the client's Drive
folder; the wizard's "שאלונים חדשים" reads it from there. Used until the page is hosted and the
Drive save (drive/Code.gs) is set up. No address, token or client data is in the file.

    python questionnaire/build_offline.py <output.html> [--client]

--client builds the copy for clients: Arabic, without the office's questions, and at the end one
button "إرسال للمكتب بالواتساب" that opens WhatsApp with the answers (the client picks the office
chat); the staffer loads the pasted message with "טעינת שאלון שהלקוח מילא".
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent


def build(client: bool = False) -> str:
    """client=True: the copy sent to a client (Arabic, client questions only, WhatsApp send)."""
    html = (HERE / "index.html").read_text(encoding="utf-8")
    css = (HERE / "style.css").read_text(encoding="utf-8")
    js = (HERE / "app.js").read_text(encoding="utf-8")
    data = json.dumps(json.loads((HERE / "questions.json").read_text(encoding="utf-8")), ensure_ascii=False)
    data = data.replace("</", "<\\/")
    html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>\n{css}\n</style>")
    if not client:
        html = html.replace('<html lang="ar" dir="rtl">', '<html lang="he" dir="rtl">')
    mode = "" if client else "window.QUESTIONNAIRE_STAFF = true;\n"
    inline = (f"<script>{mode}window.QUESTIONNAIRE_DATA = {data};</script>\n"
              f"<script>\n{js}\n</script>")
    return html.replace('<script src="app.js"></script>', inline)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build(client="--client" in sys.argv[2:]), encoding="utf-8")
