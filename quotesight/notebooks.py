"""Notebooks: passages the user picked out of highlights and search quotes, kept for later.

Each search topic gets its own notebook the first time something is added from it; several topics can share
one notebook when the user points them at it. Close reading adds to the notebook used last.
Stored in <data_dir>/notebooks.json. Each item keeps a copy of the passage, so it outlives the highlight it came from.
"""
import json
import os
import threading
import time

from fastapi import APIRouter, HTTPException

from . import config, core

router = APIRouter()
_lock = threading.Lock()


def _path():
    return config.get().data_dir / "notebooks.json"


def _load():
    try:
        d = json.loads(_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("notebooks"), list) else {"notebooks": [], "last": ""}
    except (OSError, ValueError):
        return {"notebooks": [], "last": ""}


def _save(d):
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, _path())


def _new_id(prefix):
    return prefix + time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"


def _find(d, nid):
    nb = next((n for n in d["notebooks"] if n["id"] == nid), None)
    if not nb:
        raise HTTPException(404, "notebook not found")
    return nb


def _create(d, name, hid=""):
    nb = {"id": _new_id("nb"), "name": (name or "").strip()[:120] or "Notebook", "time": time.time(),
          "topics": [hid] if hid else [], "items": []}
    d["notebooks"].append(nb)
    return nb


@router.get("/api/notebooks")
def api_list():
    return _load()


@router.post("/api/notebooks")
def api_create(body: dict):
    with _lock:
        d = _load()
        nb = _create(d, body.get("name"), "")
        d["last"] = nb["id"]
        _save(d)
        return nb


@router.post("/api/notebooks/topic")
def api_for_topic(body: dict):
    """The notebook of a search topic, made (named after the topic) when it has none yet."""
    hid = str(body.get("hid") or "")
    if not hid:
        raise HTTPException(400, "hid needed")
    with _lock:
        d = _load()
        nb = next((n for n in d["notebooks"] if hid in n.get("topics", [])), None)
        if not nb:
            nb = _create(d, body.get("name") or "", hid)
            _save(d)
        return nb


@router.post("/api/notebooks/{nid}/bind")
def api_bind(nid: str, body: dict):
    """Point a search topic at this notebook (it leaves the one it had). An empty notebook left behind is removed."""
    hid = str(body.get("hid") or "")
    with _lock:
        d = _load()
        nb = _find(d, nid)
        for n in d["notebooks"]:
            if hid in n.get("topics", []) and n is not nb:
                n["topics"].remove(hid)
        d["notebooks"] = [n for n in d["notebooks"] if n is nb or n["items"] or n["topics"]]
        if hid and hid not in nb["topics"]:
            nb["topics"].append(hid)
        d["last"] = nid
        _save(d)
        return nb


@router.post("/api/notebooks/{nid}/rename")
def api_rename(nid: str, body: dict):
    with _lock:
        d = _load()
        nb = _find(d, nid)
        nb["name"] = str(body.get("name") or "").strip()[:120] or nb["name"]
        _save(d)
        return nb


@router.post("/api/notebooks/{nid}/delete")
def api_delete(nid: str):
    with _lock:
        d = _load()
        _find(d, nid)
        d["notebooks"] = [n for n in d["notebooks"] if n["id"] != nid]
        if d.get("last") == nid:
            d["last"] = ""
        _save(d)
        return {"ok": True}


@router.post("/api/notebooks/{nid}/items")
def api_add(nid: str, body: dict):
    """Add a passage. `src` names where it came from (a close-read highlight, your highlight, a search quote),
    so the same passage is not added twice and its card can show it is in the notebook."""
    text = " ".join(str(body.get("text") or "").split())
    src = str(body.get("src") or "")
    if len(text) < 4 or not src:
        raise HTTPException(400, "text and src needed")
    row = core.connect().execute("SELECT path FROM papers WHERE id=?", (body.get("paper_id"),)).fetchone()
    with _lock:
        d = _load()
        nb = _find(d, nid)
        old = next((it for it in nb["items"] if it["src"] == src), None)
        if old:
            return old
        it = {"id": _new_id("it"), "time": time.time(), "src": src, "text": text[:6000],
              "pdf": row["path"] if row else str(body.get("pdf") or ""), "paper_id": body.get("paper_id"),
              "page": int(body.get("page") or 0), "kind": str(body.get("kind") or ""),
              "note": str(body.get("note") or "").strip()[:4000], "from": str(body.get("from") or ""),
              "ref": {k: str(body.get(k) or "") for k in ("title", "authors", "year")}}
        nb["items"].append(it)
        d["last"] = nid
        _save(d)
        return it


@router.post("/api/notebooks/{nid}/items/{iid}/delete")
def api_remove(nid: str, iid: str):
    with _lock:
        d = _load()
        nb = _find(d, nid)
        nb["items"] = [it for it in nb["items"] if it["id"] != iid]
        _save(d)
        return {"ok": True}


@router.post("/api/notebooks/{nid}/items/{iid}/note")
def api_note(nid: str, iid: str, body: dict):
    with _lock:
        d = _load()
        it = next((x for x in _find(d, nid)["items"] if x["id"] == iid), None)
        if not it:
            raise HTTPException(404)
        it["note"] = str(body.get("note") or "").strip()[:4000]
        _save(d)
        return {"ok": True}


@router.post("/api/notebooks/{nid}/order")
def api_order(nid: str, body: dict):
    """Items in the order the user dragged them into; ids not named keep their place at the end."""
    ids = [str(x) for x in body.get("ids") or []]
    with _lock:
        d = _load()
        nb = _find(d, nid)
        pos = {i: k for k, i in enumerate(ids)}
        nb["items"].sort(key=lambda it: pos.get(it["id"], len(ids)))
        _save(d)
        return {"ok": True}
