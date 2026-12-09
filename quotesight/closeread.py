"""Close reading of one document, the same for papers and reports.

The model reads the document's passages from the index (references left out) in parts of about PART_WORDS words,
several parts at a time, and marks verbatim sentences of three kinds: core (the claims and findings that carry the
document), method (the data, methods and results behind them) and notable (limitations, surprises, sentences worth
citing), each with a short point and a note. It also explains specialist terms. Each quote is matched to the text of its
passage, or of a passage of the same part, and dropped if it is not found, because a highlight must sit on the PDF.
A last call writes the introduction card (gist, question, data, methods, findings, flow, questions) from the verified
highlights. Readings saved before 2026-11-27 used main / evidence / caveat; load() maps them to the new kinds.

The result is saved in <data_dir>/closeread/<hash of the PDF path>.json, keyed to the path so it survives
re-indexing. Opening it again uses no tokens.
"""
import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

from . import autotag, config, core, docnotes, libraries, llm

KINDS = ["core", "method", "notable"]
OLD_KINDS = {"main": "core", "evidence": "method", "caveat": "notable"}
PART_WORDS = 6000
PARALLEL = 3

READ_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "highlights": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"chunk_id": {"type": "integer"}, "quote": {"type": "string"},
                           "kind": {"type": "string", "enum": KINDS},
                           "importance": {"type": "string", "enum": ["high", "medium"]},
                           "point": {"type": "string"}, "note": {"type": "string"}},
            "required": ["chunk_id", "quote", "kind", "importance", "point", "note"]}},
        "terms": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"term": {"type": "string"}, "zh": {"type": "string"}, "chunk_id": {"type": "integer"},
                           "meaning": {"type": "string"}, "field": {"type": "string", "enum": ["geology", "climate", "science", "everyday"]}},
            "required": ["term", "zh", "chunk_id", "meaning", "field"]}},
    },
    "required": ["highlights", "terms"],
}
_IDS = {"type": "array", "items": {"type": "string"}}
SUM_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "gist": {"type": "string"},
        "question": {"type": "string"},
        "data": {"type": "array", "items": {"type": "string"}},
        "methods": {"type": "array", "items": {"type": "string"}},
        "findings": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"text": {"type": "string"}, "highlight_ids": _IDS},
            "required": ["text", "highlight_ids"]}},
        "flow": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"heading": {"type": "string"}, "text": {"type": "string"}, "highlight_ids": _IDS},
            "required": ["heading", "text", "highlight_ids"]}},
        "questions": {"type": "array", "items": {"type": "string"}},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["gist", "question", "data", "methods", "findings", "flow", "questions", "tags"],
}
# A workspace prompt that asks for "checks:" also gets a reality-check list: a call of the document, what has
# happened since, the date of that evidence, and whether the call held.
SUM_SCHEMA_CHECKS = dict(SUM_SCHEMA, properties=dict(SUM_SCHEMA["properties"], checks={"type": "array", "items": {
    "type": "object", "additionalProperties": False,
    "properties": {"claim": {"type": "string"}, "outcome": {"type": "string"}, "as_of": {"type": "string"},
                   "verdict": {"type": "string", "enum": ["held", "partly", "failed", "unknown"]}, "highlight_ids": _IDS},
    "required": ["claim", "outcome", "as_of", "verdict", "highlight_ids"]}}),
    required=SUM_SCHEMA["required"] + ["checks"])
# A prompt that asks for "signals:" gets falsification signals as structured cards instead of free-text questions:
# what to watch, the trigger, the premise it would break and which way assets would move. The web check adds each
# signal's status now (not triggered, early signs, triggered, no data found), with its date and sources.
SIGNAL_ITEM = {"type": "object", "additionalProperties": False,
               "properties": {"category": {"type": "string"}, "watch": {"type": "string"}, "trigger": {"type": "string"},
                              "breaks": {"type": "string"},
                              "assets": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                         "properties": {"name": {"type": "string"}, "dir": {"type": "string", "enum": ["up", "down", "mixed"]}},
                                         "required": ["name", "dir"]}}},
               "required": ["category", "watch", "trigger", "breaks", "assets"]}
# Market moves since the report, facts only: for each asset the signals name, its level on the report's date and the
# latest level (or at the report's horizon, if passed). The card shows them beside the expected directions; any
# mismatch is for the reader to discuss, the check does not interpret it.
MARKET_ITEM = {"type": "object", "additionalProperties": False,
               "properties": {"name": {"type": "string"}, "start": {"type": "string"}, "end": {"type": "string"},
                              "dir": {"type": "string", "enum": ["up", "down", "flat", "unknown"]}, "change": {"type": "string"},
                              "sources": {"type": "array", "items": {"type": "string"}}},
               "required": ["name", "start", "end", "dir", "change", "sources"]}
SIGNAL_STATUS = {"type": "object", "additionalProperties": False,
                 "properties": {"index": {"type": "integer"}, "status": {"type": "string", "enum": ["off", "warn", "on", "nodata"]},
                                "now": {"type": "string"}, "as_of": {"type": "string"},
                                "sources": {"type": "array", "items": {"type": "string"}}},
                 "required": ["index", "status", "now", "as_of", "sources"]}


def sum_schema(tpl):
    """The card schema for a card prompt: the built-in fields, plus checks and signals when the prompt asks for them."""
    if not tpl:
        return SUM_SCHEMA
    props, req = dict(SUM_SCHEMA["properties"]), list(SUM_SCHEMA["required"])
    if "checks:" in tpl:
        props["checks"] = SUM_SCHEMA_CHECKS["properties"]["checks"]
        req.append("checks")
    if "signals:" in tpl:
        props.pop("questions", None)
        req.remove("questions")
        props["signals"] = {"type": "array", "items": SIGNAL_ITEM}
        req.append("signals")
    return dict(SUM_SCHEMA, properties=props, required=req)


CHECK_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {"checks": {"type": "array", "items": {
    "type": "object", "additionalProperties": False,
    "properties": {"claim": {"type": "string"}, "outcome": {"type": "string"}, "as_of": {"type": "string"},
                   "verdict": {"type": "string", "enum": ["held", "partly", "failed", "unknown"]}, "highlight_ids": _IDS,
                   "sources": {"type": "array", "items": {"type": "string"}}},
    "required": ["claim", "outcome", "as_of", "verdict", "highlight_ids", "sources"]}},
    "signals": {"type": "array", "items": SIGNAL_STATUS},
    "markets": {"type": "array", "items": MARKET_ITEM}}, "required": ["checks", "signals", "markets"]}
DOC = {"paper": "a research paper", "report": "a report (industry, consulting or internal; not peer reviewed)"}


def _dir():
    d = config.get().data_dir / "closeread"
    d.mkdir(exist_ok=True)
    return d


def path_for(pdf):
    return _dir() / (hashlib.sha1(pdf.encode()).hexdigest()[:16] + ".json")


def _doc(pid):
    con = core.connect()
    p = con.execute("SELECT p.id, p.path, COALESCE(p.source, p.path) AS src, p.filename, p.kind, p.pages, COALESCE(m.title, p.title) AS title "
                    "FROM papers p LEFT JOIN meta m ON m.path=p.path WHERE p.id=?", (pid,)).fetchone()
    if not p:
        raise KeyError(pid)
    rows = con.execute("SELECT id, page, text FROM chunks WHERE paper_id=? AND is_ref=0 ORDER BY page, ord",
                       (pid,)).fetchall()
    strip = core.paper_numbered(pid)
    chunks = [{"id": r["id"], "page": r["page"], "text": core.strip_line_numbers(r["text"]) if strip else r["text"]}
              for r in rows]
    return dict(p), chunks


def split(chunks):
    parts, cur, words = [], [], 0
    for c in chunks:
        n = len(c["text"].split())
        if cur and words + n > PART_WORDS:
            parts.append(cur)
            cur, words = [], 0
        cur.append(c)
        words += n
    return parts + ([cur] if cur else [])


def estimate(pid):
    """Words read and a rough token count, shown before a close read starts."""
    _, chunks = _doc(pid)
    words = sum(len(c["text"].split()) for c in chunks)
    parts = len(split(chunks))
    # input about 1.35 tokens a word, plus per call the prompt (about 3k with the CLI's own) and the answer
    tokens = int(words * 1.35 + parts * 6000 + 8000)
    return {"words": words, "parts": parts, "tokens": tokens}


def load(pdf):
    p = path_for(pdf)
    if not p.is_file():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    for h in d.get("highlights", []):
        h["kind"] = OLD_KINDS.get(h.get("kind"), h.get("kind"))
    return d


def _loose(s):
    """Lower case, hyphens and line breaks as spaces, so "water-use efficiency" matches "water use\nefficiency"."""
    return re.sub(r"[\s\-‐-―]+", " ", (s or "").lower())


def _has(text, term):
    """Also across a line-break hyphen ("effi- ciency"): compared with spaces and hyphens removed."""
    if _loose(term).strip() in _loose(text):
        return True
    squash = lambda x: re.sub(r"[\s\-‐-―]+", "", (x or "").lower())
    return len(squash(term)) >= 6 and squash(term) in squash(text)


def fill_term_pages(d, pid):
    """Terms saved without a page: find the first passage of the document that has them. Local, no tokens."""
    missing = [t for t in d.get("terms", []) if not t.get("page")]
    if not missing:
        return False
    chunks = core.connect().execute("SELECT id, page, text FROM chunks WHERE paper_id=? ORDER BY id", (pid,)).fetchall()
    hit = False
    for t in missing:
        c = next((c for c in chunks if _has(c["text"], t["term"])), None)
        if c:
            t["chunk_id"], t["page"], hit = c["id"], c["page"], True
    return hit


def save(pdf, d):
    f = path_for(pdf)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def _locate(quote, chunk_id, part):
    by_id = {c["id"]: c for c in part}
    order = ([by_id[chunk_id]] if chunk_id in by_id else []) + [c for c in part if c["id"] != chunk_id]
    for c in order:
        if llm.verify(quote, c["text"]) or llm.cover(quote, c["text"]) >= 0.9:
            return c
    return None


def _summarize(highlights, doc, kind, title, language, own, call, backend, usage, emit, log):
    """The introduction card from the verified highlights (plus the web-search reality check where the card has one)."""
    from . import libraries
    listing = "\n".join(f"{h['id']} [{h['kind']}, {h['importance']}] p.{h['page']}: {h['point']} | \"{h['quote']}\""
                        for h in highlights)
    summary = {}
    if highlights:
        try:
            tpl = own.get("close_read_summary")
            summary = call(llm.prompt("close_read_summary", template=tpl, doc=DOC[kind], title=title, language=language,
                                      today=time.strftime("%Y-%m-%d"),
                                      facts=libraries.facts_for(doc["src"]) or "(none recorded)"),
                           f"Highlights:\n{listing}", sum_schema(tpl),
                           usage, emit) or {}
        except Exception as e:
            log(f"summary failed: {e}")
    ids = {h["id"] for h in highlights}
    for f in summary.get("flow", []):
        f["highlight_ids"] = [x for x in f.get("highlight_ids", []) if x in ids][:4]
    summary["tags"] = list(dict.fromkeys(" ".join(str(x).split())[:40] for x in summary.get("tags", []) if str(x).strip()))[:8]
    for f in summary.get("findings", []) + summary.get("checks", []):
        f["highlight_ids"] = [x for x in f.get("highlight_ids", []) if x in ids][:3]
    if "checks" in summary and backend == "claude":
        try:
            log("checking the calls against what happened since, with web search")
            _web_checks(title, summary, ids, doc["src"], language, usage, emit)
        except Exception as e:
            log(f"reality check with web search failed, kept the first one: {e}")
    return summary


def resummarize(pid, backend=None, log=print, emit=None):
    """Rewrite only the introduction card of a saved close read from its highlights, with the current prompt.
    The highlights, terms and your edits stay. Returns the reading and the token usage."""
    from . import libraries
    emit = emit or (lambda e: None)
    cfg = config.get()
    doc, _ = _doc(pid)
    d = load(doc["path"])
    if not d or not d.get("highlights"):
        raise ValueError("close-read this file first")
    backend = backend or d.get("backend") or cfg["llm"]["backend"]
    usage = llm.Usage()
    log(f"rewriting the introduction card from {len(d['highlights'])} highlights")
    hl = [{k: h.get(k) for k in ("id", "kind", "importance", "page", "point", "quote")} for h in d["highlights"]]
    summary = _summarize(hl, doc, doc["kind"] or "paper", d.get("title") or doc["filename"],
                         d.get("language") or cfg["llm"]["language"], libraries.prompts_for(doc["src"]),
                         llm.BACKENDS[backend], backend, usage, emit, log)
    if not summary.get("gist"):
        raise RuntimeError("the model returned no card; the old one is kept")
    d["summary"] = summary
    d.setdefault("tokens", {})
    d["tokens"]["total"] = (d["tokens"].get("total") or 0) + usage.total()
    d["summarized"] = time.time()
    save(doc["path"], d)
    log(f"done, {usage.total():,} tokens")
    return d, usage


def run(pid, backend=None, language=None, log=print, emit=None):
    emit = emit or (lambda e: None)
    cfg = config.get()
    backend = backend or cfg["llm"]["backend"]
    call = llm.BACKENDS[backend]
    language = language or cfg["llm"]["language"]
    zh = language == "Chinese"
    doc, chunks = _doc(pid)
    kind = doc["kind"] or "paper"
    title = doc["title"] or doc["filename"]
    parts = split(chunks)
    from . import libraries
    own = libraries.prompts_for(doc["src"])  # the close-read prompts of the workspace that holds this file, if it has its own
    usage, t0 = llm.Usage(), time.time()
    log(f"reading {len(parts)} parts, {sum(len(c['text'].split()) for c in chunks):,} words")

    def read_part(i, part):
        n = sum(len(c["text"].split()) for c in part)
        system = llm.prompt("close_read", template=own.get("close_read"), doc=DOC[kind], title=title, language=language,
                            limit=max(3, min(15, n // 400)), term_limit=max(2, min(8, n // 800)),
                            zh_rule=("its standard Chinese name as used in Chinese textbooks and professional "
                                     "practice, not a paraphrase" if zh else "an empty string"))
        user = "\n\n".join(f"[#{c['id']}] p.{c['page']}\n{c['text']}" for c in part)
        out = {}
        for attempt in range(2):
            try:
                out = call(system, user, READ_SCHEMA, usage, emit) or {}
                break
            except Exception as e:
                if attempt:
                    log(f"part {i + 1} failed: {e}")
                    failed.append(str(e))
                    return [], []
        hs, ts = [], []
        for h in out.get("highlights", []):
            c = _locate(h["quote"], h["chunk_id"], part)
            if c:
                hs.append(dict(h, chunk_id=c["id"], page=c["page"]))
        for t in out.get("terms", []):
            c = next((x for x in part if x["id"] == t["chunk_id"] and _has(x["text"], t["term"])), None) \
                or next((x for x in part if _has(x["text"], t["term"])), None)
            ts.append(dict(t, zh=t["zh"] if zh else "", chunk_id=c["id"] if c else None, page=c["page"] if c else None))
        log(f"part {i + 1}/{len(parts)} done: {len(hs)} highlights, {len(ts)} terms")
        return hs, ts

    failed = []
    with ThreadPoolExecutor(PARALLEL) as ex:
        results = list(ex.map(lambda a: read_part(*a), enumerate(parts)))
    if failed and len(failed) == len(parts):
        raise RuntimeError(failed[0])
    order = {c["id"]: i for i, c in enumerate(chunks)}
    highlights, terms, seen = [], [], set()
    for hs, ts in results:
        highlights += hs
        for t in ts:
            if t["term"].lower() not in seen:
                seen.add(t["term"].lower())
                terms.append(t)
    highlights.sort(key=lambda h: order.get(h["chunk_id"], 0))
    for i, h in enumerate(highlights, 1):
        h["id"] = f"h{i:03d}"
    terms.sort(key=lambda t: order.get(t["chunk_id"], 1e9))
    log(f"{len(highlights)} highlights found on the PDF; writing the summary")

    summary = _summarize(highlights, doc, kind, title, language, own, call, backend, usage, emit, log)

    res = {"pdf": doc["path"], "paper_id": pid, "kind": kind, "title": title, "language": language,
           "backend": backend, "model": usage.model, "created": time.time(), "seconds": round(time.time() - t0),
           "tokens": dict(usage.tokens, total=usage.total()), "summary": summary, "highlights": highlights,
           "terms": terms}
    path_for(doc["path"]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"done in {res['seconds']} s, {usage.total():,} tokens")
    return res


def library():
    """The documents of the current scope (core.scope) with their size and whether they were close-read."""
    con = core.connect()
    rows = con.execute(
        f"SELECT p.id, p.path, p.filename, p.folder, p.kind, p.pages, p.source, p.indexed_at, COALESCE(m.title, p.title) AS title, "
        f"COALESCE(p.source, p.path) AS at, "
        f"COALESCE(m.year, p.year) AS year, m.authors, (SELECT SUM(LENGTH(text)) FROM chunks c WHERE c.paper_id=p.id "
        f"AND c.is_ref=0) AS chars FROM papers p LEFT JOIN meta m ON m.path=p.path WHERE p.status='ok' "
        f"AND {core._kind_sql('p', own=True)} "
        # a copy of a document indexed in another folder is listed under its own folder too, opening the original
        f"UNION ALL SELECT o.id, o.path, o.filename, d.folder, o.kind, o.pages, o.source, o.indexed_at, COALESCE(m.title, o.title), "
        f"COALESCE(d.source, d.path), "
        f"COALESCE(m.year, o.year), m.authors, (SELECT SUM(LENGTH(text)) FROM chunks c WHERE c.paper_id=o.id "
        f"AND c.is_ref=0) FROM papers d JOIN papers o ON o.id=d.dup_of LEFT JOIN meta m ON m.path=o.path "
        f"WHERE d.status='duplicate' AND o.status='ok' AND {core._kind_sql('d', own=True)} "
        f"ORDER BY 4, 3").fetchall()
    done = {p.stem for p in _dir().glob("*.json")}
    seen = opened()
    notes = docnotes._all()
    rules = {}
    out = []
    for r in rows:
        orig = r["source"] or r["path"]
        own = (notes.get(r["path"]) or {}).get("tags")
        if own is None:  # your own list once you edited it; otherwise the rule tags plus the close read's tags
            if orig not in rules:
                rules[orig] = libraries.tag_rules_for(orig)
            own = autotag.tags_for(con, r["id"], r["indexed_at"], r["title"], r["filename"], rules[orig])
            if path_for(r["path"]).stem in done:
                own = list(dict.fromkeys(own + _summary_tags(r["path"])))
        try:
            st = os.stat(orig)
            added = getattr(st, "st_birthtime", None) or st.st_mtime
        except OSError:
            added = None
        out.append(dict(r, words=round((r["chars"] or 0) / 6), read=path_for(r["path"]).stem in done,
                        added=added, opened=seen.get(r["path"]), tags=own))
    return out


def _web_checks(title, summary, ids, src, language, usage, emit):
    """Redo summary["checks"] with web search (Claude only): the AI's own knowledge misses recent events."""
    from . import libraries
    system = llm.prompt("reality_check", title=title, language=language, today=time.strftime("%Y-%m-%d"),
                        facts=libraries.facts_for(src) or "(none recorded)", description="")
    user = json.dumps({"main_call": summary.get("gist", ""), "core_assumptions": summary.get("question", ""),
                       "conclusions": [{"text": f["text"], "highlight_ids": f.get("highlight_ids", [])} for f in summary.get("findings", [])],
                       "claims_to_check": [{"claim": c["claim"], "highlight_ids": c.get("highlight_ids", [])} for c in summary.get("checks", [])],
                       "signals": [{"index": i, "watch": g.get("watch"), "trigger": g.get("trigger"), "breaks": g.get("breaks"),
                                    "assets": [a.get("name") for a in g.get("assets", [])]}
                                   for i, g in enumerate(summary.get("signals", []))]},
                      ensure_ascii=False, indent=1)
    out = llm.call_claude(system, user, CHECK_SCHEMA, usage, emit, tools=["WebSearch"]) or {}
    checks = out.get("checks") or []
    for c in checks:
        c["highlight_ids"] = [x for x in c.get("highlight_ids", []) if x in ids][:3]
        c["sources"] = [u for u in c.get("sources", []) if str(u).startswith(("http://", "https://"))][:3]
    sigs = summary.get("signals") or []
    for st in out.get("signals") or []:
        i = st.get("index")
        if isinstance(i, int) and 0 <= i < len(sigs):
            sigs[i].update(status=st.get("status"), now=st.get("now", ""), as_of=st.get("as_of", ""),
                           sources=[u for u in st.get("sources", []) if str(u).startswith(("http://", "https://"))][:3])
        sigs[i].pop("tests", None)
    if checks:
        summary["checks"] = checks
    mk = [dict(m, sources=[u for u in m.get("sources", []) if str(u).startswith(("http://", "https://"))][:2])
          for m in (out.get("markets") or [])[:8]]
    if mk:
        summary["markets"] = mk
    if checks or sigs:
        summary["checked"] = time.strftime("%Y-%m-%d")


def recheck(pid, log=print, emit=None):
    """Redo only the reality check of a saved close read, with web search. Returns the updated reading."""
    emit = emit or (lambda e: None)
    doc, _ = _doc(pid)
    d = load(doc["path"])
    if not d or "checks" not in (d.get("summary") or {}):
        raise ValueError("this close read has no reality check")
    usage = llm.Usage()
    log("checking the calls against what happened since, with web search")
    _web_checks(d.get("title") or doc["filename"], d["summary"], {h["id"] for h in d.get("highlights", [])}, doc["src"],
                d.get("language") or config.get()["llm"]["language"], usage, emit)
    d.setdefault("tokens", {})
    d["tokens"]["total"] = (d["tokens"].get("total") or 0) + usage.total()
    save(doc["path"], d)
    log(f"done, {usage.total():,} tokens")
    return d, usage


def _summary_tags(pdf):
    try:
        d = json.loads(path_for(pdf).read_text(encoding="utf-8"))
        return [str(x) for x in ((d.get("summary") or {}).get("tags") or [])]
    except (OSError, ValueError, AttributeError):
        return []


def all_terms():
    """Every term from every saved close read, with the document it came from (the Terms panel)."""
    ids = {r[1]: r[0] for r in core.connect().execute("SELECT id, path FROM papers WHERE status='ok'")}
    out = []
    for f in _dir().glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pid = ids.get(d.get("pdf"))
        if pid is None or not isinstance(d, dict):
            continue
        for i, x in enumerate(d.get("terms") or []):
            out.append(dict({k: v for k, v in x.items() if k != "ref"}, i=i, pid=pid, title=d.get("title") or "", created=d.get("created") or 0))
    return out


def _opened_file():
    return config.get().data_dir / "opened.json"


def opened():
    """{pdf path: time it was last opened on the board}, for sorting by recent reading."""
    try:
        return json.loads(_opened_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def mark_opened(path):
    d = opened()
    d[path] = time.time()
    f = _opened_file()
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, f)


def relink(old, new):
    """A document moved: its close reading and its "recently read" time follow it."""
    f = path_for(old)
    if f.is_file() and not path_for(new).exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        d["pdf"] = new
        path_for(new).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(f, f.with_suffix(".moved"))  # kept beside it, not removed
    seen = opened()
    if old in seen:
        seen[new] = max(seen.pop(old), seen.get(new, 0))
        tmp = _opened_file().with_suffix(".tmp")
        tmp.write_text(json.dumps(seen, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, _opened_file())


def edit_highlight(pdf, hid, kind=None, note=None):
    """Your changes to one AI highlight: its kind, and a note of your own (mynote). Saved in the reading's file."""
    f = path_for(pdf)
    if not f.is_file():
        return False
    d = json.loads(f.read_text(encoding="utf-8"))
    for h in d.get("highlights", []):
        if h.get("id") == hid:
            if kind in KINDS:
                h["kind"] = kind
            if note is not None:
                h["mynote"] = str(note).strip()[:4000]
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, f)
            return True
    return False


def edit_term(pdf, i, body):
    """Your changes to one term: meaning, Chinese name, your own source link; reset brings back the AI's text."""
    f = path_for(pdf)
    if not f.is_file():
        return False
    d = json.loads(f.read_text(encoding="utf-8"))
    terms = d.get("terms", [])
    if not 0 <= i < len(terms):
        return False
    t = terms[i]
    if body.get("reset"):
        for k in ("mymeaning", "myzh", "mysource"):
            t.pop(k, None)
    for k, mk, n in (("meaning", "mymeaning", 4000), ("zh", "myzh", 200), ("source", "mysource", 500)):
        if k in body:
            v = str(body[k] or "").strip()[:n]
            if v:
                t[mk] = v
            else:
                t.pop(mk, None)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)
    return True
