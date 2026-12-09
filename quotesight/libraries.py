"""Sub-libraries: named parts of the one index that a search or close reading can be limited to.

Two sorts, both only filters over the index (choosing one never re-indexes):
- automatic: each paper or report folder, and each of its first-level subfolders (topic folders);
- your own: a name plus any folders or single files, for example one per writing project. Stored in
  <data_dir>/libraries.json.

Above both sit workspaces (<data_dir>/workspaces.json): a name, some folders and one line that tells the LLM what
the documents are about, for example one for research papers and one for finance. The board shows one workspace at a
time; its scope, file list, history and the LLM's description stay inside it. A workspace holds nothing else: notes,
highlights and close reads stay keyed to the files, so a workspace can be deleted without losing anything.

A scope is a comma-separated list of ids: "all", "all:paper", "all:report", "r:<hash>" (a folder in the settings),
"f:<hash>" (a subfolder of one), "u:<id>" (your own), "w:<id>" (a whole workspace). The old mode names "paper",
"report" and "both" still work.
"""
import hashlib
import json
import os
import re
import time
from pathlib import Path

from . import config

KINDS = ("paper", "report")


def _h(p):
    return hashlib.sha1(str(p).encode("utf-8")).hexdigest()[:10]


def _file():
    return config.get().data_dir / "libraries.json"


def load_custom():
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _ws_file():
    return config.get().data_dir / "workspaces.json"


def load_workspaces():
    try:
        return json.loads(_ws_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save_custom(items, f=None):
    f = f or _file()
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def _roots():
    cfg = config.get()
    return [("paper", r) for r in cfg.roots] + [("report", r) for r in cfg.report_roots]


def automatic():
    """One entry per folder in the settings, with its first-level subfolders as children."""
    exclude = set(config.get()["library"]["exclude"])
    out = []
    for kind, root in _roots():
        subs = []
        if root.is_dir():
            try:
                names = sorted(os.listdir(root), key=str.lower)
            except OSError:
                names = []
            for n in names:
                p = root / n
                if n in exclude or n.startswith(".") or not p.is_dir():
                    continue
                subs.append({"id": "f:" + _h(p), "name": n, "kind": kind, "paths": [str(p)]})
        out.append({"id": "r:" + _h(root), "name": root.name or str(root), "kind": kind, "paths": [str(root)],
                    "missing": not root.is_dir(), "children": subs})
    return out


def _nc(p):
    """Paths compare case-insensitively on Windows; normcase is a no-op on macOS and Linux."""
    return os.path.normcase(str(p))


def _kind_of(path):
    path = str(path)
    for kind, root in _roots():
        if _nc(path) == _nc(root) or _nc(path).startswith(_nc(str(root) + os.sep)):
            return kind
    return None


def _flat():
    """id -> entry for every automatic and custom library."""
    m = {}
    for r in automatic():
        m[r["id"]] = r
        for c in r["children"]:
            m[c["id"]] = c
    for u in load_custom() + load_workspaces():
        m[u["id"]] = u
    return m


def resolve(spec):
    """(kinds, prefixes or None, spec) for a scope. Prefixes are folder paths ending in the path separator, or
    file paths; a document is in scope when its original path starts with one of them."""
    spec = (spec or "").strip() or "all:paper"
    if spec in ("paper", "report"):
        spec = "all:" + spec
    if spec == "both":
        spec = "all"
    ids = [x for x in spec.split(",") if x]
    if "all" in ids:
        return KINDS, None, spec
    kinds, prefixes, whole = set(), [], set()
    flat, known = None, False
    for i in ids:
        if i.startswith("all:") and i[4:] in KINDS:
            whole.add(i[4:])
            continue
        flat = flat if flat is not None else _flat()
        e = flat.get(i)
        if not e:
            continue
        known = True
        for p in e.get("paths", []):
            k = _kind_of(p)
            if not k:
                continue
            kinds.add(k)
            prefixes.append(p if os.path.isfile(p) or p.lower().endswith(".pdf") else p.rstrip(os.sep) + os.sep)
    kinds |= whole
    if whole:
        prefixes += [str(r).rstrip(os.sep) + os.sep for k, r in _roots() if k in whole]
    if not kinds:
        if known:  # an empty workspace or project: nothing in scope, not everything
            return ("paper",), [], spec
        return ("paper",), None, "all:paper"  # nothing valid selected: fall back to all papers
    if whole and whole == kinds and len(prefixes) == sum(1 for k, _ in _roots() if k in whole):
        prefixes = None  # only whole kinds: no path filter needed
    return tuple(k for k in KINDS if k in kinds), prefixes, spec


def in_scope(path, prefixes):
    if prefixes is None:
        return True
    path = _nc(path)
    return any(path == _nc(p) or path.startswith(_nc(p)) for p in prefixes)


def listing():
    """Automatic and custom libraries with the number of indexed documents in each."""
    from . import core
    con = core.connect()
    docs = [(r[0], r[1] or "paper") for r in con.execute(
        "SELECT COALESCE(source, path), kind FROM papers WHERE status IN ('ok','duplicate')")]

    def count(paths):
        pre = [p if p.lower().endswith(".pdf") else p.rstrip(os.sep) + os.sep for p in paths]
        return sum(1 for d, _ in docs if in_scope(d, pre))

    auto = automatic()
    for r in auto:
        r["n"] = count(r["paths"])
        for c in r["children"]:
            c["n"] = count(c["paths"])
    custom = load_custom()
    for u in custom:
        u["n"] = count(u.get("paths", []))
        u["kind"] = "/".join(sorted({k for k in (_kind_of(p) for p in u.get("paths", [])) if k})) or ""
    workspaces = load_workspaces()
    for w in workspaces:
        w["n"] = count(w.get("paths", []))
        w["kind"] = "/".join(sorted({k for k in (_kind_of(p) for p in w.get("paths", [])) if k})) or ""
    totals = {k: sum(1 for _, kk in docs if kk == k) for k in KINDS}
    return {"auto": auto, "custom": custom, "workspaces": workspaces, "totals": totals}


def save(lib):
    """Create (no id) or update a custom library: {id?, name, paths}."""
    name = re.sub(r"\s+", " ", str(lib.get("name") or "")).strip()[:80]
    if not name:
        raise ValueError("a library needs a name")
    paths = []
    for p in lib.get("paths") or []:
        p = str(Path(str(p)).expanduser())
        if _kind_of(p) and p not in paths:
            paths.append(p)
    if not paths:
        raise ValueError("pick at least one folder or file inside your paper or report folders")
    items = load_custom()
    lid = lib.get("id")
    if lid:
        for u in items:
            if u["id"] == lid:
                u.update(name=name, paths=paths, updated=time.time())
                break
        else:
            raise KeyError(lid)
    else:
        lid = "u:" + time.strftime("%Y%m%d%H%M%S") + _h(time.time())[:4]
        items.append({"id": lid, "name": name, "paths": paths, "created": time.time(), "updated": time.time()})
    _save_custom(items)
    return next(u for u in items if u["id"] == lid)


def delete(lid):
    items = load_custom()
    keep = [u for u in items if u["id"] != lid]
    if len(keep) == len(items):
        return False
    _save_custom(keep)
    return True


def relink(old, new):
    """A file moved: projects and workspaces that list it by name list the new path."""
    for load, f in ((load_custom, _file()), (load_workspaces, _ws_file())):
        items = load()
        hit = False
        for u in items:
            if old in u.get("paths", []):
                u["paths"] = [new if p == old else p for p in u["paths"]]
                hit = True
        if hit:
            _save_custom(items, f)


# ---------------------------------------------------------------- workspaces

def save_workspace(ws):
    """Create (no id) or update a workspace: {id?, name, paths, description}. It may have no folder yet."""
    name = re.sub(r"\s+", " ", str(ws.get("name") or "")).strip()[:60]
    if not name:
        raise ValueError("a workspace needs a name")
    paths = []
    for p in ws.get("paths") or []:
        p = str(Path(str(p)).expanduser())
        if _kind_of(p) and p not in paths:
            paths.append(p)
    desc = re.sub(r"\s+", " ", str(ws.get("description") or "")).strip()[:200]
    items = load_workspaces()
    wid = ws.get("id")
    if wid:
        for w in items:
            if w["id"] == wid:  # no "paths" given: keep the folders (they are changed one by one)
                w.update(name=name, paths=paths if "paths" in ws else w["paths"], description=desc, updated=time.time())
                break
        else:
            raise KeyError(wid)
    else:
        wid = "w:" + time.strftime("%Y%m%d%H%M%S") + _h(time.time())[:4]
        items.append({"id": wid, "name": name, "paths": paths, "description": desc,
                      "created": time.time(), "updated": time.time()})
    _save_custom(items, _ws_file())
    return next(w for w in items if w["id"] == wid)


def delete_workspace(wid):
    items = load_workspaces()
    keep = [w for w in items if w["id"] != wid]
    if len(keep) == len(items):
        return False
    _save_custom(keep, _ws_file())
    return True


def _ws_prefixes(w):
    return [p if p.lower().endswith(".pdf") else p.rstrip(os.sep) + os.sep for p in w.get("paths", [])]


def _spec_prefixes(spec):
    kinds, pre, _ = resolve(spec)
    if pre is None:
        pre = [str(r).rstrip(os.sep) + os.sep for k, r in _roots() if k in kinds]
    return pre


def workspace_of(spec):
    """The workspace a scope lies in: named in it, or the first whose folders hold all of the scope."""
    ws = load_workspaces()
    ids = set((spec or "").split(","))
    for w in ws:
        if w["id"] in ids:
            return w
    pre = _spec_prefixes(spec)
    for w in ws:
        wp = _ws_prefixes(w)
        if pre and wp and all(in_scope(p, wp) for p in pre):
            return w
    return None


def in_workspace(spec, wid):
    """Whether a scope (for example a saved search's) lies inside workspace wid."""
    w = next((w for w in load_workspaces() if w["id"] == wid), None)
    if not w:
        return True
    if wid in (spec or "").split(","):
        return True
    pre, wp = _spec_prefixes(spec), _ws_prefixes(w)
    return bool(pre) and bool(wp) and all(in_scope(p, wp) for p in pre)


def workspace_folder(wid, path, kind="paper", action="add"):
    """Add a folder to a workspace or take it out. A new folder that lies in no paper or report folder yet is added
    to the settings first (as kind), so it is indexed. Taking a folder out of a workspace leaves it in the settings."""
    items = load_workspaces()
    w = next((w for w in items if w["id"] == wid), None)
    if not w:
        raise KeyError(wid)
    path = str(Path(str(path)).expanduser().resolve()) if action == "add" else str(path)
    if action == "add":
        if not Path(path).is_dir():
            raise ValueError(f"not a folder: {path}")
        if not _kind_of(path):
            cfg = config.get()
            sec = "reports" if kind == "report" else "library"
            config.set_value(sec, "roots", [str(r) for r in (cfg.report_roots if kind == "report" else cfg.roots)] + [path])
        if path not in w["paths"]:
            w["paths"].append(path)
    else:
        w["paths"] = [p for p in w["paths"] if p != path]
    w["updated"] = time.time()
    _save_custom(items, _ws_file())
    return w



# ---------------------------------------------------------------- close-read prompts per workspace

PROMPT_NAMES = ("close_read", "close_read_summary")
# placeholders each prompt may use; the rest of the text is free
PROMPT_KEYS = {"close_read": ("doc", "title", "language", "description", "limit", "term_limit", "zh_rule"),
               "close_read_summary": ("doc", "title", "language", "description", "today", "facts")}


def default_prompts():
    from . import llm
    return {n: (llm.PROMPTS / f"{n}.md").read_text(encoding="utf-8") for n in PROMPT_NAMES}


def _check_prompt(name, text):
    import string
    for _, field, spec, conv in string.Formatter().parse(text):
        if field is not None and field not in PROMPT_KEYS[name]:
            raise ValueError(f"unknown placeholder {{{field}}}; use {{{{ and }}}} for literal braces, or one of: "
                             + ", ".join("{" + k + "}" for k in PROMPT_KEYS[name]))


def set_prompts(wid, prompts):
    """Save a workspace's own close-read prompts. Text equal to the built-in prompt, or empty, means the built-in."""
    items = load_workspaces()
    w = next((w for w in items if w["id"] == wid), None)
    if not w:
        raise KeyError(wid)
    base, own = default_prompts(), dict(w.get("prompts") or {})
    for n in PROMPT_NAMES:
        if n not in prompts:
            continue
        text = str(prompts[n] or "").replace("\r\n", "\n")
        if not text.strip() or text.strip() == base[n].strip():
            own.pop(n, None)
        else:
            _check_prompt(n, text)
            own[n] = text
    w["prompts"] = own
    w["updated"] = time.time()
    _save_custom(items, _ws_file())
    return w


def prompts_for(path):
    """The own close-read prompts of the first workspace whose folders hold this file ({} for the built-in ones)."""
    for w in load_workspaces():
        if w.get("prompts") and in_scope(path, _ws_prefixes(w)):
            return w["prompts"]
    return {}


def set_tag_rules(wid, text):
    """Save a workspace's tag rules (see autotag); empty text removes them."""
    from . import autotag
    items = load_workspaces()
    w = next((w for w in items if w["id"] == wid), None)
    if not w:
        raise KeyError(wid)
    text = "\n".join(l.rstrip() for l in str(text or "").replace("\r\n", "\n").split("\n") if l.strip())[:8000]
    if text and not autotag.parse(text):
        raise ValueError('no rule found; write one tag per line as "tag: keyword, keyword"')
    if text:
        w["tag_rules"] = text
    else:
        w.pop("tag_rules", None)
    w["updated"] = time.time()
    _save_custom(items, _ws_file())
    return w


def tag_rules_for(path):
    """The tag rules of the first workspace whose folders hold this file ("" when none)."""
    for w in load_workspaces():
        if w.get("tag_rules") and in_scope(path, _ws_prefixes(w)):
            return w["tag_rules"]
    return ""


def set_facts(wid, text):
    """Save a workspace's dated real-world facts, which the reality check of a close read trusts over the AI's own
    knowledge (it does not know recent events). Empty text removes them."""
    items = load_workspaces()
    w = next((w for w in items if w["id"] == wid), None)
    if not w:
        raise KeyError(wid)
    text = "\n".join(l.rstrip() for l in str(text or "").replace("\r\n", "\n").split("\n") if l.strip())[:8000]
    if text:
        w["facts"] = text
    else:
        w.pop("facts", None)
    w["updated"] = time.time()
    _save_custom(items, _ws_file())
    return w


def facts_for(path):
    """The facts list of the first workspace whose folders hold this file ("" when none)."""
    for w in load_workspaces():
        if w.get("facts") and in_scope(path, _ws_prefixes(w)):
            return w["facts"]
    return ""
