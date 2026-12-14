"""Local web board: http://127.0.0.1:8765 by default. Listens on localhost only."""
import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from . import config, core, llm, rank

HERE = Path(__file__).parent
app = FastAPI()
from .folders import router as folders_router  # noqa: E402
app.include_router(folders_router)
from .notebooks import router as notebooks_router  # noqa: E402
app.include_router(notebooks_router)
lock = threading.Lock()
llm_lock = threading.Lock()
job = {"running": False, "log": [], "result": None}
asks = {}


def _last_limits():
    for h in llm.list_history()[:20]:
        d = llm.load_history(h["id"]) or {}
        if d.get("limits"):
            return d["limits"]
    return None


hud = {"limits": None, "app_tokens": 0, "app_searches": 0, "model_name": None, "effort": None, "backend": None}


@app.get("/", response_class=HTMLResponse)
def index():
    return (HERE / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/vendor/pdfjs/{name}", include_in_schema=False)
def pdfjs(name: str):
    """pdf.js (Mozilla, Apache 2.0), shipped with QuoteSight so the board opens without the internet."""
    if name not in ("pdf.min.js", "pdf.worker.min.js", "LICENSE"):
        raise HTTPException(404)
    return FileResponse(HERE / "static" / "vendor" / "pdfjs" / name,
                        media_type="text/plain" if name == "LICENSE" else "text/javascript",
                        headers={"Cache-Control": "max-age=604800"})


@app.get("/{name}", include_in_schema=False)
def icon(name: str):
    files = {"favicon.ico": "favicon.png", "favicon.png": "favicon.png", "favicon.svg": "favicon.svg",
             "apple-touch-icon.png": "apple-touch-icon.png"}
    if name not in files:
        raise HTTPException(404)
    return FileResponse(HERE / "static" / files[name])


@app.get("/api/config")
def api_config():
    cfg = config.get()
    return {"backend": cfg["llm"]["backend"],
            "backends": [{"name": n, "label": llm.LABELS.get(n, n.title())} for n in llm.BACKENDS],
            "models": {n: cfg["llm"].get(f"{n}_model") or "default" for n in llm.BACKENDS},
            "ui_language": cfg["app"].get("ui_language", "en"),
            "effort": cfg["llm"].get(f"{cfg['llm']['backend']}_effort"),
            "efforts": {n: cfg["llm"].get(f"{n}_effort") for n in llm.BACKENDS}, "choices": llm_choices(),
            "search_both": bool(cfg["search"].get("both"))}


CODEX_FALLBACK = {"gpt-6.2-sol": ["low", "medium", "high", "xhigh", "max"]}


def codex_models():
    """Models the Codex CLI lists (from its own cache, so new models appear without an update): slug -> efforts."""
    try:
        d = json.loads((Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "models_cache.json").read_text(encoding="utf-8"))
        out = {m["slug"]: [e["effort"] for e in m.get("supported_reasoning_levels") or [] if e.get("effort") != "persistent"]
               for m in (d.get("models", d) if isinstance(d, dict) else d) if m.get("visibility") == "list" and m.get("slug")}
        return out or CODEX_FALLBACK
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return CODEX_FALLBACK


def llm_choices():
    cm = codex_models()
    cur = config.get()["llm"].get("codex_model") or ""
    return {"claude": {"models": ["haiku", "sonnet", "opus"], "efforts": ["low", "medium", "high", "xhigh", "max"]},
            "codex": {"models": list(cm), "efforts": cm.get(cur) or ["low", "medium", "high", "xhigh", "max"]}}


@app.post("/api/settings/llm")
def api_settings_llm(body: dict):
    """Model and effort for one backend, picked from the status bar; used by search, close reading and chat."""
    b = body.get("backend")
    ch = llm_choices().get(b)
    if not ch:
        raise HTTPException(400)
    if body.get("model") is not None:
        if ch["models"] and body["model"] not in ch["models"]:
            raise HTTPException(400)
        config.set_value("llm", f"{b}_model", body["model"])
        ch = llm_choices()[b]
        if config.get()["llm"].get(f"{b}_effort") not in ch["efforts"]:  # the new model lacks the old effort level
            config.set_value("llm", f"{b}_effort", "medium" if "medium" in ch["efforts"] else ch["efforts"][0])
    if body.get("effort") is not None:
        if body["effort"] not in ch["efforts"]:
            raise HTTPException(400)
        config.set_value("llm", f"{b}_effort", body["effort"])
    hud.update(model_name=None, effort=None)  # the status bar shows the new choice until the next call names the model
    return api_config()


@app.get("/api/libraries")
def api_libraries():
    from . import libraries
    with lock:
        return libraries.listing()


@app.post("/api/libraries")
def api_libraries_save(body: dict):
    from . import libraries
    try:
        return {"ok": True, "library": libraries.save(body)}
    except (ValueError, KeyError) as ex:
        return {"ok": False, "error": str(ex)}


@app.post("/api/workspaces")
def api_workspaces_save(body: dict):
    from . import libraries
    try:
        return {"ok": True, "workspace": libraries.save_workspace(body)}
    except (ValueError, KeyError) as ex:
        return {"ok": False, "error": str(ex)}


@app.post("/api/workspaces/{wid}/folders")
def api_workspaces_folder(wid: str, body: dict):
    from . import libraries
    try:
        return {"ok": True, "workspace": libraries.workspace_folder(wid, body.get("path") or "", body.get("kind") or "paper",
                                                                     body.get("action") or "add")}
    except (ValueError, KeyError) as ex:
        return {"ok": False, "error": str(ex)}


@app.get("/api/prompts/close_read")
def api_prompts_default():
    """The built-in close-read prompts, the starting text of a workspace's own."""
    from . import libraries
    return libraries.default_prompts()


@app.post("/api/workspaces/{wid}/prompts")
def api_workspaces_prompts(wid: str, body: dict):
    from . import libraries
    try:
        return {"ok": True, "workspace": libraries.set_prompts(wid, body)}
    except (ValueError, KeyError) as ex:
        return {"ok": False, "error": str(ex)}


@app.post("/api/workspaces/{wid}/tagrules")
def api_workspaces_tagrules(wid: str, body: dict):
    """Save a workspace's tag rules: one tag per line, "tag: keyword, keyword" (no AI, see autotag)."""
    from . import libraries
    try:
        return {"ok": True, "workspace": libraries.set_tag_rules(wid, body.get("text"))}
    except (ValueError, KeyError) as ex:
        return {"ok": False, "error": str(ex)}


@app.post("/api/workspaces/{wid}/facts")
def api_workspaces_facts(wid: str, body: dict):
    """Save a workspace's dated real-world facts, used by the reality check of close reads."""
    from . import libraries
    try:
        return {"ok": True, "workspace": libraries.set_facts(wid, body.get("text"))}
    except (ValueError, KeyError) as ex:
        return {"ok": False, "error": str(ex)}


@app.get("/api/tagrules/example")
def api_tagrules_example():
    from . import autotag
    return {"text": autotag.DEFAULT_FINANCE}


@app.post("/api/workspaces/{wid}/delete")
def api_workspaces_delete(wid: str):
    from . import libraries
    if not libraries.delete_workspace(wid):
        raise HTTPException(404)
    return {"ok": True}


@app.post("/api/libraries/{lid}/delete")
def api_libraries_delete(lid: str):
    from . import libraries
    if not libraries.delete(lid):
        raise HTTPException(404)
    return {"ok": True}


@app.post("/api/settings/search_both")
def api_search_both(body: dict):
    config.set_value("search", "both", bool(body.get("on")))
    return {"search_both": bool(config.get()["search"].get("both"))}


@app.get("/api/index/status")
def api_index_status():
    """Per kind (paper, report): files in the folders, new or changed, removed, passages without a vector."""
    if job["running"]:
        return {"running": True}
    with lock:
        return dict(core.pending(), running=False)


@app.post("/api/ask")
def api_ask(body: dict):
    q = (body.get("q") or "").strip()
    backend = body.get("backend") or config.get()["llm"]["backend"]
    depth = "broad" if body.get("depth") == "broad" else "standard"
    language = {"zh": "Chinese", "en": "English"}.get(body.get("lang"))
    try:
        max_findings = max(1, min(int(body.get("max") or 20), 20))
    except (TypeError, ValueError):
        max_findings = 20
    try:
        per_paper = max(1, min(int(body.get("per") or 5), 10))
    except (TypeError, ValueError):
        per_paper = 5
    if not q:
        raise HTTPException(400)
    scope = body.get("scope") or "paper"
    jid = str(len(asks) + 1)
    j = {"id": jid, "running": True, "status": "queued", "queries": [], "tokens": None, "result": None,
         "started": time.time()}
    asks[jid] = j

    def on_event(e):
        if e["kind"] == "status":
            j["status"] = e["text"]
        elif e["kind"] == "query":
            j["queries"].append(e["text"])
        elif e["kind"] == "usage":
            j["tokens"] = e["tokens"]
        elif e["kind"] == "limits":
            hud["limits"] = e["limits"]

    def go():
        core.scope(scope)
        with llm_lock:
            try:
                res = llm.run(q, backend=backend, on_event=on_event, language=language, max_findings=max_findings, depth=depth, per_paper=per_paper)
            except Exception as ex:
                res = {"ok": False, "error": str(ex)}
            if res.get("ok"):
                try:
                    with lock:
                        llm.repair_findings(res)
                        llm.score_papers(res)
                        res["rank"] = rank.paper_rank(res)
                    llm.rewrite_history(res)
                except Exception:
                    pass
            j["result"] = res
            if res.get("tokens"):
                hud["app_tokens"] += res["tokens"].get("total", 0)
                hud["app_searches"] += 1
            for k in ("limits", "model_name", "effort", "backend"):
                if res.get(k):
                    hud[k] = res[k]
            j["running"] = False

    threading.Thread(target=go, daemon=True).start()
    return {"id": jid}


@app.get("/api/ask/{jid}")
def api_ask_status(jid: str):
    j = asks.get(jid)
    if not j:
        raise HTTPException(404)
    return dict(j, elapsed=round(time.time() - j["started"], 1), hud=hud)


@app.get("/api/fast")
def api_fast(q: str, folder: str = "", scope: str = "paper"):
    """Quick mode without an LLM: hybrid search, key sentences picked by the embedding model."""
    t0 = time.time()
    kinds = core.scope(scope)
    with lock:
        res = core.search(q, limit=12, by_paper=True, folder=folder or None, per_paper=2)
        ids = [h["chunk_id"] for r in res["results"] for h in r["passages"]]
        keys = core.key_sentences(q, ids) if ids else {}
    findings = []
    for r in res["results"]:
        for h in r["passages"]:
            ks = [s["text"] for s in keys.get(h["chunk_id"], []) if s["key"]]
            findings.append({"chunk_id": h["chunk_id"], "page": h["page"], "quote": " ".join(ks) or h["passage"][:400],
                             "stance": "match", "note": "", "verified": True, "paper": r["paper"]})
    return {"ok": True, "claim": q, "summary": "", "queries": [q], "findings": findings,
            "scope": core.scope_name(), "kinds": list(kinds), "seconds": round(time.time() - t0, 1)}


def _hist(hid):
    """A saved search, with the scope it ran in set for this request."""
    d = llm.load_history(hid)
    if not d:
        raise HTTPException(404)
    core.scope(d.get("scope") or "paper")
    return d


@app.get("/api/history")
def api_history(archived: bool = False, workspace: str = ""):
    """Saved searches; with a workspace, only those that ran inside it."""
    items = llm.list_history(archived)
    if workspace:
        from . import libraries
        items = [h for h in items if libraries.in_workspace(h["scope"], workspace)]
    return items


@app.post("/api/history/{hid}/boost")
def api_history_boost(hid: str, body: dict):
    d = llm.load_history(hid)
    if not d:
        raise HTTPException(404)
    ids = [x for x in d.get("boosted", []) if x != body.get("paper_id")]
    if body.get("on"):
        ids.append(body.get("paper_id"))
    d["boosted"] = ids
    llm.rewrite_history(dict(d, history_id=hid))
    return {"ok": True}


@app.post("/api/history/{hid}/extend")
def api_history_extend(hid: str, body: dict):
    """Save quotes the user added from the extra papers into that search's history file."""
    d = _hist(hid)
    have = {f["chunk_id"] for f in d.get("findings", [])}
    for f in body.get("findings") or []:
        if f.get("chunk_id") not in have:
            f = dict(f, added=True)
            f.pop("extra", None)
            d["findings"].append(f)
    llm.rewrite_history(dict(d, history_id=hid))
    return {"ok": True}


@app.post("/api/history/{hid}/{action}")
def api_history_move(hid: str, action: str):
    if action not in ("archive", "unarchive", "delete") or not llm.move_history(hid, action):
        raise HTTPException(404)
    return {"ok": True}


@app.post("/api/vocab")
def api_vocab_add(body: dict):
    from . import vocab
    language = {"zh": "Chinese", "en": "English"}.get(body.get("lang"))
    try:
        with llm_lock:
            e = vocab.add(body.get("word"), body.get("context"), body.get("paper_id"), body.get("page"), language=language)
    except Exception as ex:
        return {"ok": False, "error": str(ex)}
    if not e.get("duplicate"):
        hud["app_tokens"] += e.get("tokens", 0)
    return {"ok": True, "entry": e}


@app.get("/api/vocab")
def api_vocab_list():
    from . import vocab
    return list(reversed(vocab.load()))


@app.get("/api/marks")
def api_marks():
    from . import marks
    return marks.list_marks()


@app.post("/api/marks")
def api_marks_add(body: dict):
    from . import marks
    try:
        return {"ok": True, "mark": marks.add(body.get("paper_id"), body.get("page"), body.get("text"), body.get("stance"))}
    except (ValueError, TypeError) as ex:
        return {"ok": False, "error": str(ex)}


@app.post("/api/marks/{mid}/{action}")
def api_marks_change(mid: str, action: str, stance: str = "", body: dict | None = None):
    from . import marks
    body = body or {}
    ok = (marks.delete(mid) if action == "delete" else marks.update(mid, stance or body.get("stance", "")) if action == "stance"
          else marks.set_note(mid, body.get("note")) if action == "note"
          else marks.set_text(mid, body.get("text"), body.get("page")) if action == "text" else False)
    if not ok:
        raise HTTPException(404)
    return {"ok": True}


@app.get("/api/history/{hid}")
def api_history_get(hid: str):
    d = _hist(hid)
    if any(f.get("passage") and not llm.verify(f["quote"], f["passage"]) for f in d.get("findings", [])):
        with lock:
            llm.repair_findings(d)
        llm.rewrite_history(dict(d, history_id=hid))
    if llm.clean_findings(d.get("findings", [])):
        llm.rewrite_history(dict(d, history_id=hid))
    for f in d.get("findings", []):
        if f.get("passage"):
            f["verified"] = llm.verify(f["quote"], f["passage"])
    if d.get("findings") and d.get("claim"):
        with lock:
            n0 = len(d.get("paper_scores") or {})
            d["rank"] = rank.paper_rank(d)
        if len(d.get("paper_scores") or {}) != n0:
            llm.rewrite_history(dict(d, history_id=hid))
    return d


@app.get("/api/rank/{hid}")
def api_rank(hid: str):
    d = _hist(hid)
    with lock:
        n0 = len(d.get("paper_scores") or {})
        rk = rank.paper_rank(d)
    if len(d.get("paper_scores") or {}) != n0:
        llm.rewrite_history(dict(d, history_id=hid))
    return {"rank": rk, "paper_scores": d.get("paper_scores")}


@app.get("/api/more")
def api_more(q: str, exclude: str = "", n: int = 15, scope: str = "paper"):
    """Papers ranked below the ones the model read: key sentences by the embedding model, no tokens."""
    core.scope(scope)
    skip = {int(x) for x in exclude.split(",") if x.strip().isdigit()}
    with lock:
        res = core.search(q, limit=80, by_paper=True, per_paper=2)
        rows = [r for r in res["results"] if r["paper"]["id"] not in skip][:max(1, min(n, 30))]
        ids = [h["chunk_id"] for r in rows for h in r["passages"]]
        keys = core.key_sentences(q, ids) if ids else {}
    findings = []
    for r in rows:
        for h in r["passages"]:
            ks = [s["text"] for s in keys.get(h["chunk_id"], []) if s["key"]]
            findings.append({"chunk_id": h["chunk_id"], "page": h["page"], "quote": " ".join(ks) or h["passage"][:400],
                             "stance": "match", "note": "", "verified": True, "passage": h["passage"],
                             "paper": r["paper"], "extra": True})
    return {"ok": True, "findings": findings}


@app.post("/api/addpaper")
def api_addpaper(body: dict):
    """The model reads one whole paper against the claim; the result is saved into that search's history."""
    claim = (body.get("claim") or "").strip()
    language = {"zh": "Chinese", "en": "English"}.get(body.get("lang"))
    try:
        pid = int(body.get("paper_id"))
        per = max(0, min(int(body.get("per", 5)), 20))  # 0 = the model decides
    except (TypeError, ValueError):
        raise HTTPException(400)
    if not claim:
        raise HTTPException(400)
    have = [str(q) for q in (body.get("have") or [])][:30]
    core.scope(body.get("scope") or "paper")
    def on_event(e):
        if e.get("kind") == "limits":
            hud["limits"] = e["limits"]

    t0 = time.time()
    with llm_lock:
        r = llm.read_paper(claim, pid, backend=body.get("backend") or None, language=language, per_paper=per, have=have,
                           emit=on_event)
    if r.get("tokens"):
        hud["app_tokens"] += r["tokens"]
    if r.get("ok") and body.get("hid"):
        api_history_extend(body["hid"], {"findings": r["findings"]})
    return dict(r, seconds=round(time.time() - t0), hud=hud)


@app.get("/api/searches_for/{pid}")
def api_searches_for(pid: int):
    """Saved searches that quoted this document, with a one-line topic each, for the overlay in close reading."""
    with llm_lock:
        out, tokens = llm.searches_for(pid)
    hud["app_tokens"] += tokens
    return out


@app.post("/api/chat")
def api_chat(body: dict):
    """Discuss one search's results; the chat is saved with that search."""
    claim = (body.get("claim") or "").strip()
    msgs = [{"role": "user" if m.get("role") == "user" else "assistant", "text": str(m.get("text") or "")[:4000]}
            for m in (body.get("messages") or [])][-40:]
    if not claim or not msgs or msgs[-1]["role"] != "user":
        raise HTTPException(400)
    language = {"zh": "Chinese", "en": "English"}.get(body.get("lang"))
    core.scope(body.get("scope") or "paper")

    def on_event(e):
        if e.get("kind") == "limits":
            hud["limits"] = e["limits"]

    t0 = time.time()
    with llm_lock:
        r = llm.chat(claim, (body.get("findings") or [])[:80], msgs, backend=body.get("backend") or None,
                     language=language, emit=on_event)
    if r.get("tokens"):
        hud["app_tokens"] += r["tokens"]
    if r.get("ok") and body.get("hid"):
        try:
            d = _hist(body["hid"])
            d["chat"] = msgs + [{"role": "assistant", "text": r["answer"]}]
            llm.rewrite_history(dict(d, history_id=body["hid"]))
        except HTTPException:
            pass
    return dict(r, seconds=round(time.time() - t0), hud=hud)


# ---------------------------------------------------------------- close reading (papers and reports)

reads = {}


@app.get("/api/library")
def api_library(scope: str = "paper"):
    """The documents of this mode, for picking one to close-read."""
    from . import closeread
    core.scope(scope)
    return closeread.library()


@app.post("/api/opened/{pid}")
def api_opened(pid: int):
    """Remember when a document was opened for reading (sorts the file list by recent reading)."""
    from . import closeread
    con = core.connect()
    r = con.execute("SELECT path FROM papers WHERE id=?", (pid,)).fetchone()
    if not r:
        raise HTTPException(404)
    closeread.mark_opened(r["path"])
    return {"ok": True}


@app.get("/api/terms")
def api_terms():
    """Terms from all close reads; the page keeps those in the current scope."""
    from . import closeread
    return closeread.all_terms()


@app.get("/api/closeread/{pid}")
def api_closeread(pid: int):
    """The saved close read of one document (or null) and an estimate for running one."""
    from . import closeread
    row = core.connect().execute("SELECT path FROM papers WHERE id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404)
    d = closeread.load(row[0])
    if d and closeread.fill_term_pages(d, pid):
        closeread.save(row[0], d)
    return {"read": d, "estimate": closeread.estimate(pid)}


@app.post("/api/closeread/{pid}")
def api_closeread_start(pid: int, body: dict):
    from . import closeread
    if not core.connect().execute("SELECT 1 FROM papers WHERE id=?", (pid,)).fetchone():
        raise HTTPException(404)
    language = {"zh": "Chinese", "en": "English"}.get(body.get("lang"))
    backend = body.get("backend") or None
    jid = str(len(reads) + 1)
    j = {"id": jid, "pid": pid, "running": True, "log": [], "error": None, "tokens": 0, "started": time.time()}
    reads[jid] = j

    def on_event(e):
        if e["kind"] == "limits":
            hud["limits"] = e["limits"]
        elif e["kind"] == "usage":
            j["tokens"] = sum(e["tokens"].values())

    def go():
        if not llm_lock.acquire(blocking=False):
            j["log"].append("waiting for the model call that is already running")
            llm_lock.acquire()
        try:
            r = closeread.run(pid, backend=backend, language=language, log=j["log"].append, emit=on_event)
            j["tokens"] = r["tokens"]["total"]
            hud["app_tokens"] += r["tokens"]["total"]
            hud.update(model_name=r.get("model") or hud.get("model_name"), backend=r["backend"])
        except Exception as e:
            j["error"] = f"{type(e).__name__}: {e}"
        finally:
            llm_lock.release()
            j["running"] = False

    threading.Thread(target=go, daemon=True).start()
    return {"id": jid}


@app.post("/api/closeread/{pid}/{step}")
def api_closeread_step(pid: int, step: str):
    """Redo one step of a saved close read (a job, polled like a close read): recheck = the reality check with web
    search; resummary = the whole introduction card from the existing highlights, with the current prompt."""
    from . import closeread
    if step not in ("recheck", "resummary"):
        raise HTTPException(404)
    fn = closeread.recheck if step == "recheck" else closeread.resummarize
    jid = str(len(reads) + 1)
    j = {"id": jid, "pid": pid, "running": True, "log": [], "error": None, "tokens": 0, "started": time.time()}
    reads[jid] = j

    def go():
        with llm_lock:
            try:
                _, usage = fn(pid, log=j["log"].append)
                j["tokens"] = usage.total()
                hud["app_tokens"] += usage.total()
            except Exception as e:
                j["error"] = f"{type(e).__name__}: {e}"
            finally:
                j["running"] = False

    threading.Thread(target=go, daemon=True).start()
    return {"id": jid}


@app.post("/api/closeread/{pid}/hl/{hid}")
def api_closeread_hl(pid: int, hid: str, body: dict):
    """Change an AI highlight's kind or add your note under it (kept in the reading's file, no tokens)."""
    from . import closeread
    row = core.connect().execute("SELECT path FROM papers WHERE id=?", (pid,)).fetchone()
    if not row or not closeread.edit_highlight(row[0], hid, body.get("kind"), body.get("note")):
        raise HTTPException(404)
    return {"ok": True}


@app.get("/api/docnotes/{pid}")
def api_docnotes(pid: int):
    from . import docnotes
    return docnotes.get(_pdf_path(pid))


@app.post("/api/docnotes/{pid}")
def api_docnotes_update(pid: int, body: dict):
    """Your note on the whole document, figures framed on the PDF, the cover. Local only."""
    from . import docnotes
    return docnotes.update(_pdf_path(pid), body)


@app.post("/api/closeread/{pid}/term/{i}")
def api_closeread_term(pid: int, i: int, body: dict):
    """Edit a term's meaning, Chinese name or source link (kept in the reading's file, no tokens)."""
    from . import closeread
    if not closeread.edit_term(_pdf_path(pid), i, body):
        raise HTTPException(404)
    return {"ok": True}


@app.get("/api/closeread/job/{jid}")
def api_closeread_job(jid: str):
    j = reads.get(jid)
    if not j:
        raise HTTPException(404)
    return dict(j, log=j["log"][-6:], elapsed=round(time.time() - j["started"], 1), hud=hud)


@app.get("/api/hud")
def api_hud():
    """limits_by: each engine's own usage windows, so the bars follow the engine picked in the status bar."""
    return dict(hud, limits_by={"claude": hud["limits"], "codex": llm.codex_limits()})


@app.get("/api/stats")
def api_stats():
    return core.stats()


def _pdf_path(pid):
    row = core.connect().execute("SELECT path FROM papers WHERE id=?", (pid,)).fetchone()
    if not row or not os.path.isfile(row[0]):
        raise HTTPException(404)
    return row[0]


@app.get("/pdf/{pid}")
def pdf(pid: int):
    return FileResponse(_pdf_path(pid), media_type="application/pdf")


@app.post("/api/open/{pid}")
def open_pdf(pid: int):
    """Open the file in the system's default viewer: a report's Word or HTML original if it has one, else the PDF."""
    path = _pdf_path(pid)
    src = core.connect().execute("SELECT source FROM papers WHERE id=?", (pid,)).fetchone()[0]
    path = src if src and os.path.isfile(src) else path
    if sys.platform.startswith("win"):
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])
    return {"ok": True}


@app.post("/api/reveal/{pid}")
def reveal(pid: int):
    """Show the file in Finder (Explorer on Windows, the folder on Linux): a report's original if it has one."""
    path = _pdf_path(pid)
    src = core.connect().execute("SELECT source FROM papers WHERE id=?", (pid,)).fetchone()[0]
    path = src if src and os.path.isfile(src) else path
    if sys.platform.startswith("win"):
        subprocess.Popen(["explorer", "/select,", path])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])
    return {"ok": True}


@app.post("/api/update")
def api_update():
    if job["running"]:
        return {"running": True}

    def run():
        job.update(running=True, log=[], result=None)
        try:
            job["result"] = core.update(log=lambda m: job["log"].append(m))
        except Exception as e:
            job["result"] = {"error": str(e)}
        finally:
            job["running"] = False

    threading.Thread(target=run, daemon=True).start()
    return {"running": True}


@app.get("/api/update")
def api_update_status():
    return {"running": job["running"], "log": job["log"][-3:], "result": job["result"]}


def main(open_browser=True, port=None):
    import uvicorn

    cfg = config.get()
    hud["limits"] = _last_limits()
    port = port or cfg["app"]["port"]
    print("loading the embedding model ...", file=sys.stderr, flush=True)
    core.get_model("cpu").encode(["search_query: warm up"])
    core.get_model().encode(["search_document: warm up"])
    core.load_vectors(core.connect())
    url = f"http://{cfg['app']['host']}:{port}"
    print(f"quotesight-app ready: {url}", file=sys.stderr, flush=True)
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=cfg["app"]["host"], port=port, log_level="warning")
