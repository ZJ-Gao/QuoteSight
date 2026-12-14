"""Core of QuoteSight: scan the library, extract PDF text, chunk it, index it (SQLite FTS5 plus
embedding vectors) and search it.

The library has two kinds of documents in one index: papers ([library] roots) and reports ([reports] roots), told
apart by papers.kind. A search covers the kinds in the current scope (see `scope`). The folders are only read.
Everything written goes to the data folder set in the config.
"""
import contextvars
import hashlib
import os
import re
import sqlite3
import time
from concurrent.futures import ProcessPoolExecutor, TimeoutError as FutTimeout
from pathlib import Path

from . import config

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

SCHEMA = """
CREATE TABLE IF NOT EXISTS papers(
  id INTEGER PRIMARY KEY,
  path TEXT UNIQUE NOT NULL,
  folder TEXT, filename TEXT, title TEXT, year TEXT, journal TEXT, note TEXT,
  mtime REAL, size INTEGER, pages INTEGER, pdf_type TEXT, ocr_pages TEXT,
  status TEXT, error TEXT, indexed_at REAL, fp TEXT, dup_of INTEGER,
  kind TEXT DEFAULT 'paper', source TEXT
);
CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY,
  paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
  page INTEGER, ord INTEGER, is_ref INTEGER DEFAULT 0, text TEXT
);
CREATE INDEX IF NOT EXISTS chunks_paper ON chunks(paper_id);
CREATE TABLE IF NOT EXISTS vecs(
  chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,
  v BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS meta(
  path TEXT PRIMARY KEY, doi TEXT, title TEXT, authors TEXT, journal TEXT, year TEXT,
  source TEXT, checked_at REAL
);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  text, content='chunks', content_rowid='id', tokenize='porter unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
  INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
"""


def connect():
    con = sqlite3.connect(str(config.get().db_path), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=30000")
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(papers)")}
    for c, decl in (("kind", "TEXT DEFAULT 'paper'"), ("source", "TEXT"), ("fhash", "TEXT"), ("uid", "TEXT")):
        if c not in cols:
            con.execute(f"ALTER TABLE papers ADD COLUMN {c} {decl}")
    con.execute("CREATE INDEX IF NOT EXISTS papers_fhash ON papers(fhash)")
    con.execute("CREATE INDEX IF NOT EXISTS papers_uid ON papers(uid)")
    return con


# ---------------------------------------------------------------- identity
# A document is known by what it is, not where it lies: uid is "doi:<doi>" when Crossref found one, else
# "file:<sha256 of the file>". When a file is moved or renamed, an index update finds the same bytes (fhash)
# under the new path and only changes the path: no text extraction, no new vectors. A file whose bytes changed
# but whose text is mostly the same (a re-download, a new copy) is extracted again, and every passage whose text
# is unchanged takes its old vector. Highlights, close readings and "recently read" follow the document.

def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def relink(con, old, new, old_src=None, new_src=None):
    """Move everything keyed to a PDF path (metadata, highlights, close reading, recent reading, projects)."""
    if old == new:
        return
    con.execute("DELETE FROM meta WHERE path=? AND EXISTS (SELECT 1 FROM meta WHERE path=?)", (new, old))
    con.execute("UPDATE meta SET path=? WHERE path=?", (new, old))
    from . import closeread, docnotes, libraries, marks
    for fn in (marks.relink, closeread.relink, docnotes.relink, libraries.relink):
        try:
            fn(old, new) if fn is not libraries.relink else fn(old_src or old, new_src or new)
        except Exception:
            pass


def refresh_uids(con):
    con.execute("UPDATE papers SET uid = (SELECT 'doi:' || lower(trim(m.doi)) FROM meta m WHERE m.path=papers.path "
                "AND m.doi IS NOT NULL AND trim(m.doi) <> '')")
    con.execute("UPDATE papers SET uid = 'file:' || fhash WHERE uid IS NULL AND fhash IS NOT NULL")
    con.commit()


# ---------------------------------------------------------------- scope

KINDS = ("paper", "report")
_scope = contextvars.ContextVar("scope", default=(("paper",), None, "all:paper"))


def scope(name=None):
    """Kinds a search covers. With a scope (sub-library ids, see libraries.py; the old names "paper", "report" and
    "both" still work), sets it for this thread or request and returns its kinds. Without, returns the current kinds."""
    if name is None:
        return _scope.get()[0]
    from . import libraries
    s = libraries.resolve(name)
    _scope.set(s)
    return s[0]


def scope_paths():
    """Path prefixes of the current scope, or None when it covers whole kinds."""
    return _scope.get()[1]


def scope_name():
    return _scope.get()[2]


def _lit(s):
    return "'" + str(s).replace("'", "''") + "'"


def _path_sql(alias, pre):
    col = f"COALESCE({alias}.source, {alias}.path)"
    return "(" + (" OR ".join(f"substr({col}, 1, {len(x)}) = {_lit(x)}" for x in pre) or "0") + ")"


def _kind_sql(alias="p", own=False):
    """SQL condition for documents in the current scope. A document indexed once but also present as a copy in
    another folder counts as in scope when any copy is (own=True: only its own path counts)."""
    kinds = scope()
    sql = f"COALESCE({alias}.kind, 'paper') IN ({','.join(_lit(k) for k in kinds)})"
    pre = scope_paths()
    if pre is not None:
        cond = _path_sql(alias, pre)
        if not own:
            cond = (f"({cond} OR {alias}.id IN (SELECT d.dup_of FROM papers d WHERE d.status='duplicate' "
                    f"AND {_path_sql('d', pre)}))")
        sql += " AND " + cond
    return sql


def scope_copy_ids(con):
    """Ids of documents indexed elsewhere that have a copy inside the current scope's folders."""
    pre = scope_paths()
    if pre is None:
        return set()
    return {r[0] for r in con.execute(f"SELECT dup_of FROM papers d WHERE d.status='duplicate' AND {_path_sql('d', pre)}")}


# ---------------------------------------------------------------- chunking

REFS_RE = re.compile(
    r"^\s*#*\s*\**\s*(references( cited)?|literature cited|bibliography|reference list)\s*\**\s*:?\s*$", re.I)
VOL_PAGES_RE = re.compile(r"\b\d{1,4}\s*(\(\d{1,4}\))?\s*[,:]\s*\d{1,6}\s*[–-]\s*\d{1,6}\b")
AUTHOR_RE = re.compile(r"\b[A-Z][A-Za-z'\-]+,\s+(?:[A-Z]\.\s?){1,3}[,.&]")


def looks_like_refs(text):
    """A reference-list chunk: many 'vol, pages' or 'Surname, A.B.,' patterns."""
    return len(VOL_PAGES_RE.findall(text)) >= 3 or len(AUTHOR_RE.findall(text)) >= 8


def chash(text):
    return re.sub(r"[^a-z]", "", text.lower())[:300]


def clean(text):
    text = text.replace("\xa0", " ").replace("­", "")
    return re.sub(r"-\n(?=[a-z])", "", text)


def chunk_page(md, in_refs, chunk_words, max_words):
    """Split one page of markdown into chunks of about chunk_words. Returns (chunks, in_refs)."""
    paras, chunks, buf, buf_ref = [], [], [], in_refs
    for para in re.split(r"\n\s*\n", clean(md)):
        para = para.strip()
        if not para:
            continue
        if REFS_RE.match(para.splitlines()[0]):
            in_refs = True
        paras.append((re.sub(r"\s+", " ", para), in_refs))

    def flush():
        if buf:
            words = " ".join(buf).split()
            if len(words) > max_words:
                for i in range(0, len(words), chunk_words):
                    piece = words[max(0, i - 30): i + chunk_words]
                    if piece:
                        chunks.append((" ".join(piece), buf_ref))
            else:
                chunks.append((" ".join(words), buf_ref))
            buf.clear()

    for para, ref in paras:
        if ref != buf_ref:
            flush()
            buf_ref = ref
        buf.append(para)
        if sum(len(p.split()) for p in buf) >= chunk_words:
            flush()
    flush()
    chunks = [(c, r or looks_like_refs(c)) for c, r in chunks if len(c.split()) >= 8 and c.count("....") < 3]
    return chunks, in_refs


def extract(path, chunk_words=300, max_words=450):
    """Runs in a worker process. Returns page chunks and the text/scan classification."""
    import pdf_inspector as p

    try:
        res = p.extract_pages_markdown(path)
        try:  # multi-column pages read straight across get re-read in column order (see layout.py)
            from . import layout
            fixed = layout.fix_pages(path, {pg.page + 1: pg.markdown or "" for pg in res.pages})[0] if layout.ENABLED else {}
        except Exception:
            fixed = {}
        in_refs, out = False, []
        for pg in res.pages:
            chunks, in_refs = chunk_page(fixed.get(pg.page + 1, pg.markdown or ""), in_refs, chunk_words, max_words)
            out.extend((pg.page + 1, i, c, int(r)) for i, (c, r) in enumerate(chunks))
        ocr = [n + 1 for n in (res.pages_needing_ocr or [])]
        n_pages = len(res.pages)
        pdf_type = "scanned" if n_pages and len(ocr) >= 0.5 * n_pages else ("mixed" if ocr else "text")
        if fixed:  # the fingerprint stays that of the extractor's own text, so a re-read paper keeps its identity
            first, ir = [], False
            for pg in res.pages:
                cs, ir = chunk_page(pg.markdown or "", ir, chunk_words, max_words)
                first.extend(c for c, _ in cs)
                if len(first) >= 3:
                    break
        else:
            first = [c for _, _, c, _ in out[:3]]
        fp = hashlib.sha1(" ".join(first[:3]).encode()).hexdigest() if first else None
        return {"ok": True, "chunks": out, "fp": fp, "pages": n_pages, "ocr": ocr, "pdf_type": pdf_type, "reordered": sorted(fixed)}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


# ---------------------------------------------------------------- library scan

def topic_of(path, root):
    cfg = config.get()
    if cfg["library"]["topics"] != "subfolder":
        return root.name
    rel = Path(path).relative_to(root)
    return rel.parts[0] if len(rel.parts) > 1 else root.name


def _walk(root, exts, exclude):
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in exclude and not x.startswith(".")]
        for n in names:
            if n.lower().endswith(exts) and not n.startswith(("~$", ".")):
                yield str(Path(d) / n)


def scan_library(convert_files=False, log=print):
    """Return {pdf_path: (topic, kind, source)} for every PDF under the paper and report folders.

    Report folders may also hold Word and HTML files: their PDF lives in <data_dir>/converted, and source is the
    original. With convert_files, missing or outdated PDFs are made now; without, such files are listed with the
    PDF path they will get, so the caller can count them as new."""
    from . import convert
    cfg = config.get()
    exclude = set(cfg["library"]["exclude"])
    pattern = re.compile(cfg["library"]["topic_pattern"]) if cfg["library"]["topic_pattern"] else None
    found = {}
    for root in cfg.roots:
        if not root.is_dir():
            continue
        for full in _walk(root, (".pdf",), exclude):
            topic = topic_of(full, root)
            if pattern and not pattern.search(topic):
                continue
            found[full] = (topic, "paper", None)
    for root in cfg.report_roots:
        if not root.is_dir():
            continue
        for full in _walk(root, (".pdf",) + convert.EXTS, exclude):
            topic = topic_of(full, root)
            if not full.lower().endswith(".pdf"):
                pdf = convert.target(full, root)
                if convert_files and not convert.fresh(full, pdf):
                    try:
                        log(f"converting {os.path.basename(full)} to PDF")
                        convert.to_pdf(full, pdf)
                    except Exception as e:
                        log(f"  could not convert {os.path.basename(full)}: {e}")
                        continue
                found[str(pdf)] = (topic, "report", full)
            else:
                found.setdefault(full, (topic, "report", None))
    return found


def pending():
    """What an index update would do, per kind, without doing it: files in the folders, files new or changed since
    the last update, files gone, and passages without a vector. Fast: only file dates and sizes are read."""
    from . import convert
    cfg = config.get()
    con = connect()
    known = {r["path"]: r for r in con.execute("SELECT path, mtime, size, status, kind FROM papers")}
    out = {k: {"files": 0, "new": 0, "removed": 0, "unembedded": 0, "indexed": 0,
               "folders": [str(r) for r in (cfg.roots if k == "paper" else cfg.report_roots)]} for k in KINDS}
    found = scan_library()
    for path, (_, kind, src) in found.items():
        o = out[kind]
        o["files"] += 1
        row = known.get(path)
        if src and not convert.fresh(src, Path(path)):
            o["new"] += 1
            continue
        try:
            st = os.stat(path)
        except OSError:
            o["new"] += 1
            continue
        if not row or row["mtime"] != st.st_mtime or row["size"] != st.st_size or row["status"] == "error":
            o["new"] += 1
    for path, row in known.items():
        if path not in found:
            out[row["kind"] or "paper"]["removed"] += 1
    for kind, n in con.execute("SELECT p.kind, COUNT(*) FROM papers p WHERE status IN ('ok','duplicate') GROUP BY p.kind"):
        out[kind or "paper"]["indexed"] = n
    for kind, n in con.execute("SELECT p.kind, COUNT(*) FROM chunks c JOIN papers p ON p.id=c.paper_id "
                               "LEFT JOIN vecs v ON v.chunk_id=c.id WHERE v.chunk_id IS NULL GROUP BY p.kind"):
        out[kind or "paper"]["unembedded"] = n
    return out


def guess_from_filename(fn):
    stem = re.sub(r"\.pdf$", "", fn, flags=re.I)
    parts = stem.split("_")
    year = re.search(r"(19|20)\d{2}", parts[0])
    title = parts[-1] if len(parts) >= 3 else None
    if title and re.fullmatch(r"[\d.\-]+", title):  # "year_topic_date": the last part is a date, not the title
        title = stem
    return (year.group(0) if year else None), title


# ---------------------------------------------------------------- update

def update(workers=None, timeout=180, log=print, only=None, embed_after=True, meta_after=True):
    """Index new or changed PDFs, drop deleted ones, then embed and fetch metadata."""
    cfg = config.get()
    workers = workers or cfg["index"]["workers"]
    cw, mw = cfg["index"]["chunk_words"], cfg["index"]["max_words"]
    con = connect()
    found = scan_library(convert_files=True, log=log)
    if only:
        only = {str(Path(o).resolve()) for o in only}
        found = {p: f for p, f in found.items() if p in only}
    known = {r["path"]: dict(r) for r in con.execute("SELECT id, path, mtime, size, status, fhash, source FROM papers")}

    # fingerprints for documents indexed before fingerprints existed (read once, never again)
    for path, row in known.items():
        if not row["fhash"] and path in found:
            try:
                row["fhash"] = file_hash(found[path][2] or path)
                con.execute("UPDATE papers SET fhash=? WHERE id=?", (row["fhash"], row["id"]))
            except OSError:
                pass
    con.commit()

    # moved or renamed: same bytes under a new path keep their row, passages and vectors
    gone = {} if only else {p: r for p, r in known.items() if p not in found}
    moved = 0
    fresh_hash = {}
    if gone:
        by_hash = {}
        for r in gone.values():
            if r["fhash"]:
                by_hash.setdefault(r["fhash"], []).append(r)
        for path in [p for p in found if p not in known]:
            folder, kind, src = found[path]
            try:
                h = fresh_hash[path] = file_hash(src or path)
            except OSError:
                continue
            if not by_hash.get(h):
                continue
            row = by_hash[h].pop(0)
            st = os.stat(path)
            con.execute("UPDATE papers SET path=?, folder=?, kind=?, source=?, filename=?, mtime=?, size=? WHERE id=?",
                        (path, folder, kind, src, os.path.basename(src or path), st.st_mtime, st.st_size, row["id"]))
            relink(con, row["path"], path, row["source"], src)
            # a title that was taken from the old file name follows the new name
            t_old = (con.execute("SELECT title FROM papers WHERE id=?", (row["id"],)).fetchone() or [None])[0]
            stem = lambda f: re.sub(r"\.(pdf|docx?|html?|rtf|odt)$", "", f or "", flags=re.I)
            if t_old and t_old.strip() in stem(os.path.basename(row["source"] or row["path"])):
                con.execute("UPDATE papers SET title=? WHERE id=?", (stem(os.path.basename(src or path)), row["id"]))
            del gone[row["path"]]
            known[path] = dict(row, path=path, mtime=st.st_mtime, size=st.st_size)
            moved += 1
        con.commit()
        if moved:
            log(f"{moved} moved or renamed files kept their index")

    todo = []
    for path in found:
        st = os.stat(path)
        row = known.get(path)
        orphan = row and row["status"] == "duplicate" and not con.execute(
            "SELECT 1 FROM papers WHERE id=(SELECT dup_of FROM papers WHERE path=?)", (path,)).fetchone()
        if row and not orphan and row["mtime"] == st.st_mtime and row["size"] == st.st_size \
                and row["status"] != "error":
            continue
        todo.append(path)

    # vectors that new or changed files can reuse when a passage's text is unchanged
    reuse = {}
    old_ids = [r["id"] for r in gone.values()] + [known[p]["id"] for p in todo if p in known]
    for i in range(0, len(old_ids), 500):
        part = old_ids[i:i + 500]
        for r in con.execute("SELECT c.text, v.v FROM chunks c JOIN vecs v ON v.chunk_id=c.id WHERE c.paper_id IN (%s)"
                             % ",".join("?" * len(part)), part):
            reuse[chash(r["text"])] = r["v"]
    gone_owner = {}
    gone_ids = {r["id"]: r for r in gone.values()}
    if gone_ids:
        ids = list(gone_ids)
        for i in range(0, len(ids), 500):
            part = ids[i:i + 500]
            for r in con.execute("SELECT paper_id, text FROM chunks WHERE paper_id IN (%s)" % ",".join("?" * len(part)), part):
                gone_owner.setdefault(chash(r["text"]), set()).add(r["paper_id"])

    notes = {}
    for path, (folder, kind, src) in found.items():
        con.execute("UPDATE papers SET folder=?, kind=?, source=? WHERE path=?", (folder, kind, src, path))
    con.commit()

    hash_owner = {}
    skip = set(todo)
    for r in con.execute("SELECT c.paper_id, c.text, p.path FROM chunks c JOIN papers p ON p.id=c.paper_id"):
        if r["path"] not in skip and r["paper_id"] not in gone_ids:
            hash_owner.setdefault(chash(r["text"]), set()).add(r["paper_id"])

    def find_dup(chunks):
        hs = {chash(c) for _, _, c, _ in chunks if len(c) > 200}
        if len(hs) < 3:
            return None
        counts = {}
        for h in hs:
            for pid in hash_owner.get(h, ()):
                counts[pid] = counts.get(pid, 0) + 1
        best = max(counts.items(), key=lambda x: x[1], default=None)
        return best[0] if best and best[1] >= 0.5 * len(hs) else None

    def same_as_gone(chunks):
        """The removed document most of whose passages this new file repeats (a re-downloaded or edited copy)."""
        hs = {chash(c) for _, _, c, _ in chunks if len(c) > 200}
        counts = {}
        for h in hs:
            for pid in gone_owner.get(h, ()):
                counts[pid] = counts.get(pid, 0) + 1
        best = max(counts.items(), key=lambda x: x[1], default=None)
        return gone_ids[best[0]] if best and len(hs) >= 3 and best[1] >= 0.5 * len(hs) else None

    log(f"{len(found)} PDFs in the folders, {len(todo)} to index, {len(gone)} removed")
    done = errors = 0
    t0 = time.time()
    if todo:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = {path: ex.submit(extract, path, cw, mw) for path in todo}
            for path, fut in futs.items():
                try:
                    res = fut.result(timeout=timeout)
                except FutTimeout:
                    res = {"ok": False, "error": "timeout"}
                except Exception as e:
                    res = {"ok": False, "error": f"{type(e).__name__}: {e}"}
                st = os.stat(path)
                folder, kind, src = found[path]
                fn = os.path.basename(src or path)
                meta = notes.get(fn, {})
                fy, ft = guess_from_filename(fn)
                title = meta.get("title") or ft or re.sub(r"\.(pdf|docx?|html?|rtf|odt)$", "", fn, flags=re.I)
                con.execute("DELETE FROM papers WHERE path=?", (path,))
                if res["ok"]:
                    dup = find_dup(res["chunks"]) if res["chunks"] else None
                    status = "duplicate" if dup else ("ok" if res["chunks"] else "empty")
                    cur = con.execute(
                        "INSERT INTO papers(path, folder, filename, title, year, journal, note, mtime, size, pages, "
                        "pdf_type, ocr_pages, status, indexed_at, fp, dup_of, kind, source) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (path, folder, fn, title, meta.get("year") or fy, meta.get("journal"), meta.get("note"),
                         st.st_mtime, st.st_size, res["pages"], res["pdf_type"], ",".join(map(str, res["ocr"])),
                         status, time.time(), res["fp"], dup, kind, src))
                    pid = cur.lastrowid
                    try:
                        con.execute("UPDATE papers SET fhash=? WHERE id=?", (fresh_hash.get(path) or file_hash(src or path), pid))
                    except OSError:
                        pass
                    if not dup:
                        con.executemany("INSERT INTO chunks(paper_id, page, ord, is_ref, text) VALUES (?,?,?,?,?)",
                                        [(pid, pg, o, r, c) for pg, o, c, r in res["chunks"]])
                        for _, _, c, _ in res["chunks"]:
                            hash_owner.setdefault(chash(c), set()).add(pid)
                        if reuse:
                            con.executemany("INSERT OR IGNORE INTO vecs(chunk_id, v) VALUES (?,?)",
                                            [(r["id"], reuse[chash(r["text"])]) for r in con.execute(
                                                "SELECT id, text FROM chunks WHERE paper_id=?", (pid,)) if chash(r["text"]) in reuse])
                    old = same_as_gone(res["chunks"]) if res["chunks"] and gone_owner else None
                    if old and old["path"] in gone:
                        relink(con, old["path"], path, old["source"], src)
                        log(f"  {fn}: same document as the removed {os.path.basename(old['source'] or old['path'])}")
                else:
                    errors += 1
                    con.execute("INSERT INTO papers(path, folder, filename, title, year, mtime, size, status, error, "
                                "indexed_at, kind, source) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                (path, folder, fn, title, meta.get("year") or fy, st.st_mtime, st.st_size,
                                 "error", res["error"], time.time(), kind, src))
                done += 1
                if done % 25 == 0 or done == len(todo):
                    con.commit()
                    log(f"  {done}/{len(todo)}  ({time.time() - t0:.0f}s)")
        con.commit()
        con.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('optimize')")
        con.commit()
    removed = 0
    for row in gone.values():
        con.execute("DELETE FROM papers WHERE id=?", (row["id"],))
        removed += 1
    con.commit()
    orphans = [r["path"] for r in con.execute(
        "SELECT path FROM papers WHERE dup_of IS NOT NULL AND dup_of NOT IN (SELECT id FROM papers)")]
    if orphans:
        update(workers=workers, timeout=timeout, log=log, only=orphans, embed_after=False, meta_after=False)
    if embed_after:
        embed(log=log)
    if meta_after and cfg["metadata"]["crossref"]:
        try:
            from . import meta as _meta
            _meta.update_meta(log=log)
        except Exception as e:
            log(f"metadata lookup skipped: {e}")
    refresh_uids(con)
    shared = con.execute("SELECT COUNT(*) FROM (SELECT uid FROM papers WHERE status='ok' AND uid LIKE 'doi:%' "
                         "GROUP BY uid HAVING COUNT(*) > 1)").fetchone()[0]
    if shared:
        log(f"{shared} DOIs belong to more than one file (other versions or copies with different text)")
    return {"in_library": len(found), "indexed": done, "errors": errors, "removed": removed, "moved": moved}


# ---------------------------------------------------------------- embeddings

_model = {}


def reread_columns(workers=None, log=print, only=None, restore=False):
    """Re-read papers whose multi-column pages were stored read straight across (see layout.py).

    Each paper keeps its row, id and fingerprint: only its passages are replaced, vectors of unchanged passages are
    kept and the rest are embedded afterwards. Without `only`, every indexed paper is checked; a paper with no
    mixed page is left as it is, unless `restore` (for papers re-read before the check was corrected). Returns the papers that were re-read with their re-read pages."""
    cfg = config.get()
    cw, mw = cfg["index"]["chunk_words"], cfg["index"]["max_words"]
    con = connect()
    rows = [dict(r) for r in con.execute("SELECT id, path FROM papers WHERE status='ok'")]
    if only:
        only = {str(Path(o).resolve()) for o in only}
        rows = [r for r in rows if r["path"] in only]
    log(f"checking {len(rows)} papers for mixed columns")
    changed = []
    with ProcessPoolExecutor(max_workers=workers or cfg["index"]["workers"]) as ex:
        futs = {ex.submit(extract, r["path"], cw, mw): r for r in rows}
        for k, fut in enumerate(futs, 1):
            r = futs[fut]
            try:
                res = fut.result(timeout=300)
            except Exception as e:
                log(f"  {os.path.basename(r['path'])}: {type(e).__name__}")
                continue
            if not res.get("ok") or not (res.get("reordered") or restore) or not res["chunks"]:  # restore: a page no longer judged mixed gets the extractor's text back
                continue
            if [x["text"] for x in con.execute("SELECT text FROM chunks WHERE paper_id=? ORDER BY page, ord", (r["id"],))] \
                    == [c for _, _, c, _ in sorted(res["chunks"], key=lambda t: (t[0], t[1]))]:
                continue  # already stored in column order
            keep = {chash(x["text"]): x["v"] for x in con.execute(
                "SELECT c.text, v.v FROM chunks c JOIN vecs v ON v.chunk_id=c.id WHERE c.paper_id=?", (r["id"],))}
            con.execute("DELETE FROM chunks WHERE paper_id=?", (r["id"],))
            con.executemany("INSERT INTO chunks(paper_id, page, ord, is_ref, text) VALUES (?,?,?,?,?)",
                            [(r["id"], pg, o, ref, c) for pg, o, c, ref in res["chunks"]])
            con.executemany("INSERT OR IGNORE INTO vecs(chunk_id, v) VALUES (?,?)",
                            [(x["id"], keep[chash(x["text"])]) for x in con.execute(
                                "SELECT id, text FROM chunks WHERE paper_id=?", (r["id"],)) if chash(x["text"]) in keep])
            con.execute("UPDATE papers SET indexed_at=? WHERE id=?", (time.time(), r["id"]))
            con.commit()
            changed.append({"id": r["id"], "path": r["path"], "pages": res["reordered"]})
            log(f"  re-read {os.path.basename(r['path'])}: pages {', '.join(map(str, res['reordered']))}")
            if k % 50 == 0:
                log(f"  {k}/{len(rows)} checked")
    if changed:
        con.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('optimize')")
        con.commit()
        embed(log=log)
    log(f"{len(changed)} papers re-read in column order")
    return changed


def pick_device(device=None):
    import torch

    dev = device or config.get()["index"]["device"]
    if dev != "auto":
        return dev
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def get_model(device=None):
    from sentence_transformers import SentenceTransformer

    dev = pick_device(device)
    if dev not in _model:
        m = SentenceTransformer(config.get()["index"]["embed_model"], trust_remote_code=True, device=dev)
        m.max_seq_length = 1024
        if dev != "cpu":
            m.half()
        _model[dev] = m
    return _model[dev]


def embed(batch=256, log=print):
    """Embed every chunk that has no vector yet. Safe to stop and rerun."""
    import numpy as np

    con = connect()
    ids = [r[0] for r in con.execute(
        "SELECT c.id FROM chunks c LEFT JOIN vecs v ON v.chunk_id=c.id WHERE v.chunk_id IS NULL ORDER BY c.id")]
    if not ids:
        return 0
    model = get_model()
    log(f"embedding {len(ids)} chunks on {pick_device()}")
    t0 = time.time()
    for i in range(0, len(ids), batch):
        part = ids[i:i + batch]
        rows = con.execute("SELECT id, text FROM chunks WHERE id IN (%s)" % ",".join("?" * len(part)), part).fetchall()
        vecs = model.encode(["search_document: " + r["text"] for r in rows], batch_size=32,
                            normalize_embeddings=True, convert_to_numpy=True)
        vecs = np.nan_to_num(vecs).astype(np.float16)
        con.executemany("INSERT OR REPLACE INTO vecs(chunk_id, v) VALUES (?,?)",
                        [(r["id"], v.tobytes()) for r, v in zip(rows, vecs)])
        con.commit()
        n = min(i + batch, len(ids))
        el = time.time() - t0
        log(f"  {n}/{len(ids)}  ({el / 60:.1f} min, ~{el / n * (len(ids) - n) / 60:.0f} min left)")
    return len(ids)


_vec_cache = {}


def load_vectors(con):
    """All chunk vectors as one matrix, cached per process until their count or newest id changes."""
    import numpy as np

    n = tuple(con.execute("SELECT COUNT(*), MAX(chunk_id) FROM vecs").fetchone())  # re-read passages get new ids
    if _vec_cache.get("n") != n:
        rows = con.execute("SELECT v.chunk_id, v.v, c.is_ref, p.folder, p.kind, COALESCE(p.source, p.path), p.id FROM vecs v JOIN chunks c ON c.id=v.chunk_id "
                           "JOIN papers p ON p.id=c.paper_id").fetchall()
        _vec_cache.update(
            n=n,
            ids=np.array([r[0] for r in rows], dtype=np.int64),
            refs=np.array([r[2] for r in rows], dtype=bool),
            folders=np.array([r[3] or "" for r in rows]),
            kinds=np.array([r[4] or "paper" for r in rows]),
            paths=np.array([r[5] or "" for r in rows]),
            pids=np.array([r[6] for r in rows], dtype=np.int64),
            mat=np.vstack([np.frombuffer(r[1], dtype=np.float16) for r in rows]).astype(np.float32)
            if rows else np.zeros((0, 768), np.float32))
    return _vec_cache


# ---------------------------------------------------------------- search

STOP = set("""a an the and or of in on at to for from by with without as is are was were be been being this that
these those it its into than then there their they we our us you your he she his her which who whom whose what when where
why how not no but if so such can could may might will would should do does did done has have had also about over under
between during through via per vs versus more most less least very much many some any each other both either neither
i me my mine""".split())
TOKEN_RE = re.compile(r'"[^"]+"|[\w\-]+', re.U)


def build_match(query):
    terms = []
    for tok in TOKEN_RE.findall(query):
        if tok.startswith('"'):
            phrase = tok.strip('"').strip()
            if phrase:
                terms.append('"' + phrase.replace('"', "") + '"')
            continue
        for part in tok.split("-"):
            t = part.lower()
            if t and t not in STOP and (len(t) > 1 or t.isdigit()):
                terms.append('"' + t + '"')
    uniq = list(dict.fromkeys(terms))
    return " OR ".join(uniq), [t.strip('"') for t in uniq]


def vector_hits(con, query, k, folder=None, include_refs=False):
    import numpy as np

    vc = load_vectors(con)
    if not len(vc["ids"]):
        return []
    q = get_model("cpu").encode(["search_query: " + query], normalize_embeddings=True)[0].astype(np.float32)
    sims = vc["mat"] @ q
    mask = np.ones(len(sims), bool)
    if not include_refs:
        mask &= ~vc["refs"]
    if folder:
        mask &= np.char.startswith(vc["folders"].astype(str), folder)
    mask &= np.isin(vc["kinds"], scope())
    pre = scope_paths()
    if pre is not None:
        inside = np.zeros(len(sims), bool)
        for x in pre:
            inside |= np.char.startswith(vc["paths"].astype(str), x)
        copies = scope_copy_ids(con)
        if copies:
            inside |= np.isin(vc["pids"], list(copies))
        mask &= inside
    sims = np.where(mask, sims, -2)
    top = np.argsort(-sims)[:k]
    return [(int(vc["ids"][i]), float(sims[i])) for i in top if sims[i] > -2]


def keyword_hits(con, match, k, folder=None, include_refs=False):
    where, args = ["chunks_fts MATCH ?", _kind_sql()], [match]
    if not include_refs:
        where.append("c.is_ref = 0")
    if folder:
        where.append("p.folder LIKE ?")
        args.append(f"{folder}%")
    sql = f"""SELECT c.id, -bm25(chunks_fts) AS s FROM chunks_fts JOIN chunks c ON c.id=chunks_fts.rowid
              JOIN papers p ON p.id=c.paper_id WHERE {' AND '.join(where)} ORDER BY bm25(chunks_fts) LIMIT ?"""
    return [(r[0], r[1]) for r in con.execute(sql, args + [k])]


def highlight(text, terms):
    if not terms:
        return text
    stems = sorted({t.lower()[:max(4, len(t) - 2)] if " " not in t else t.lower() for t in terms}, key=len, reverse=True)
    pat = re.compile(r"\b(" + "|".join(re.escape(s) for s in stems) + r")[\w\-]*", re.I)
    return pat.sub(lambda m: "<<" + m.group(0) + ">>", text)


PAPER_SQL = ("SELECT c.id, c.page, c.text, p.id AS pid, p.filename, p.folder, COALESCE(m.title, p.title) AS title, "
             "COALESCE(m.year, p.year) AS year, COALESCE(m.journal, p.journal) AS journal, m.authors, m.doi, "
             "p.note, p.path, p.kind, p.source FROM chunks c JOIN papers p ON p.id=c.paper_id LEFT JOIN meta m ON m.path=p.path ")


def paper_info(r, dups=None):
    info = {"id": r["pid"], "file": r["filename"], "title": r["title"], "year": r["year"], "journal": r["journal"],
            "authors": r["authors"], "doi": r["doi"], "folder": r["folder"], "pdf": r["path"], "note": r["note"],
            "kind": r["kind"] or "paper", "source": r["source"]}
    if dups and r["pid"] in dups:
        info["copies"] = dups[r["pid"]]
        if not info["note"]:
            info["note"] = next((c["note"] for c in dups[r["pid"]] if c["note"]), None)
    return info


def search(query, limit=10, by_paper=False, folder=None, include_refs=False, per_paper=3, mode="hybrid", max_per_paper=None):
    """mode: hybrid (default), keyword or vector. Hybrid merges both rankings by reciprocal rank fusion.
    max_per_paper (passage mode only): keep at most this many passages from one paper, so a few papers
    with many matching passages do not crowd out the rest."""
    con = connect()
    match, terms = build_match(query)
    if mode != "keyword" and con.execute("SELECT 1 FROM vecs LIMIT 1").fetchone() is None:
        mode = "keyword"
    pool = max(100, limit * (10 if by_paper or max_per_paper else 3))
    kw = keyword_hits(con, match, pool, folder, include_refs) if match and mode != "vector" else []
    vec = vector_hits(con, query, pool, folder, include_refs) if mode != "keyword" else []

    fused = {}
    for src, hits in (("keyword", kw), ("vector", vec)):
        for rank, (cid, s) in enumerate(hits):
            e = fused.setdefault(cid, {"rrf": 0.0, "found_by": [], "sim": None, "bm25": None})
            e["rrf"] += 1.0 / (60 + rank + 1)
            e["found_by"].append(src)
            e["sim" if src == "vector" else "bm25"] = round(s, 3)
    order = sorted(fused.items(), key=lambda x: -x[1]["rrf"])
    if not order:
        return {"query": query, "mode": mode, "terms": terms, "results": []}

    ids = [cid for cid, _ in order]
    rows = {r["id"]: r for r in con.execute(PAPER_SQL + "WHERE c.id IN (%s)" % ",".join("?" * len(ids)), ids)}
    dups = {}
    for d in con.execute("SELECT dup_of, path, folder, note FROM papers WHERE dup_of IS NOT NULL"):
        dups.setdefault(d["dup_of"], []).append({"pdf": d["path"], "folder": d["folder"], "note": d["note"]})

    def passage(cid, e):
        r = rows[cid]
        return {"chunk_id": cid, "page": r["page"], "score": round(e["rrf"] * 1000, 2), "found_by": e["found_by"],
                "similarity": e["sim"], "bm25": e["bm25"], "passage": strip_line_numbers(r["text"]) if paper_numbered(r["pid"]) else r["text"],
                "highlighted": highlight(r["text"], terms)}

    if not by_paper:
        if max_per_paper:
            seen, kept = {}, []
            for cid, e in order:
                pid = rows[cid]["pid"]
                if seen.get(pid, 0) < max_per_paper:
                    seen[pid] = seen.get(pid, 0) + 1
                    kept.append((cid, e))
            order = kept
        return {"query": query, "mode": mode, "terms": terms, "results": [
            dict(rank=i + 1, paper=paper_info(rows[cid], dups), **passage(cid, e))
            for i, (cid, e) in enumerate(order[:limit])]}

    papers = {}
    for cid, e in order:
        r = rows[cid]
        p = papers.setdefault(r["pid"], {"info": paper_info(r, dups), "hits": []})
        if len(p["hits"]) < per_paper:
            p["hits"].append((cid, e))
    ranked = sorted(((sum([e["rrf"] for _, e in p["hits"]][:1]) + 0.5 * sum(e["rrf"] for _, e in p["hits"][1:]), p)
                     for p in papers.values()), key=lambda x: -x[0])[:limit]
    total = sum(a for a, _ in ranked) or 1
    return {"query": query, "mode": mode, "terms": terms, "results": [
        {"rank": i + 1, "score": round(a * 1000, 2), "share": round(100 * a / total, 1), "paper": p["info"],
         "passages": [passage(cid, e) for cid, e in p["hits"]]}
        for i, (a, p) in enumerate(ranked)]}


SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[])")


def key_sentences(query, chunk_ids):
    """Score each sentence of the given chunks against the query; mark the 1-2 most relevant."""
    import numpy as np

    con = connect()
    rows = con.execute("SELECT id, text FROM chunks WHERE id IN (%s)" % ",".join("?" * len(chunk_ids)),
                       list(chunk_ids)).fetchall()
    sents = [(r["id"], s) for r in rows for s in SENT_RE.split(r["text"]) if s.strip()]
    if not sents:
        return {}
    m = get_model()
    q = m.encode(["search_query: " + query], normalize_embeddings=True)[0].astype(np.float32)
    v = m.encode(["search_document: " + s for _, s in sents], batch_size=64, normalize_embeddings=True)
    sims = np.nan_to_num(v.astype(np.float32)) @ q
    out = {}
    for (cid, s), sc in zip(sents, sims):
        out.setdefault(cid, []).append({"text": s, "score": round(float(sc), 3), "key": False})
    for lst in out.values():
        ranked = sorted(range(len(lst)), key=lambda i: -lst[i]["score"])
        best = lst[ranked[0]]["score"]
        for i in ranked[:2]:
            if lst[i]["score"] >= best - 0.04 and len(lst[i]["text"].split()) >= 5:
                lst[i]["key"] = True
        if not any(x["key"] for x in lst):
            lst[ranked[0]]["key"] = True
    return out



# Accepted manuscripts print a line number in the margin, and text extraction puts it between the words ("As 390 zircon
# ages get younger ... 391 and magmatic rocks"). Margin numbers form runs that grow by 1; ordinary numbers do not.
_NUM_ANY = re.compile(r"(?<!\S)\d{1,4}(?!\S)")
_NUM = re.compile(r"(?<!\S)\d{1,4}(?=\s+[A-Za-z(\[*{\"\u201c])")  # followed by text, not by a dash as in "1 - from ..."


def line_number_chains(text):
    chains = []
    for m in _NUM.finditer(text or ""):
        v = int(m.group())
        for c in reversed(chains):
            if c[-1][1] + 1 == v and m.start() - c[-1][0] >= 30:  # a margin number sits a text line after the last
                c.append((m.start(), v))
                break
        else:
            chains.append([(m.start(), v)])
    out = []
    for c in chains:
        if len(c) < 4:
            continue
        gaps = sorted(b[0] - a[0] for a, b in zip(c, c[1:]))
        med = gaps[len(gaps) // 2]
        # margin numbers are one text line apart, so their gaps are alike; a numbered list has uneven gaps
        if sum(0.6 * med <= g <= 1.6 * med for g in gaps) >= 0.75 * len(gaps):
            out.append(c)
    return out


def strip_line_numbers(text):
    """The passage without its margin line numbers (a passage that has none is returned unchanged)."""
    spans = sorted((p, p + len(str(v))) for c in line_number_chains(text) for p, v in c)
    if not spans:
        return text
    out, last = [], 0
    for a, b in spans:
        out.append(text[last:a])
        last = b
    out.append(text[last:])
    return re.sub(r"[ \t]{2,}", " ", "".join(out))


def strip_quote_numbers(quote, passage):
    """The quote without the margin line numbers found in its passage."""
    vals = {v for c in line_number_chains(passage) for _, v in c}
    if not vals:
        return quote
    return re.sub(r"[ \t]{2,}", " ", _NUM_ANY.sub(lambda m: "" if int(m.group()) in vals else m.group(), quote))


_numbered = {}


def paper_numbered(pid):
    """True if the paper is a manuscript with margin line numbers: they run through many of its passages. A numbered
    list in one passage of an ordinary paper does not count."""
    if pid not in _numbered:
        rows = connect().execute("SELECT text FROM chunks WHERE paper_id=? AND is_ref=0", (pid,)).fetchall()
        _numbered[pid] = bool(rows) and sum(1 for r in rows if line_number_chains(r[0])) >= 0.2 * len(rows)
    return _numbered[pid]


def stats():
    con = connect()
    q = lambda s: con.execute(s).fetchone()[0]
    return {"papers": q("SELECT COUNT(*) FROM papers"), "chunks": q("SELECT COUNT(*) FROM chunks"),
            "vectors": q("SELECT COUNT(*) FROM vecs"), "with_metadata": q("SELECT COUNT(*) FROM meta WHERE title IS NOT NULL"),
            "status": {r[0]: r[1] for r in con.execute("SELECT status, COUNT(*) FROM papers GROUP BY status")},
            "pdf_type": {r[0]: r[1] for r in con.execute("SELECT pdf_type, COUNT(*) FROM papers GROUP BY pdf_type")},
            "db_mb": round(config.get().db_path.stat().st_size / 1e6, 1) if config.get().db_path.exists() else 0}
