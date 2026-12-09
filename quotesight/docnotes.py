"""Your notes on a whole document, kept on this computer: a free note, figures you framed on the PDF, a cover, and
your own tag list (once you edit the tags the AI gave it).

A figure is stored as its page and a box on that page (fractions of the page width and height, so it fits any zoom),
never as a picture: the board draws it from the PDF each time. Stored in <data_dir>/docnotes.json, keyed to the PDF
path; when a file moves, core.relink moves its entry with it.
"""
import json
import os
import time

from . import config


def _file():
    return config.get().data_dir / "docnotes.json"


def _all():
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(d):
    f = _file()
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def get(pdf):
    return _all().get(pdf) or {"note": "", "figures": [], "cover": None}


def _box(b):
    b = [max(0.0, min(1.0, float(x))) for x in (b or [])[:4]]
    return b if len(b) == 4 and b[2] - b[0] > 0.01 and b[3] - b[1] > 0.01 else None


def update(pdf, body):
    """Change the note, add / edit / remove a figure, or set the cover. Returns the document's entry."""
    d = _all()
    e = d.get(pdf) or {"note": "", "figures": [], "cover": None}
    if "note" in body:
        e["note"] = str(body.get("note") or "")[:20000]
    if body.get("add_figure"):
        f = body["add_figure"]
        box = _box(f.get("box"))
        if box:
            e["figures"].append({"id": time.strftime("%Y%m%d%H%M%S") + f"-{len(e['figures'])}", "page": int(f.get("page") or 1),
                                 "box": box, "note": str(f.get("note") or "")[:4000], "time": time.time()})
    if body.get("edit_figure"):
        f = body["edit_figure"]
        for x in e["figures"]:
            if x["id"] == f.get("id"):
                x["note"] = str(f.get("note") or "")[:4000]
    if body.get("remove_figure"):
        e["figures"] = [x for x in e["figures"] if x["id"] != body["remove_figure"]]
    if "tags" in body:  # your own tag list for the document; replaces the AI's tags once you edit them
        t = body.get("tags")
        e["tags"] = None if t is None else list(dict.fromkeys(" ".join(str(x).split())[:40] for x in t if str(x).strip()))[:12]
    if "cover" in body:
        c = body.get("cover")
        box = _box((c or {}).get("box"))
        e["cover"] = {"page": int(c.get("page") or 1), "box": box} if c and box else None
    d[pdf] = e
    _save(d)
    return e


def relink(old, new):
    d = _all()
    if old in d and new not in d:
        d[new] = d.pop(old)
        _save(d)
