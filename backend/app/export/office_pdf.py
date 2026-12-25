"""Word and Excel files to PDF, by the Word and Excel installed on the computer.

The pages are the ones Word and Excel themselves print, so the bundle looks exactly as printing
each file. Works on copies in a temporary folder: the user's files are only read. A hidden
Word/Excel of its own is used and closed; the ones the user has open are not touched.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .print_bundle import BundleError

_POWERSHELL = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"

# No macros (AutomationSecurity 3), no dialogs; the wrong password makes a protected file fail
# instead of asking. Sheets are selected one by one: the appendix opens with all of them grouped,
# and a grouped export would print every sheet. Word's Quit takes its argument by reference only: a
# plain 0 fails, and leaves a hidden Word running (checked on Office 16, 25.12.2026).
_SCRIPT = r"""
param([string]$JobFile)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$job = Get-Content -LiteralPath $JobFile -Raw -Encoding UTF8 | ConvertFrom-Json
$stage = 'word'
try {
  $word = New-Object -ComObject Word.Application
  try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    foreach ($f in $job.word) {
      $stage = 'word:' + $f.key
      $doc = $word.Documents.Open($f.src, $false, $true, $false, 'x')
      $doc.ExportAsFixedFormat($f.dst, 17)
      $doc.Close(0)
    }
  } finally { $word.Quit([ref]0); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word) }
  if ($job.workbook) {
    $stage = 'excel'
    $excel = New-Object -ComObject Excel.Application
    try {
      $excel.Visible = $false
      $excel.DisplayAlerts = $false
      $excel.AutomationSecurity = 3
      $wb = $excel.Workbooks.Open($job.workbook, 0, $true)
      foreach ($s in $job.sheets) {
        $ws = $wb.Worksheets.Item($s.name)
        [void]$ws.Select($true)
        $ws.ExportAsFixedFormat(0, $s.dst)
      }
      $wb.Close($false)
    } finally { $excel.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel) }
  }
  [Console]::Out.Write('ok')
} catch {
  [Console]::Out.Write('failed|' + $stage + '|' + $_.Exception.Message)
}
"""


def convert(word: dict[str, tuple[str, bytes]], workbook: bytes | None, sheets: list[str]) -> dict[str, bytes]:
    """{key: PDF} for the Word files and {sheet name: PDF} for the workbook's sheets."""
    if sys.platform != "win32":
        raise BundleError("ההדפסה עם הנספחים זמינה רק ב-Windows.")
    work = Path(tempfile.mkdtemp(prefix="claim-print-"))
    try:
        job: dict = {"word": [], "workbook": None, "sheets": []}
        targets: dict[str, Path] = {}
        for i, (key, (suffix, data)) in enumerate(word.items()):
            src, dst = work / f"w{i}{suffix}", work / f"w{i}.pdf"
            src.write_bytes(data)
            targets[key] = dst
            job["word"].append({"key": key, "src": str(src), "dst": str(dst)})
        if workbook is not None:
            book = work / "appendix.xlsx"
            book.write_bytes(workbook)
            job["workbook"] = str(book)
            for i, name in enumerate(sheets):
                targets[name] = work / f"s{i}.pdf"
                job["sheets"].append({"name": name, "dst": str(targets[name])})
        script, job_file = work / "convert.ps1", work / "job.json"
        script.write_text(_SCRIPT, encoding="utf-8-sig")
        job_file.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        try:
            out = subprocess.run(
                [_POWERSHELL, "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File", str(script), str(job_file)],
                capture_output=True, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired):
            raise BundleError("וורד או אקסל לא השלימו את הכנת ההדפסה. יש לסגור חלונות פתוחים שלהם ולנסות שוב.")
        said = out.stdout.decode("utf-8", errors="replace").strip()
        if said != "ok" or not all(p.is_file() for p in targets.values()):
            print("[print bundle]", said, out.stderr.decode("utf-8", errors="replace")[:500], file=sys.stderr, flush=True)
            program = "אקסל" if said.startswith("failed|excel") else "וורד"
            raise BundleError(f"הכנת ההדפסה ב{program} נכשלה. יש לסגור חלונות פתוחים של {program} ולנסות שוב. "
                              "הפרטים נשמרו ביומן התוכנה (log.txt).")
        return {key: p.read_bytes() for key, p in targets.items()}
    finally:
        shutil.rmtree(work, ignore_errors=True)
