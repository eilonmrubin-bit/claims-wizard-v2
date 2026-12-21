"""היכל המשפט (LawPalace): structure check of its Access databases, on this computer only.

LawPalace keeps its data in Access files (*.MDB) in its folder (usually C:\\lp) and the office's
documents in Docs\\DOC<client number>\\... The check finds which tables and columns link the
DOC folders to clients, without reading any client detail:

- Each MDB is first copied to a temporary folder inside the hub folder (local, never synced),
  read from there, and the copy is deleted right after. Nothing is written to the LawPalace
  folder (opening the original would create an .ldb lock file there and could block
  LawPalace while it runs).
- The report holds only table names, column names and types, row counts, the longest text
  length per text column, and for each numeric column how many DOC folder numbers it matches.
  No value from any row ever leaves the script.
- The report is a text file on the user's desktop. It contains no client data, so the user can
  pass it on (to Claude) to build the mapping.

Windows only: the reading is done by PowerShell with the Access driver that comes with Windows
(Jet 4.0, 32-bit) or with Office (ACE).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from .jsonfile import read_json, write_json
from .paths import ensure_hub_dir, hub_file

SETTINGS_FILE = "lawpalace.json"
DEFAULT_PATH = r"C:\lp"
REPORT_NAME = "בדיקת היכל המשפט.txt"
_DOC_FOLDER = re.compile(r"^DOC(\d+)$", re.IGNORECASE)
MAX_DB_BYTES = 2 * 1024 ** 3  # Access files are at most 2 GB


class LawPalaceError(Exception):
    """Shown to the user (Hebrew)."""


def get_path() -> str:
    data = read_json(hub_file(SETTINGS_FILE))
    path = data.get("path") if isinstance(data, dict) else None
    return path if isinstance(path, str) and path.strip() else DEFAULT_PATH


def set_path(path: str) -> str:
    if not isinstance(path, str) or not path.strip() or len(path) > 400:
        raise LawPalaceError("נתיב התיקייה שגוי.")
    write_json(hub_file(SETTINGS_FILE), {"format": 1, "path": path.strip()})
    return path.strip()


def find_databases(folder: Path) -> list[Path]:
    """The Access files in the LawPalace folder itself (not its backup folders)."""
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and p.suffix.lower() in (".mdb", ".accdb") and p.stat().st_size <= MAX_DB_BYTES)


def doc_numbers(folder: Path) -> list[int]:
    """Numbers of the DOC folders under Docs (folder names only, nothing inside them is read)."""
    docs = folder / "Docs"
    if not docs.is_dir():
        return []
    out = []
    for p in docs.iterdir():
        m = _DOC_FOLDER.match(p.name)
        if m and p.is_dir():
            out.append(int(m.group(1)))
    return sorted(out)


# ---- the PowerShell reader (schema + counts only) ------------------------------

_SCRIPT = r"""
param([string]$JobFile)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$job = Get-Content -Raw -Encoding UTF8 $JobFile | ConvertFrom-Json
$docs = New-Object 'System.Collections.Generic.HashSet[long]'
foreach ($n in $job.docs) { [void]$docs.Add([long]$n) }
$providers = @('Microsoft.ACE.OLEDB.16.0', 'Microsoft.ACE.OLEDB.12.0', 'Microsoft.Jet.OLEDB.4.0')
$numeric = @(2, 3, 4, 5, 6, 14, 16, 17, 18, 19, 20, 21, 131)
$text = @(129, 130, 200, 201, 202, 203)
$out = @()
foreach ($db in $job.databases) {
  $entry = [ordered]@{ name = $db.name; provider = $null; error = $null; tables = @() }
  $conn = $null
  foreach ($p in $providers) {
    try {
      $conn = New-Object System.Data.OleDb.OleDbConnection("Provider=$p;Data Source=$($db.copy);Mode=Read;Persist Security Info=False")
      $conn.Open(); $entry.provider = $p; break
    } catch { $entry.error = $_.Exception.Message; $conn = $null }
  }
  if ($conn -eq $null) { $out += $entry; continue }
  $entry.error = $null
  try {
    $tables = $conn.GetSchema('Tables') | Where-Object { $_.TABLE_TYPE -eq 'TABLE' } | ForEach-Object { $_.TABLE_NAME }
    foreach ($t in $tables) {
      $tinfo = [ordered]@{ name = $t; rows = $null; columns = @(); error = $null }
      try {
        $cmd = $conn.CreateCommand(); $cmd.CommandText = "SELECT COUNT(*) FROM [$t]"; $tinfo.rows = [long]$cmd.ExecuteScalar()
        # Column names and types from an empty result (GetSchema('Columns', ...) fails on Jet 4.0:
        # "The parameter is incorrect", office PC 20.12.2026). ProviderType = the OleDb type code.
        $cmd.CommandText = "SELECT * FROM [$t] WHERE 1=0"
        $sr = $cmd.ExecuteReader([System.Data.CommandBehavior]::SchemaOnly)
        $cols = $sr.GetSchemaTable() | Sort-Object ColumnOrdinal
        $sr.Close()
        foreach ($c in $cols) {
          $ci = [ordered]@{ name = [string]$c.ColumnName; type = [int]$c.ProviderType; max_length = $null; doc_matches = $null; filled = $null }
          $q = "[" + $ci.name + "]"
          if ($numeric -contains $ci.type -and $tinfo.rows -gt 0) {
            $cmd.CommandText = "SELECT $q FROM [$t] WHERE $q IS NOT NULL"
            $r = $cmd.ExecuteReader(); $seen = New-Object 'System.Collections.Generic.HashSet[long]'; $filled = 0
            while ($r.Read()) { $filled++; try { $v = [long]$r.GetValue(0); if ($docs.Contains($v)) { [void]$seen.Add($v) } } catch {} }
            $r.Close(); $ci.filled = $filled; $ci.doc_matches = $seen.Count
          } elseif ($text -contains $ci.type -and $tinfo.rows -gt 0) {
            $cmd.CommandText = "SELECT MAX(LEN($q)), COUNT($q) FROM [$t]"
            $r = $cmd.ExecuteReader(); if ($r.Read()) { if (-not $r.IsDBNull(0)) { $ci.max_length = [int]$r.GetValue(0) }; $ci.filled = [long]$r.GetValue(1) }; $r.Close()
            $cmd.CommandText = "SELECT COUNT(*) FROM [$t] WHERE UCASE($q) LIKE '%DOC%'"
            $ci.doc_matches = [long]$cmd.ExecuteScalar()
          }
          $tinfo.columns += $ci
        }
      } catch { $tinfo.error = $_.Exception.Message }
      $entry.tables += $tinfo
    }
  } finally { $conn.Close() }
  $out += $entry
}
[Console]::Out.Write((ConvertTo-Json -InputObject @($out) -Depth 6 -Compress))
"""

_POWERSHELL_64 = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
_POWERSHELL_32 = r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe"


def _run_powershell(exe: str, script: Path, job: Path) -> list[dict]:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    out = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(job)],
                         capture_output=True, timeout=900, creationflags=flags)
    text = out.stdout.decode("utf-8", errors="replace").strip()
    if not text:
        raise LawPalaceError("הבדיקה לא החזירה תוצאה. " + out.stderr.decode("utf-8", errors="replace")[:300])
    data = json.loads(text)
    return data if isinstance(data, list) else [data]


def _no_provider(dbs: list[dict]) -> bool:
    return bool(dbs) and all(d.get("provider") is None for d in dbs)


def read_structure(databases: list[tuple[str, Path]], docs: list[int],
                   runner: Callable[[str, Path, Path], list[dict]] | None = None) -> list[dict]:
    """Run the reader on the copies: 64-bit first (Office's ACE), then 32-bit (Windows' Jet 4.0)."""
    runner = runner or _run_powershell
    work = Path(tempfile.mkdtemp(prefix="lp-script-"))
    try:
        script = work / "read.ps1"
        script.write_text(_SCRIPT, encoding="utf-8-sig")
        job = work / "job.json"
        job.write_text(json.dumps({"docs": docs, "databases": [{"name": n, "copy": str(c)} for n, c in databases]},
                                  ensure_ascii=False), encoding="utf-8")
        result = runner(_POWERSHELL_64, script, job)
        if _no_provider(result) and (runner is not _run_powershell or Path(_POWERSHELL_32).exists()):
            result = runner(_POWERSHELL_32, script, job)
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


def structure_check(folder: str | None = None,
                    runner: Callable[[str, Path, Path], list[dict]] | None = None) -> dict[str, Any]:
    """Copy the MDBs aside, read their structure, delete the copies. Returns the report data."""
    if sys.platform != "win32" and runner is None:
        raise LawPalaceError("הבדיקה זמינה רק ב-Windows.")
    root = Path(folder or get_path())
    if not root.is_dir():
        raise LawPalaceError(f"התיקייה {root} לא נמצאה.")
    dbs = find_databases(root)
    if not dbs:
        raise LawPalaceError(f"בתיקייה {root} אין קובצי מסד נתונים (MDB).")
    docs = doc_numbers(root)
    temp = ensure_hub_dir() / "lp-check"
    shutil.rmtree(temp, ignore_errors=True)
    temp.mkdir(parents=True)
    try:
        copies = []
        for db in dbs:
            copy = temp / db.name
            shutil.copyfile(db, copy)  # read only from the original; the copy is ours
            copies.append((db.name, copy))
        databases = read_structure(copies, docs, runner)
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    return {
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "folder": str(root),
        "doc_folders": len(docs),
        "doc_range": [docs[0], docs[-1]] if docs else None,
        "files": [{"name": d.name, "size": d.stat().st_size} for d in dbs],
        "databases": databases,
    }


# ---- the report ----------------------------------------------------------------

_TYPES = {2: "מספר", 3: "מספר", 4: "מספר עשרוני", 5: "מספר עשרוני", 6: "כסף", 7: "תאריך", 11: "כן/לא",
          17: "מספר", 72: "מזהה", 128: "בינארי", 130: "טקסט", 131: "מספר עשרוני", 202: "טקסט", 203: "טקסט ארוך",
          204: "בינארי", 205: "בינארי"}


def report_text(data: dict) -> str:
    lines = [
        "בדיקת מבנה היכל המשפט - אשף התביעות",
        f"מועד: {data['checked_at']}",
        f"תיקייה: {data['folder']}",
        f"תיקיות DOC: {data['doc_folders']}" + (f" (מספרים {data['doc_range'][0]} עד {data['doc_range'][1]})" if data.get("doc_range") else ""),
        "הדוח כולל רק שמות טבלאות ועמודות וספירות. אין בו שום פרט של לקוח.",
        "",
    ]
    for f in data["files"]:
        lines.append(f"קובץ: {f['name']} ({f['size'] // 1024:,} KB)")
    for db in data["databases"]:
        lines += ["", "=" * 60, f"מסד נתונים: {db.get('name')}   מנהל התקן: {db.get('provider') or '-'}"]
        if db.get("error"):
            lines.append(f"שגיאה: {db['error']}")
        for t in db.get("tables") or []:
            lines.append(f"  טבלה {t.get('name')}: {t.get('rows')} שורות" + (f"  (שגיאה: {t['error']})" if t.get("error") else ""))
            for c in t.get("columns") or []:
                extra = []
                if c.get("filled") is not None:
                    extra.append(f"מלא ב-{c['filled']}")
                if c.get("max_length") is not None:
                    extra.append(f"אורך עד {c['max_length']}")
                if c.get("doc_matches"):
                    extra.append(f"תואם תיקיות DOC: {c['doc_matches']}")
                kind = _TYPES.get(c.get("type"), str(c.get("type")))
                lines.append(f"    - {c.get('name')} [{kind}]" + (f"  {', '.join(extra)}" if extra else ""))
    lines += ["", "נתונים גולמיים:", json.dumps(data, ensure_ascii=False)]
    return "\n".join(lines) + "\n"


def desktop() -> Path:
    if sys.platform == "win32":
        try:
            out = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                                  "[Console]::OutputEncoding=[Text.Encoding]::UTF8;[Environment]::GetFolderPath('Desktop')"],
                                 capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            path = out.stdout.decode("utf-8", errors="replace").strip()
            if path and Path(path).is_dir():
                return Path(path)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"


def write_report(data: dict, folder: Path | None = None) -> Path:
    target = (folder or desktop()) / REPORT_NAME
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(report_text(data), encoding="utf-8-sig")
    return target


# ---- the clients of היכל המשפט (for "already prepared" questionnaires) ------------
#
# Used only by the questionnaire inbox (app/questionnaire_inbox.py), on this computer. The
# client table is read from a temporary copy like the structure check; the values stay in
# memory (ID numbers and names, nothing else) and are never written or sent anywhere.

_CLIENTS_SCRIPT = r"""
param([string]$JobFile)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$job = Get-Content -Raw -Encoding UTF8 $JobFile | ConvertFrom-Json
$providers = @('Microsoft.ACE.OLEDB.16.0', 'Microsoft.ACE.OLEDB.12.0', 'Microsoft.Jet.OLEDB.4.0')
$out = [ordered]@{ provider = $null; error = $null; rows = @() }
$conn = $null
foreach ($p in $providers) {
  try {
    $conn = New-Object System.Data.OleDb.OleDbConnection("Provider=$p;Data Source=$($job.copy);Mode=Read;Persist Security Info=False")
    $conn.Open(); $out.provider = $p; break
  } catch { $out.error = $_.Exception.Message; $conn = $null }
}
if ($conn -ne $null) {
  $out.error = $null
  try {
    $cmd = $conn.CreateCommand(); $cmd.CommandText = "SELECT * FROM [$($job.table)]"
    $r = $cmd.ExecuteReader()
    while ($r.Read()) {
      $row = @{}
      for ($i = 0; $i -lt $r.FieldCount; $i++) {
        $n = $r.GetName($i)
        if ($n -match $job.columns -and -not $r.IsDBNull($i)) { $row[$n] = [string]$r.GetValue($i) }
      }
      $out.rows += $row
    }
    $r.Close()
  } catch { $out.error = $_.Exception.Message } finally { $conn.Close() }
}
[Console]::Out.Write((ConvertTo-Json -InputObject $out -Depth 4 -Compress))
"""

CLIENT_TABLE = "CLIENT"
CLIENT_DB = "OFFICE.MDB"
# Only the ID number and the two name columns are read (no addresses, phones, notes). Column
# names verified in the office's OFFICE.MDB structure report (20.12.2026): ID [text, up to 10],
# F_NAME, L_NAME.
_CLIENT_COLUMNS = r"(?i)^(ID|F_NAME|L_NAME)$"
_ID_COLUMN = re.compile(r"(?i)^ID$")
_clients_cache: dict[str, Any] = {}


def name_tokens(value: Any) -> frozenset[str]:
    """Words of a name, without punctuation (order does not matter: "last first" = "first last")."""
    if not isinstance(value, str):
        return frozenset()
    return frozenset(w for w in re.split(r"[\s,.\-\"'׳״()]+", value) if w and not w.isdigit())


def _client_keys(rows: list[dict]) -> list[tuple[frozenset[str], frozenset[str]]]:
    """Per client row: (ID numbers without leading zeros, name words). An ID number has 7-10
    digits, so LawPalace's own short client numbers are never taken for one."""
    keys = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        ids: set[str] = set()
        words: set[str] = set()
        for col, value in row.items():
            if not isinstance(col, str) or not re.search(_CLIENT_COLUMNS, col):
                continue
            if _ID_COLUMN.search(col):
                digits = re.sub(r"\D", "", str(value))
                if 7 <= len(digits) <= 10:
                    ids.add(digits.lstrip("0"))
            else:
                words |= name_tokens(value)
        if ids or words:
            keys.append((frozenset(ids), frozenset(words)))
    return keys


def clients(folder: str | None = None,
            runner: Callable[[str, Path, Path], dict] | None = None) -> list[tuple[frozenset[str], frozenset[str]]]:
    """(ID numbers without leading zeros, name words) of every client in היכל המשפט.

    Empty when the folder or its client database is missing, or off Windows. Cached until the
    database file changes.
    """
    if sys.platform != "win32" and runner is None:
        return []
    root = Path(folder or get_path())
    db = next((p for p in (find_databases(root) if root.is_dir() else []) if p.name.upper() == CLIENT_DB), None)
    if db is None:
        return []
    stamp = f"{db}|{db.stat().st_mtime_ns}|{db.stat().st_size}"
    if _clients_cache.get("stamp") == stamp:
        return _clients_cache["keys"]
    runner = runner or _run_powershell_obj
    temp = ensure_hub_dir() / "lp-clients"
    shutil.rmtree(temp, ignore_errors=True)
    temp.mkdir(parents=True)
    try:
        copy = temp / db.name
        shutil.copyfile(db, copy)  # read only from the original; the copy is ours
        script = temp / "clients.ps1"
        script.write_text(_CLIENTS_SCRIPT, encoding="utf-8-sig")
        job = temp / "job.json"
        job.write_text(json.dumps({"copy": str(copy), "table": CLIENT_TABLE, "columns": _CLIENT_COLUMNS},
                                  ensure_ascii=False), encoding="utf-8")
        result = runner(_POWERSHELL_64, script, job)
        if result.get("provider") is None and (runner is not _run_powershell_obj or Path(_POWERSHELL_32).exists()):
            result = runner(_POWERSHELL_32, script, job)
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    rows = result.get("rows") or []
    keys = _client_keys(rows if isinstance(rows, list) else [rows])
    _clients_cache.update(stamp=stamp, keys=keys)
    return keys


def _run_powershell_obj(exe: str, script: Path, job: Path) -> dict:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        out = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(job)],
                             capture_output=True, timeout=300, creationflags=flags)
        data = json.loads(out.stdout.decode("utf-8", errors="replace").strip() or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


# ---- names of the DOC folders (for the library search) --------------------------
#
# The DOC folders are named by number (Docs\DOC01234), so a search by a client's name cannot
# find them by folder name. OFFICE.MDB holds the numbers (verified in the office's structure
# report, 20.12.2026):
#   CLIENT.ClientID = the DOC folder number (1,519 of 1,545 folders), F_NAME + L_NAME = name,
#   NUM = the client number shown in היכל המשפט.
#   TIK26..TIK32 = the cases (one table per case type): ClientID, NUM (the sub-folder),
#   F_NAME + L_NAME (case name), DOCSDIR (the case folder), CaseDisplayIdentifier (court number).
#   MTIK: ID (case type code = the TIKnn number and the type folder) and TEUR (type name).
# Only these columns are read: no ID numbers, addresses, phones or remarks. The values are kept
# in the local library (library.sqlite) for the search, and never sent anywhere.

_TABLES_SCRIPT = r"""
param([string]$JobFile)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$job = Get-Content -Raw -Encoding UTF8 $JobFile | ConvertFrom-Json
$providers = @('Microsoft.ACE.OLEDB.16.0', 'Microsoft.ACE.OLEDB.12.0', 'Microsoft.Jet.OLEDB.4.0')
$out = [ordered]@{ provider = $null; error = $null; tables = @{} }
$conn = $null
foreach ($p in $providers) {
  try {
    $conn = New-Object System.Data.OleDb.OleDbConnection("Provider=$p;Data Source=$($job.copy);Mode=Read;Persist Security Info=False")
    $conn.Open(); $out.provider = $p; break
  } catch { $out.error = $_.Exception.Message; $conn = $null }
}
if ($conn -ne $null) {
  $out.error = $null
  try {
    $names = $conn.GetSchema('Tables') | Where-Object { $_.TABLE_TYPE -eq 'TABLE' } | ForEach-Object { [string]$_.TABLE_NAME }
    foreach ($t in $names) {
      $spec = $null
      foreach ($sp in $job.specs) { if ($t -match $sp.table) { $spec = $sp; break } }
      if ($spec -eq $null) { continue }
      $rows = @()
      try {
        $cmd = $conn.CreateCommand(); $cmd.CommandText = "SELECT * FROM [$t]"
        $r = $cmd.ExecuteReader()
        while ($r.Read()) {
          $row = @{}
          for ($i = 0; $i -lt $r.FieldCount; $i++) {
            $n = $r.GetName($i)
            if ($n -match $spec.columns -and -not $r.IsDBNull($i)) { $row[$n] = [string]$r.GetValue($i) }
          }
          $rows += $row
        }
        $r.Close()
      } catch { $rows = @() }
      $out.tables[$t] = $rows
    }
  } catch { $out.error = $_.Exception.Message } finally { $conn.Close() }
}
[Console]::Out.Write((ConvertTo-Json -InputObject $out -Depth 5 -Compress))
"""

# Per table, the only columns read (ID is read only in MTIK, where it is the case type code;
# in CLIENT and TIKnn it is an ID number and is never read).
_LABEL_SPECS = [
    {"table": r"(?i)^CLIENT$", "columns": r"(?i)^(ClientID|NUM|F_NAME|L_NAME)$"},
    {"table": r"(?i)^TIK\d+$", "columns": r"(?i)^(ClientID|NUM|F_NAME|L_NAME|DOCSDIR|CaseDisplayIdentifier)$"},
    {"table": r"(?i)^MTIK$", "columns": r"(?i)^(ID|TEUR)$"},
]
_CASE_TABLE = re.compile(r"(?i)^TIK(\d+)$")
_DOCSDIR = re.compile(r"(?i)DOC0*(\d+)[\\/]+([^\\/]+)[\\/]+([^\\/]+)")
_labels_cache: dict[str, Any] = {}


def _text(row: dict, *cols: str) -> str:
    """The row's value for the first column found (column names compared without case)."""
    low = {str(k).lower(): v for k, v in row.items()} if isinstance(row, dict) else {}
    for c in cols:
        v = low.get(c.lower())
        if v is not None and str(v).strip():
            return " ".join(str(v).split())
    return ""


def _number(value: str) -> int | None:
    digits = re.sub(r"\D", "", value or "")
    return int(digits) if digits else None


def _full_name(row: dict) -> str:
    return " ".join(x for x in (_text(row, "F_NAME"), _text(row, "L_NAME")) if x)


def build_labels(root: Path, tables: dict[str, list[dict]]) -> list[dict]:
    """The names of the DOC folders that exist under root\\Docs.

    One entry per client folder (DOC<ClientID>) and per case folder (DOC<ClientID>\\<type>\\<NUM>):
    {"path", "client", "client_number", "case", "case_type", "court_case"}. Folders that are not
    on disk are left out.
    """
    docs = root / "Docs"
    if not docs.is_dir():
        return []
    doc_dirs: dict[int, Path] = {}
    for p in docs.iterdir():
        m = _DOC_FOLDER.match(p.name)
        if m and p.is_dir():
            doc_dirs.setdefault(int(m.group(1)), p)
    by_upper = {str(k).upper(): v for k, v in tables.items()}
    types = {}
    for row in by_upper.get("MTIK") or []:
        code = _number(_text(row, "ID"))
        if code is not None and _text(row, "TEUR"):
            types[code] = _text(row, "TEUR")
    out: list[dict] = []
    clients: dict[int, dict] = {}
    for row in by_upper.get("CLIENT") or []:
        number = _number(_text(row, "ClientID"))
        name = _full_name(row)
        if number is None or number not in doc_dirs or not name:
            continue
        entry = {"path": str(doc_dirs[number]), "client": name, "client_number": _text(row, "NUM"),
                 "case": "", "case_type": "", "court_case": ""}
        clients[number] = entry
        out.append(entry)
    seen = {e["path"] for e in out}
    for table, rows in by_upper.items():
        m = _CASE_TABLE.match(table)
        if not m:
            continue
        type_code = m.group(1)
        for row in rows or []:
            number = _number(_text(row, "ClientID"))
            path = None
            found = _DOCSDIR.search(_text(row, "DOCSDIR"))
            if found and int(found.group(1)) in doc_dirs:
                number = int(found.group(1))
                path = doc_dirs[number] / found.group(2) / found.group(3)
            elif number in doc_dirs and _text(row, "NUM"):
                path = doc_dirs[number] / type_code / _text(row, "NUM")
            if path is None or not path.is_dir() or str(path) in seen:
                continue
            client = clients.get(number)
            seen.add(str(path))
            out.append({
                "path": str(path), "client": client["client"] if client else "",
                "client_number": client["client_number"] if client else "",
                "case": _full_name(row), "case_type": types.get(int(type_code), ""),
                "court_case": _text(row, "CaseDisplayIdentifier"),
            })
    return out


def folder_labels(folder: str | None = None,
                  runner: Callable[[str, Path, Path], dict] | None = None) -> list[dict]:
    """build_labels() from a temporary copy of OFFICE.MDB. Empty when the folder or its database
    is missing, or off Windows. Cached until the database file changes."""
    if sys.platform != "win32" and runner is None:
        return []
    root = Path(folder or get_path())
    db = next((p for p in (find_databases(root) if root.is_dir() else []) if p.name.upper() == CLIENT_DB), None)
    if db is None:
        return []
    stamp = f"{db}|{db.stat().st_mtime_ns}|{db.stat().st_size}"
    if _labels_cache.get("stamp") == stamp:
        return _labels_cache["labels"]
    runner = runner or _run_powershell_obj
    temp = ensure_hub_dir() / "lp-labels"
    shutil.rmtree(temp, ignore_errors=True)
    temp.mkdir(parents=True)
    try:
        copy = temp / db.name
        shutil.copyfile(db, copy)  # read only from the original; the copy is ours
        script = temp / "labels.ps1"
        script.write_text(_TABLES_SCRIPT, encoding="utf-8-sig")
        job = temp / "job.json"
        job.write_text(json.dumps({"copy": str(copy), "specs": _LABEL_SPECS},
                                  ensure_ascii=False), encoding="utf-8")
        result = runner(_POWERSHELL_64, script, job)
        if result.get("provider") is None and (runner is not _run_powershell_obj or Path(_POWERSHELL_32).exists()):
            result = runner(_POWERSHELL_32, script, job)
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    tables = result.get("tables") if isinstance(result.get("tables"), dict) else {}
    # ConvertTo-Json writes a table of one row as an object, not a list
    tables = {k: (v if isinstance(v, list) else [v]) for k, v in tables.items() if v}
    labels = build_labels(root, tables)
    if result.get("provider") is not None:
        _labels_cache.update(stamp=stamp, labels=labels)
    return labels


def docs_folder(folder: str | None = None) -> Path | None:
    """root\\Docs when it is there (the folder the library reads for היכל המשפט)."""
    docs = Path(folder or get_path()) / "Docs"
    return docs if docs.is_dir() else None
