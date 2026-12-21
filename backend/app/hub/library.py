"""The local library (המאגר): clients and documents of this computer, with a search index.

One SQLite file in the hub folder (library.sqlite). It holds:
- clients: one row per wizard client (.case file), with its matter (תיק) and names
- documents: one row per file found under the folders the user chose (e.g. the office's
  client folders), with its text where it can be read (text_extract.py)
- full-text indexes over both (FTS5, trigram: finds a word inside "לעובד", "והתובע")

The library only READS the chosen folders: it never moves, changes, copies or deletes a
file, and nothing leaves this computer. Indexing is incremental: a file is read again only
when its size or modification time changed. Deleting library.sqlite is always safe; it is
rebuilt on the next run.

Other tools may open library.sqlite read-only (e.g. sqlite3 "file:...?mode=ro"); the
tables below are part of the hub contract (docs/skills/hub/SKILL.md).
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable

from .paths import LIBRARY_FILE, ensure_hub_dir, hub_file
from .text_extract import NEW_TEXT_SUFFIXES, TEXT_READERS_VERSION, TEXT_SUFFIXES, extract_text

SCHEMA_VERSION = 2  # 2: clients.industry

# Files the library lists. Kinds without a text reader are found by name and folder.
DOC_SUFFIXES = (
    ".docx", ".doc", ".rtf", ".odt", ".pdf", ".xlsx", ".xls", ".csv", ".txt", ".md",
    ".msg", ".eml", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".case", ".ashaf",
)
MAX_FILES_PER_RUN = 300_000
MAX_TEXT_FILE_BYTES = 50_000_000
MAX_ROOTS = 20
SKIP_DIR_PREFIXES = (".", "$", "~")
SKIP_DIR_NAMES = {"node_modules", "__pycache__", "System Volume Information"}
MIN_LINK_NAME = 5  # a client's name shorter than this is too common to tie folders to it

SNIPPET_OPEN = "[["
SNIPPET_CLOSE = "]]"

_write_lock = threading.Lock()
_index_lock = threading.Lock()  # one indexing run at a time (background and on request)
_state_lock = threading.Lock()
_state: dict[str, Any] = {"running": False, "started_at": None, "finished_at": None,
                          "scanned": 0, "updated": 0, "error": None}


# =============================================================================
# Database
# =============================================================================


def db_path() -> Path:
    return hub_file(LIBRARY_FILE)


def _fts_tokenizer(conn: sqlite3.Connection) -> str:
    """trigram when this SQLite has it (3.34+), else unicode61 (whole words only)."""
    try:
        conn.execute("CREATE VIRTUAL TABLE temp._probe USING fts5(x, tokenize='trigram')")
        conn.execute("DROP TABLE temp._probe")
        return "trigram"
    except sqlite3.OperationalError:
        return "unicode61 remove_diacritics 2"


def connect() -> sqlite3.Connection:
    ensure_hub_dir()
    conn = sqlite3.connect(db_path(), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    _ensure_schema(conn)
    return conn


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    row = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    if row and row[0] == str(SCHEMA_VERSION):
        return
    tok = _fts_tokenizer(conn)
    with conn:
        for table in ("documents_fts", "clients_fts", "documents", "clients", "roots"):
            conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.executescript(f"""
            CREATE TABLE roots (
                path TEXT PRIMARY KEY,
                label TEXT NOT NULL DEFAULT '',
                added_at TEXT NOT NULL
            );
            CREATE TABLE clients (
                case_id TEXT PRIMARY KEY,
                case_name TEXT NOT NULL DEFAULT '',
                worker_name TEXT NOT NULL DEFAULT '',
                defendant_name TEXT NOT NULL DEFAULT '',
                matter_id TEXT,
                matter_name TEXT NOT NULL DEFAULT '',
                last_modified TEXT NOT NULL DEFAULT '',
                has_results INTEGER NOT NULL DEFAULT 0,
                industry TEXT
            );
            CREATE TABLE documents (
                id INTEGER PRIMARY KEY,
                path TEXT NOT NULL UNIQUE,
                root TEXT NOT NULL,
                folder TEXT NOT NULL,
                name TEXT NOT NULL,
                ext TEXT NOT NULL,
                size INTEGER NOT NULL,
                mtime_ns INTEGER NOT NULL,
                modified TEXT NOT NULL,
                has_text INTEGER NOT NULL DEFAULT 0,
                client_id TEXT,
                indexed_at TEXT NOT NULL
            );
            CREATE INDEX documents_root ON documents(root);
            CREATE INDEX documents_client ON documents(client_id);
            CREATE VIRTUAL TABLE documents_fts USING fts5(name, folder, body, tokenize='{tok}');
            CREATE VIRTUAL TABLE clients_fts USING fts5(case_id UNINDEXED, text, tokenize='{tok}');
        """)
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('tokenizer', ?)", (tok,))


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# =============================================================================
# Folders the library reads (roots)
# =============================================================================


def list_roots() -> list[dict]:
    with closing(connect()) as conn:
        rows = conn.execute("SELECT path, label, added_at FROM roots ORDER BY path").fetchall()
    return [{"path": r["path"], "label": r["label"], "added_at": r["added_at"],
             "exists": Path(r["path"]).is_dir()} for r in rows]


def set_roots(roots: Iterable[Any]) -> list[dict]:
    """Replace the list of folders. Each is {"path", "label"?} or a path string.

    A folder must exist and be absolute. Documents under a removed folder leave the library.
    Raises ValueError with a Hebrew message.
    """
    clean: dict[str, str] = {}
    for item in roots:
        path, label = (item.get("path"), item.get("label", "")) if isinstance(item, dict) else (item, "")
        if not isinstance(path, str) or not path.strip():
            raise ValueError("נתיב תיקייה חסר.")
        p = Path(path.strip())
        if not p.is_absolute() or not p.is_dir():
            raise ValueError(f"התיקייה לא נמצאה: {path}")
        clean[str(p.resolve())] = label.strip()[:60] if isinstance(label, str) else ""
    if len(clean) > MAX_ROOTS:
        raise ValueError(f"אפשר לבחור עד {MAX_ROOTS} תיקיות.")
    with _write_lock, closing(connect()) as conn, conn:
        old = {r[0] for r in conn.execute("SELECT path FROM roots")}
        for gone in old - set(clean):
            _drop_documents(conn, "SELECT id FROM documents WHERE root=?", (gone,))
        conn.execute("DELETE FROM roots")
        now = _now()
        conn.executemany("INSERT INTO roots VALUES (?, ?, ?)", [(p, l, now) for p, l in clean.items()])
    return list_roots()


def _drop_documents(conn: sqlite3.Connection, select_ids: str, params: tuple) -> None:
    ids = [r[0] for r in conn.execute(select_ids, params)]
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        marks = ",".join("?" * len(chunk))
        conn.execute(f"DELETE FROM documents_fts WHERE rowid IN ({marks})", chunk)
        conn.execute(f"DELETE FROM documents WHERE id IN ({marks})", chunk)


# =============================================================================
# Clients (from the wizard's case folder)
# =============================================================================


def sync_clients(summaries: list[tuple[str, dict]], matters: list[dict]) -> int:
    """Replace the clients table with the wizard's current clients. Returns how many."""
    matter_of: dict[str, dict] = {}
    for m in matters:
        for cid in m.get("client_ids") or []:
            matter_of[cid] = m
    rows = []
    for case_id, s in summaries:
        m = matter_of.get(case_id) or {}
        rows.append((
            case_id, s.get("case_name") or "", s.get("worker_name") or "",
            s.get("defendant_name") or "", m.get("id"), m.get("name") or "",
            s.get("last_modified") or "", 1 if s.get("has_results") else 0, s.get("industry"),
        ))
    with _write_lock, closing(connect()) as conn, conn:
        conn.execute("DELETE FROM clients")
        conn.execute("DELETE FROM clients_fts")
        conn.executemany("INSERT INTO clients VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        conn.executemany(
            "INSERT INTO clients_fts (case_id, text) VALUES (?, ?)",
            [(r[0], " ".join(x for x in (r[1], r[2], r[3], r[5]) if x)) for r in rows],
        )
        _link_documents(conn)
    return len(rows)


def _link_documents(conn: sqlite3.Connection) -> None:
    """Tie documents to a client when the client's full name appears in the document's folder path."""
    conn.execute("UPDATE documents SET client_id=NULL")
    for case_id, name in conn.execute("SELECT case_id, worker_name FROM clients").fetchall():
        name = (name or "").strip()
        if len(name) < MIN_LINK_NAME:
            continue
        pattern = "%" + name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conn.execute(
            "UPDATE documents SET client_id=? WHERE client_id IS NULL AND folder LIKE ? ESCAPE '\\'",
            (case_id, pattern),
        )


def list_clients() -> list[dict]:
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM documents d WHERE d.client_id=c.case_id) AS documents "
            "FROM clients c ORDER BY last_modified DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def client_documents(case_id: str) -> list[dict]:
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT path, name, ext, folder, size, modified, has_text FROM documents "
            "WHERE client_id=? ORDER BY modified DESC", (case_id,)
        ).fetchall()
    return [dict(r) for r in rows]


# =============================================================================
# Documents (indexing)
# =============================================================================


def _walk(root: Path) -> Iterable[Path]:
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(SKIP_DIR_PREFIXES) and d not in SKIP_DIR_NAMES]
        for name in filenames:
            if name.startswith("~$"):
                continue  # Office lock file of an open document
            if os.path.splitext(name)[1].lower() in DOC_SUFFIXES:
                yield Path(dirpath) / name


def index_documents(progress: Callable[[int, int], None] | None = None) -> dict:
    """Bring the documents table up to date with the chosen folders. Returns counts."""
    with _index_lock:
        return _index_documents(progress)


def _index_documents(progress: Callable[[int, int], None] | None) -> dict:
    roots = [r["path"] for r in list_roots() if r["exists"]]
    scanned = updated = removed = 0
    seen: set[str] = set()
    with closing(connect()) as conn:
        known = {r["path"]: (r["id"], r["size"], r["mtime_ns"])
                 for r in conn.execute("SELECT id, path, size, mtime_ns FROM documents")}
        # Kinds that got a text reader since this library was built: read their documents
        # once more (e.g. old .doc claims, for the defendant suggestions)
        row = conn.execute("SELECT value FROM meta WHERE key='text_readers'").fetchone()
        reread = set()
        if not row or row[0] != str(TEXT_READERS_VERSION):
            exts = tuple(x.lstrip(".") for x in NEW_TEXT_SUFFIXES)
            marks = ",".join("?" * len(exts))
            reread = {r[0] for r in conn.execute(
                f"SELECT path FROM documents WHERE has_text = 0 AND ext IN ({marks})", exts)}
        for root in roots:
            for path in _walk(Path(root)):
                if scanned >= MAX_FILES_PER_RUN:
                    break
                scanned += 1
                key = str(path)
                seen.add(key)
                try:
                    st = path.stat()
                except OSError:
                    continue
                old = known.get(key)
                if old and old[1] == st.st_size and old[2] == st.st_mtime_ns and key not in reread:
                    continue
                body = ""
                if path.suffix.lower() in TEXT_SUFFIXES and st.st_size <= MAX_TEXT_FILE_BYTES:
                    body = extract_text(path)
                _store(conn, root, path, st, body, old[0] if old else None)
                updated += 1
                if progress and updated % 50 == 0:
                    progress(scanned, updated)
        # Files that disappeared under a folder that still exists
        # (a folder that is missing right now, e.g. a disconnected drive, keeps its documents)
        live_roots = tuple(r.rstrip("\\/") + os.sep for r in roots)
        gone = [doc_id for p, (doc_id, _, _) in known.items()
                if p not in seen and p.startswith(live_roots)]
        if gone and scanned < MAX_FILES_PER_RUN:
            with _write_lock, conn:
                for i in range(0, len(gone), 500):
                    chunk = gone[i:i + 500]
                    marks = ",".join("?" * len(chunk))
                    conn.execute(f"DELETE FROM documents_fts WHERE rowid IN ({marks})", chunk)
                    conn.execute(f"DELETE FROM documents WHERE id IN ({marks})", chunk)
            removed = len(gone)
        with _write_lock, conn:
            _link_documents(conn)
            conn.execute("INSERT OR REPLACE INTO meta VALUES ('last_indexed', ?)", (_now(),))
            if scanned < MAX_FILES_PER_RUN:
                conn.execute("INSERT OR REPLACE INTO meta VALUES ('text_readers', ?)", (str(TEXT_READERS_VERSION),))
    return {"scanned": scanned, "updated": updated, "removed": removed}


def _store(conn: sqlite3.Connection, root: str, path: Path, st: os.stat_result,
           body: str, doc_id: int | None) -> None:
    folder = str(path.parent)
    modified = datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
    with _write_lock, conn:
        if doc_id is not None:
            conn.execute("DELETE FROM documents_fts WHERE rowid=?", (doc_id,))
            conn.execute(
                "UPDATE documents SET size=?, mtime_ns=?, modified=?, has_text=?, indexed_at=? WHERE id=?",
                (st.st_size, st.st_mtime_ns, modified, 1 if body else 0, _now(), doc_id),
            )
        else:
            cur = conn.execute(
                "INSERT INTO documents (path, root, folder, name, ext, size, mtime_ns, modified, has_text, indexed_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (str(path), root, folder, path.name, path.suffix.lower().lstrip("."), st.st_size,
                 st.st_mtime_ns, modified, 1 if body else 0, _now()),
            )
            doc_id = cur.lastrowid
        rel_folder = os.path.relpath(folder, root) if folder != root else ""
        conn.execute("INSERT INTO documents_fts (rowid, name, folder, body) VALUES (?, ?, ?, ?)",
                     (doc_id, path.stem, rel_folder, body))


# =============================================================================
# Background run + status
# =============================================================================


def refresh(summaries_fn: Callable[[], list], matters_fn: Callable[[], list]) -> dict:
    """Clients, then documents. Used by the background run and by tests."""
    with _state_lock:
        _state.update(running=True, started_at=_now(), scanned=0, updated=0, error=None)

    def progress(scanned: int, updated: int) -> None:
        with _state_lock:
            _state.update(scanned=scanned, updated=updated)

    try:
        sync_clients(summaries_fn(), matters_fn())
        result = index_documents(progress)
        with _state_lock:
            _state.update(scanned=result["scanned"], updated=result["updated"])
        return result
    except Exception as exc:  # reported in the status; the program goes on
        with _state_lock:
            _state["error"] = str(exc)
        raise
    finally:
        with _state_lock:
            _state.update(running=False, finished_at=_now())


def start_refresh(summaries_fn: Callable[[], list], matters_fn: Callable[[], list]) -> bool:
    """Run refresh() in a background thread unless one is running. True if started."""
    with _state_lock:
        if _state["running"]:
            return False
        _state["running"] = True

    def run() -> None:
        try:
            refresh(summaries_fn, matters_fn)
        except Exception:
            pass

    threading.Thread(target=run, name="hub-library", daemon=True).start()
    return True


def status() -> dict:
    with closing(connect()) as conn:
        docs = conn.execute("SELECT COUNT(*), SUM(has_text) FROM documents").fetchone()
        clients = conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
        last = conn.execute("SELECT value FROM meta WHERE key='last_indexed'").fetchone()
        tok = conn.execute("SELECT value FROM meta WHERE key='tokenizer'").fetchone()
    with _state_lock:
        state = dict(_state)
    return {
        "clients": clients,
        "documents": docs[0] or 0,
        "documents_with_text": docs[1] or 0,
        "last_indexed": last[0] if last else None,
        "tokenizer": tok[0] if tok else None,
        **state,
    }


# =============================================================================
# Search
# =============================================================================


def _terms(query: str) -> tuple[list[str], list[str]]:
    """Words for the index (3+ letters, as quoted phrases) and short words (matched by LIKE)."""
    long_terms, short_terms = [], []
    for word in query.replace('"', " ").split():
        (long_terms if len(word) >= 3 else short_terms).append(word)
    return ['"' + w + '"' for w in long_terms], short_terms


def _like(word: str) -> str:
    return "%" + word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def search(query: str, limit: int = 50, kind: str | None = None) -> list[dict]:
    """Clients and documents matching every word of the query, best first.

    Snippets mark the matched text with [[ ]] (SNIPPET_OPEN / SNIPPET_CLOSE).
    kind: None (both), "clients" or "documents".
    """
    query = (query or "").strip()
    if not query:
        return []
    match_terms, short = _terms(query)
    limit = max(1, min(int(limit), 200))
    results: list[dict] = []
    with closing(connect()) as conn:
        if kind in (None, "clients"):
            where, params = [], []
            if match_terms:
                where.append("clients_fts MATCH ?")
                params.append(" ".join(match_terms))
            for w in short:
                where.append("f.text LIKE ? ESCAPE '\\'")
                params.append(_like(w))
            sql = ("SELECT c.*, bm25(clients_fts) AS rank FROM clients_fts f "
                   "JOIN clients c ON c.case_id = f.case_id WHERE " + " AND ".join(where) +
                   " ORDER BY rank LIMIT ?")
            for r in conn.execute(sql, (*params, limit)):
                results.append({
                    "kind": "client", "case_id": r["case_id"],
                    "title": r["worker_name"] or r["case_name"] or r["case_id"],
                    "subtitle": " · ".join(x for x in (r["defendant_name"], r["matter_name"]) if x),
                    "modified": r["last_modified"],
                })
        if kind in (None, "documents"):
            where, params = [], []
            if match_terms:
                where.append("documents_fts MATCH ?")
                params.append(" ".join(match_terms))
            for w in short:
                where.append("(f.name LIKE ? ESCAPE '\\' OR f.folder LIKE ? ESCAPE '\\' OR f.body LIKE ? ESCAPE '\\')")
                params.extend([_like(w)] * 3)
            snippet = (f"snippet(documents_fts, 2, '{SNIPPET_OPEN}', '{SNIPPET_CLOSE}', '…', 64)"
                       if match_terms else "substr(f.body, 1, 120)")
            sql = (f"SELECT d.*, {snippet} AS snip, "
                   + ("bm25(documents_fts, 10.0, 3.0, 1.0)" if match_terms else "0") +
                   " AS rank FROM documents_fts f JOIN documents d ON d.id = f.rowid WHERE "
                   + " AND ".join(where) + " ORDER BY rank, d.modified DESC LIMIT ?")
            for r in conn.execute(sql, (*params, limit)):
                results.append({
                    "kind": "document", "path": r["path"], "title": r["name"],
                    "folder": r["folder"], "ext": r["ext"], "modified": r["modified"],
                    "client_id": r["client_id"], "snippet": (r["snip"] or "").strip(),
                })
    return results


def is_known_document(path: str) -> bool:
    with closing(connect()) as conn:
        return conn.execute("SELECT 1 FROM documents WHERE path=?", (path,)).fetchone() is not None


def _norm(text: str) -> str:
    return text.casefold()


def search_folders(query: str, limit: int = 50) -> list[dict]:
    """Folders whose name holds every word of the query, e.g. a case folder named after the client.

    Only folder names are searched, never document text. Each case appears once: the
    shallowest folder (from its root) whose own name matches, with how many documents are
    under it. A folder matches when each word appears in it, or in it and its parent folders.
    """
    words = [_norm(w) for w in (query or "").replace('"', " ").split()]
    if not words:
        return []
    limit = max(1, min(int(limit), 200))
    where = " AND ".join(["folder LIKE ? ESCAPE '\\'"] * len(words))
    params = [_like(w) for w in (query or "").replace('"', " ").split()]
    with closing(connect()) as conn:
        rows = conn.execute(
            f"SELECT root, folder, COUNT(*) AS n, MAX(modified) AS modified FROM documents "
            f"WHERE {where} GROUP BY root, folder", params,
        ).fetchall()
    found: dict[str, dict] = {}
    for r in rows:
        root, folder = r["root"], r["folder"]
        rel = os.path.relpath(folder, root) if folder != root else ""
        parts = [p for p in rel.split(os.sep) if p and p != "."]
        # The shallowest folder whose path (from the root) already holds every word
        hit = None
        for i in range(len(parts)):
            if all(w in _norm(" ".join(parts[: i + 1])) for w in words) and any(w in _norm(parts[i]) for w in words):
                hit = i
                break
        if hit is None:
            continue  # the words are only in the root's own path
        path = os.path.join(root, *parts[: hit + 1])
        entry = found.setdefault(path, {
            "kind": "folder", "path": path, "title": parts[hit],
            "folder": os.path.join(root, *parts[:hit]) if hit else root,
            "documents": 0, "modified": "",
        })
        entry["documents"] += r["n"]
        entry["modified"] = max(entry["modified"], r["modified"] or "")
    # Best first: the folder name is the query itself, then starts with it, then newest
    q = _norm(" ".join(words))

    def rank(e: dict) -> tuple:
        name = _norm(e["title"])
        return (0 if name == q else 1 if name.startswith(q) else 2, "".join(chr(0x10FFFF - ord(c)) for c in e["modified"]))

    return sorted(found.values(), key=rank)[:limit]


def is_known_folder(path: str) -> bool:
    """A folder under one of the chosen library folders (and nothing else may be opened)."""
    try:
        target = Path(path).resolve()
    except (OSError, ValueError):
        return False
    for r in list_roots():
        root = Path(r["path"])
        if target == root or root in target.parents:
            return target.is_dir()
    return False


# =============================================================================
# Search by industry (words in the documents)
# =============================================================================

def industry_terms() -> dict[str, dict]:
    """{industry_id: {"name", "terms": [...]}} (industry_terms.py)."""
    from .industry_terms import INDUSTRY_TERMS

    return INDUSTRY_TERMS


def _is_year(name: str) -> bool:
    return name.isdigit() or (len(name) <= 9 and all(c.isdigit() or c in "-_ ." for c in name))


def case_folder(root: str, folder: str) -> str | None:
    """The case folder a document belongs to: the first folder under the root that is not a
    year/number folder (LP\\2024\\אחמד חסן\\תצהירים -> LP\\2024\\אחמד חסן). None for files
    straight in the root."""
    rel = os.path.relpath(folder, root) if folder != root else ""
    parts = [p for p in rel.split(os.sep) if p and p != "."]
    for i, part in enumerate(parts):
        if not _is_year(part):
            return os.path.join(root, *parts[: i + 1])
    return None


def search_industry(industry: str, limit: int = 50) -> list[dict]:
    """Cases of one industry: the wizard's clients marked with it, and case folders whose
    documents (name, folder or text) hold its words, most matching documents first."""
    terms_by_industry = industry_terms()
    if industry not in terms_by_industry:
        raise ValueError(f"unknown industry: {industry}")
    terms = terms_by_industry[industry]["terms"]
    limit = max(1, min(int(limit), 200))
    long_terms = [t for t in terms if len(t) >= 3]
    results: list[dict] = []
    with closing(connect()) as conn:
        for r in conn.execute("SELECT * FROM clients WHERE industry=? ORDER BY last_modified DESC LIMIT ?",
                              (industry, limit)):
            results.append({
                "kind": "client", "case_id": r["case_id"],
                "title": r["worker_name"] or r["case_name"] or r["case_id"],
                "subtitle": " · ".join(x for x in (r["defendant_name"], r["matter_name"]) if x),
                "modified": r["last_modified"],
            })
        if not long_terms:
            return results
        match = " OR ".join('"' + t.replace('"', " ") + '"' for t in long_terms)
        rows = conn.execute(
            "SELECT d.root, d.folder, d.modified, f.name AS fname, f.folder AS ffolder, f.body AS body "
            "FROM documents_fts f JOIN documents d ON d.id = f.rowid WHERE documents_fts MATCH ?",
            (match,),
        ).fetchall()
    folders: dict[str, dict] = {}
    for r in rows:
        path = case_folder(r["root"], r["folder"])
        if path is None:
            continue
        text = _norm(" ".join((r["fname"] or "", r["ffolder"] or "", r["body"] or "")))
        found = [t for t in long_terms if _norm(t) in text]
        e = folders.setdefault(path, {
            "kind": "folder", "path": path, "title": os.path.basename(path),
            "folder": os.path.dirname(path), "documents": 0, "modified": "", "terms": [],
        })
        e["documents"] += 1
        e["modified"] = max(e["modified"], r["modified"] or "")
        for t in found:
            if t not in e["terms"]:
                e["terms"].append(t)
    ranked = sorted(folders.values(), key=lambda e: (-e["documents"], e["title"]))
    return results + ranked[:limit]
