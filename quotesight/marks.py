"""The user's own highlights on PDF pages, each with a stance (support / refute / context).

Stored in <data_dir>/highlights.json, keyed to the PDF path so they survive re-indexing (paper ids can change).
They stay on this computer and are never sent to the LLM.
"""
import json
import os
import time

from . import config, core

STANCES = ("support", "refute", "context", "core", "method", "notable")  # the last three: kinds used while close reading
_PAPER_SQL = ("SELECT p.id, p.filename AS file, p.folder, p.path AS pdf, p.note, COALESCE(m.title, p.title) AS title, "
              "m.authors, COALESCE(m.year, p.year) AS year, COALESCE(m.journal, p.journal) AS journal, m.doi "
              "FROM papers p LEFT JOIN meta m ON m.path=p.path WHERE ")


def path():
    return config.get().data_dir / "highlights.json"


def load():
    try:
        return json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save(items):
    tmp = path().with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path())


def list_marks():
    con = core.connect()
    out = []
    for m in reversed(load()):
        row = con.execute(_PAPER_SQL + "p.path=?", (m.get("pdf"),)).fetchone()
        out.append(dict(m, paper=dict(row) if row else {"file": os.path.basename(m.get("pdf") or ""), "pdf": m.get("pdf")}))
    return out


def add(paper_id, page, text, stance):
    text = " ".join((text or "").split())
    if stance not in STANCES or len(text) < 8:
        raise ValueError("bad highlight")
    row = core.connect().execute(_PAPER_SQL + "p.id=?", (paper_id,)).fetchone()
    if not row:
        raise ValueError("paper not found")
    items = load()
    m = {"id": time.strftime("%Y%m%d-%H%M%S") + f"-{len(items)}", "time": time.time(), "pdf": row["pdf"],
         "page": int(page), "text": text, "stance": stance}
    items.append(m)
    _save(items)
    return dict(m, paper=dict(row))


def update(mid, stance):
    items = load()
    for m in items:
        if m["id"] == mid and stance in STANCES:
            m["stance"] = stance
            _save(items)
            return True
    return False


def set_note(mid, note):
    """Your note under a highlight (shown under its card); an empty note removes it."""
    items = load()
    for m in items:
        if m["id"] == mid:
            m["note"] = str(note or "").strip()[:4000]
            _save(items)
            return True
    return False


def set_text(mid, text, page):
    """A highlight re-selected on the PDF: new text and page, same kind and note."""
    text = " ".join(str(text or "").split())
    if len(text) < 8:
        return False
    items = load()
    for m in items:
        if m["id"] == mid:
            m["text"], m["page"] = text, int(page or m.get("page") or 1)
            _save(items)
            return True
    return False


def delete(mid):
    items = load()
    keep = [m for m in items if m["id"] != mid]
    if len(keep) == len(items):
        return False
    _save(keep)
    return True


def relink(old, new):
    """A document moved: its highlights follow it."""
    items = load()
    hit = False
    for m in items:
        if m.get("pdf") == old:
            m["pdf"] = new
            hit = True
    if hit:
        _save(items)
