"""Evidence search with an LLM, through a local command-line agent (Claude Code or Codex CLI).

Pipeline (no tool permissions are given to the model):
1. plan    the model turns the user's input into 2-4 search queries
2. search  QuoteSight runs them (hybrid search) and collects the best passages
3. select  the model picks verbatim quotes, a stance and a short note for each
4. verify  every quote is checked against the stored passage text

Both CLIs run on the user's own subscription or login; no API key is needed. Token usage and, for
Claude, the account's rate-limit windows are read from the CLI's JSON stream.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import config, core

PROMPTS = Path(__file__).parent / "prompts"

PLAN_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {"kind": {"type": "string", "enum": ["claim", "topic"]},
                   "queries": {"type": "array", "items": {"type": "string"}}},
    "required": ["kind", "queries"],
}
SELECT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "summary": {"type": "string"},
        "findings": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"chunk_id": {"type": "integer"}, "quote": {"type": "string"},
                           "stance": {"type": "string", "enum": ["support", "refute", "context"]},
                           "note": {"type": "string"},
                           "relevance": {"type": "string", "enum": ["high", "medium", "low"]}},
            "required": ["chunk_id", "quote", "stance", "note", "relevance"]}},
    },
    "required": ["summary", "findings"],
}


def history_dir():
    d = config.get().data_dir / "history"
    d.mkdir(exist_ok=True)
    return d


def prompt(name, template=None, **kw):
    """Fill prompts/<name>.md, or template (a workspace's own version of it) when one is given."""
    cfg = config.get()
    text = template or (PROMPTS / f"{name}.md").read_text(encoding="utf-8")
    kinds = core.scope()
    desc = {"paper": cfg["library"]["description"], "report": cfg["reports"]["description"]}
    if "description" not in kw:
        from . import libraries
        ws = libraries.workspace_of(core.scope_name())  # a workspace's own line wins over the per-kind ones
        kw["description"] = (ws or {}).get("description") or " and ".join(desc[k] for k in kinds)
    kw.setdefault("language", cfg["llm"]["language"])
    return text.format(**kw)


def _json_from_text(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    return json.loads(m.group(0)) if m else None


def _exe(name):
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"`{name}` was not found on PATH. Install it and log in first.")
    return path


def _windows_script(path):
    return sys.platform.startswith("win") and path.lower().endswith((".cmd", ".bat"))


class Usage:
    def __init__(self):
        self.tokens = {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}
        self.cost = 0.0
        self.limits = None
        self.model = None

    def add(self, d):
        for k in self.tokens:
            self.tokens[k] += d.get(k, 0) or 0

    def total(self):
        return sum(self.tokens.values())


def call_claude(system, user, schema, usage, emit, model=None, tools=None):
    """tools: Claude Code tools the model may use in this call (for example ["WebSearch"]); none by default."""
    cfg = config.get()["llm"]
    exe = _exe("claude")
    tl = ",".join(tools or [])
    cmd = [exe, "-p", "--model", model or cfg["claude_model"], "--effort", cfg["claude_effort"],
           "--output-format", "stream-json", "--verbose", "--tools", tl] + (["--allowedTools", tl] if tl else []) + [
           "--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "", "--no-session-persistence"]
    if not _windows_script(exe):
        cmd += ["--system-prompt", system, "--json-schema", json.dumps(schema)]
    else:
        # claude.cmd runs through cmd.exe, which breaks multi-line or quoted arguments and caps the
        # command line at 8191 characters, so the prompt and schema go through stdin instead.
        user = system + "\n\n---\n\n" + user + "\n\nReturn JSON matching this schema:\n" + json.dumps(schema)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", cwd=tempfile.gettempdir())
    proc.stdin.write(user)
    proc.stdin.close()
    result = None
    for line in proc.stdout:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        t = d.get("type")
        if t == "rate_limit_event":
            win = (d.get("rate_limit_info") or {}).get("unifiedWindows") or {}
            usage.limits = {k: {"used": v.get("utilization"), "resets_at": v.get("resetsAt")} for k, v in win.items()}
            emit({"kind": "limits", "limits": usage.limits})
        elif t == "result":
            result = d
    proc.wait()
    if not result or result.get("is_error"):
        raise RuntimeError((result or {}).get("result") or proc.stderr.read()[-800:] or "Claude returned nothing")
    u = result.get("usage") or {}
    usage.add({"input": u.get("input_tokens"), "cache_write": u.get("cache_creation_input_tokens"),
               "cache_read": u.get("cache_read_input_tokens"), "output": u.get("output_tokens")})
    usage.cost += result.get("total_cost_usd") or 0
    mids = list((result.get("modelUsage") or {}).keys())
    if mids:
        m = re.match(r"claude-([a-z]+)-(\d+)-(\d+)", mids[0])
        usage.model = f"{m.group(1).title()} {m.group(2)}.{m.group(3)}" if m else mids[0]
    emit({"kind": "usage", "tokens": dict(usage.tokens)})
    return result.get("structured_output") or _json_from_text(result.get("result"))


def call_codex(system, user, schema, usage, emit, model=None):
    cfg = config.get()["llm"]
    exe = _exe("codex")
    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "schema.json"
        sp.write_text(json.dumps(schema), encoding="utf-8")
        cmd = [exe, "exec", "--json", "--output-schema", str(sp), "--sandbox", "read-only", "--skip-git-repo-check",
               "-c", f'model_reasoning_effort="{cfg["codex_effort"]}"']
        if model or cfg["codex_model"]:
            cmd += ["--model", model or cfg["codex_model"]]
        cmd.append("-")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, encoding="utf-8", errors="replace", cwd=tmp)
        proc.stdin.write(system + "\n\n---\n\n" + user)
        proc.stdin.close()
        text = None
        for line in proc.stdout:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") == "item.completed" and (d.get("item") or {}).get("type") == "agent_message":
                text = d["item"].get("text")
            elif d.get("type") == "turn.completed":
                u = d.get("usage") or {}
                usage.add({"input": (u.get("input_tokens") or 0) - (u.get("cached_input_tokens") or 0),
                           "cache_read": u.get("cached_input_tokens"), "output": u.get("output_tokens")})
                emit({"kind": "usage", "tokens": dict(usage.tokens)})
            elif d.get("type") in ("error", "turn.failed"):
                raise RuntimeError(json.dumps(d)[:800])
        proc.wait()
        usage.model = cfg["codex_model"] or "Codex"
    if text is None:
        raise RuntimeError(proc.stderr.read()[-800:] or "Codex returned nothing")
    return _json_from_text(text)


def codex_limits():
    """The Codex account's 5-hour and weekly windows, from the newest Codex session log that has them.
    `codex exec --json` does not stream them, but every Codex run (ours or the user's own) logs them."""
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    try:
        files = sorted(home.glob("*/*/*/rollout-*.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)[:8]
    except OSError:
        return None
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            if '"rate_limits"' not in line:
                continue
            try:
                rl = (json.loads(line).get("payload") or {}).get("rate_limits") or {}
            except ValueError:
                continue
            out = {}
            for w in (rl.get("primary"), rl.get("secondary")):
                if w and w.get("used_percent") is not None:
                    gone = (w.get("resets_at") or 0) and w["resets_at"] < time.time()  # window reset since this log
                    out["five_hour" if (w.get("window_minutes") or 0) <= 1440 else "seven_day"] = {
                        "used": 0 if gone else w["used_percent"] / 100, "resets_at": None if gone else w.get("resets_at")}
            if out:
                return out
    return None


# To add a model or provider: write call_<name>(system, user, schema, usage, emit) like the two above,
# register it here, and add <name>_model / <name>_effort to [llm] in the config. See prompts/add_model.md.
BACKENDS = {"claude": call_claude, "codex": call_codex}
LABELS = {"claude": "Claude", "codex": "Codex"}


_CITE = re.compile(r"^\d{1,3}(?:\s*[,–-]\s*\d{1,3})*$")
_UNIT = re.compile(r"(?:^|[^A-Za-z])(?:k?m|cm|mm|s|yr|ka|Ma|g|kg|L|ha)\s?$")


def strip_cites(s):
    """Drop superscript citation numbers (landslides<sup>3,55–57</sup>) but keep isotopes
    (<sup>10</sup>Be), exponents (s<sup>–1</sup>) and units (km<sup>2</sup>)."""
    s = s or ""

    def sup(m):
        x, before = m.group(1).strip(), s[max(0, m.start() - 4):m.start()]
        if not _CITE.match(x) or _UNIT.search(before) or not re.search(r"[A-Za-z.,;:)\]]$", before):
            return m.group(0)
        return ""
    s = re.sub(r"<sup>([^<]*)</sup>(?![A-Za-z])", sup, s)
    return re.sub(r"([a-z)])(\d{1,3}(?:[,–]\d{1,3})+)(?=[\s.,;:)]|$)", r"\1", s)


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"</?su[pb]>", "", s.lower()))


def verify(quote, text):
    """True if the quote appears in the passage, ignoring spacing, punctuation, citation numbers and margin line numbers."""
    quote, text = core.strip_quote_numbers(quote, text), core.strip_line_numbers(text)
    return (_match(quote, text) or _match(strip_cites(quote), strip_cites(text))
            or cover(strip_cites(quote), strip_cites(text)) >= 0.8)


def cover(quote, text):
    """Fraction of the quote found in the passage in order, allowing breaks. Text extraction can put a footnote or a
    column break inside a sentence (par- <footer> ent magmas), so a true quote may sit in the passage in two pieces."""
    q, t = _norm(quote), _norm(text)
    if not q:
        return 0.0
    start, last, matched = 0, 0, 0
    while start < len(q):
        for L in range(len(q) - start, 19, -3):
            p = t.find(q[start:start + L], last)
            if p >= 0:
                matched += L; start += L; last = p + L
                break
        else:
            start += 10
    return matched / len(q)


def _match(quote, text):
    q, t = _norm(quote), _norm(text)
    if not q:
        return False
    if q in t:
        return True
    pieces = [q[i:i + 40] for i in range(0, max(1, len(q) - 39), 20)]
    return sum(p in t for p in pieces) >= 0.8 * len(pieces)


# Two depths: "standard" (~30 s) and "broad" (~60 s: more queries for a topic, more passages, and sentences from
# papers that only mention the topic in passing are kept as "low" relevance instead of dropped).
DEPTH = {
    "standard": {"n_queries": "2 to 4", "max_queries": 4, "passages_key": "max_passages",
                 "keep_rule": "Drop passages that only share the topic or the words."},
    "broad": {"n_queries": "3 or 4 for a claim, 5 or 6 for a topic", "max_queries": 6, "passages_key": "max_passages_broad",
              "keep_rule": "Also keep sentences from papers whose main subject is something else but that say something specific about the input (a value, a case, a comparison, a stated mechanism); mark these \"low\" rather than dropping them. Drop passages that only share the words."},
}


def run(text, backend=None, on_event=None, language=None, max_findings=20, depth="standard", per_paper=5):
    cfg = config.get()
    language = language or cfg["llm"]["language"]
    backend = backend or cfg["llm"]["backend"]
    call = BACKENDS.get(backend)
    if not call:
        return {"ok": False, "error": f"unknown LLM backend: {backend}"}
    emit = on_event or (lambda e: None)
    usage = Usage()
    t0 = time.time()
    try:
        emit({"kind": "status", "text": "planning queries"})
        D = DEPTH.get(depth, DEPTH["standard"])
        plan = call(prompt("plan", language=language, n_queries=D["n_queries"]), "Input: " + text, PLAN_SCHEMA, usage, emit) or {}
        queries = [q for q in plan.get("queries", []) if q.strip()][:D["max_queries"]] or [text]
        kind = plan.get("kind", "claim")
        for q in queries:
            emit({"kind": "query", "text": q})

        emit({"kind": "status", "text": f"searching ({len(queries)} queries)"})
        seen, passages = set(), []
        budget = cfg["llm"].get(D["passages_key"]) or cfg["llm"]["max_passages"]
        per = max(6, budget // len(queries))
        for q in queries + [text]:
            for r in core.search(q, limit=per, max_per_paper=2)["results"]:
                if r["chunk_id"] not in seen:
                    seen.add(r["chunk_id"])
                    passages.append(r)
        passages = passages[:budget]
        # Papers that rank high as a whole for the input but matched no narrow query still get their best passage read.
        for r in core.search(text, limit=15, by_paper=True, per_paper=1)["results"]:
            for h in r["passages"]:
                if h["chunk_id"] not in seen:
                    seen.add(h["chunk_id"])
                    passages.append({"chunk_id": h["chunk_id"], "page": h["page"], "passage": h["passage"], "paper": r["paper"]})
        max_findings = max(1, min(int(max_findings or 20), 20))
        per_paper = max(1, min(int(per_paper or 5), 10))

        both = len(core.scope()) > 1

        def read(pass_list, label):
            tag = lambda r: (r["paper"].get("kind") or "paper") + " | " if both else ""
            block = "\n\n".join(f"[#{r['chunk_id']}] {tag(r)}{r['paper']['file']} | {r['paper']['folder']} | p.{r['page']}\n"
                                f"{r['passage']}" for r in pass_list)
            emit({"kind": "status", "text": f"{label} {len(pass_list)} passages"})
            o = call(prompt("select", kind=kind, language=language, max_findings=max_findings, per_paper=per_paper,
                            keep_rule=D["keep_rule"]), f"Input: {text}\n\nPassages:\n\n{block}", SELECT_SCHEMA, usage, emit)
            if not o:
                raise RuntimeError("could not parse the model's answer")
            return o

        out = read(passages, "reading")
        n_passages = len(passages)

        # Coverage: fewer papers than the limit means the first queries may have missed some. Run one follow-up round
        # with new angles; it adds papers only if they really bear on the input.
        found = {}
        for f in out.get("findings", []):
            found.setdefault(f.get("chunk_id"), f)
        ids = [cid for cid in found if cid]
        n_papers = len({r[0] for r in core.connect().execute(
            f"SELECT paper_id FROM chunks WHERE id IN ({','.join('?' * len(ids))})", ids)}) if ids else 0
        if ids and n_papers < max_findings:
            emit({"kind": "status", "text": "looking for more papers"})
            kept = "\n".join(f"- {f['quote'][:160]}" for f in list(found.values())[:20])
            plan2 = call(prompt("plan_more", language=language, n_queries="3 or 4"),
                         f"Input: {text}\n\nKept quotes:\n{kept}\n\nQueries already run:\n" + "\n".join(queries), PLAN_SCHEMA, usage, emit) or {}
            more_q = [q for q in plan2.get("queries", []) if q.strip() and q not in queries][:4]
            for q in more_q:
                emit({"kind": "query", "text": q})
            extra = []
            for q in more_q:
                for r in core.search(q, limit=max(6, budget // 4), max_per_paper=2)["results"]:
                    if r["chunk_id"] not in seen:
                        seen.add(r["chunk_id"])
                        extra.append(r)
            if extra:
                queries = queries + more_q
                out2 = read(extra[:budget], "reading more")
                n_passages += len(extra[:budget])
                out["findings"] = out.get("findings", []) + [f for f in out2.get("findings", []) if f.get("chunk_id") not in found]
    except Exception as e:
        return {"ok": False, "error": str(e), "tokens": dict(usage.tokens, total=usage.total()),
                "limits": usage.limits, "seconds": round(time.time() - t0, 1)}

    con = core.connect()
    findings = []
    for f in out.get("findings", []):
        row = con.execute(core.PAPER_SQL + "WHERE c.id=?", (f.get("chunk_id"),)).fetchone()
        if row:
            findings.append({"chunk_id": row["id"], "page": row["page"], "quote": f["quote"], "stance": f["stance"],
                             "note": f.get("note", ""), "relevance": f.get("relevance", "medium"),
                             "verified": verify(f["quote"], row["text"]),
                             "passage": row["text"], "paper": core.paper_info(row)})
    clean_findings(findings)
    kept, cnt = [], {}
    for f in findings:
        pid = f["paper"]["id"]
        if (pid not in cnt and len(cnt) >= max_findings) or cnt.get(pid, 0) >= per_paper:
            continue
        cnt[pid] = cnt.get(pid, 0) + 1
        kept.append(f)
    findings = kept
    kinds = core.scope()
    res = {"ok": True, "claim": text, "kind": kind, "scope": core.scope_name(), "kinds": list(kinds),
           "backend": backend, "model_name": usage.model,
           "effort": cfg["llm"].get(f"{backend}_effort"), "depth": depth, "summary": out.get("summary", ""), "queries": queries,
           "findings": findings, "n_passages": n_passages, "tokens": dict(usage.tokens, total=usage.total()),
           "cost_usd_list_price": round(usage.cost, 4), "limits": usage.limits,
           "seconds": round(time.time() - t0, 1), "time": time.time()}
    hid = time.strftime("%Y%m%d-%H%M%S")
    res["history_id"] = hid
    (history_dir() / f"{hid}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def _hist_sub(name):
    d = history_dir() / name  # "archive": topics not active now; "trash": deleted searches, recoverable by hand
    d.mkdir(exist_ok=True)
    return d


def list_history(archived=False):
    out = []
    for p in sorted((_hist_sub("archive") if archived else history_dir()).glob("*.json"), reverse=True):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({"id": p.stem, "claim": d.get("claim"), "model": d.get("model_name") or d.get("backend"),
                    "n": len(d.get("findings", [])), "tokens": (d.get("tokens") or {}).get("total"), "time": d.get("time"),
                    "archived": archived, "scope": d.get("scope") or "paper",
                    "text": " ".join([d.get("summary", "")] + [f.get("quote", "") + " " + f["paper"].get("file", "")
                                                              for f in d.get("findings", [])])})
    return out


def _hist_path(hid):
    if not re.fullmatch(r"[0-9-]+", hid):
        return None
    for d in (history_dir(), _hist_sub("archive")):
        if (d / f"{hid}.json").is_file():
            return d / f"{hid}.json"
    return None


def move_history(hid, action):
    """action: 'archive', 'unarchive' or 'delete' (moved to history/trash, recoverable by hand)."""
    p = _hist_path(hid)
    dest = {"archive": _hist_sub("archive"), "unarchive": history_dir(), "delete": _hist_sub("trash")}.get(action)
    if not p or dest is None:
        return False
    p.replace(dest / p.name)
    return True


SHORT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["titles"],
                "properties": {"titles": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["id", "title"], "properties": {"id": {"type": "string"}, "title": {"type": "string"}}}}}}


def _shorten(items):
    """One small-model call that turns long search topics into one short line each; saved so it runs once per search."""
    cfg = config.get()["llm"]
    usage = Usage()
    listing = "\n".join(f"{hid}: {claim}" for hid, claim in items)
    sys_p = ("Compress each research search topic into one short line (at most 10 English words or 20 Chinese "
             "characters), in the topic's own language, keeping the subject and what is being asked. No quotes, no "
             "trailing period. Return JSON.")
    out = call_claude(sys_p, listing, SHORT_SCHEMA, usage, lambda e: None, model=cfg.get("claude_vocab_model") or "haiku")
    return {x["id"]: x["title"].strip() for x in (out or {}).get("titles", []) if x.get("title")}, usage.total()


def searches_for(pid):
    """The saved searches that quoted this document, newest first, with those quotes (to overlay them in close reading)."""
    con = core.connect()
    chunks = {r[0] for r in con.execute("SELECT id FROM chunks WHERE paper_id=?", (pid,))}
    out, todo, files = [], [], {}
    for p in history_dir().glob("*.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        fs = [f for f in d.get("findings", []) if f.get("chunk_id") in chunks or (f.get("paper") or {}).get("id") == pid]
        if not fs:
            continue
        claim = d.get("claim") or ""
        short = d.get("short") or (claim if len(claim) <= 60 else "")
        if not short:
            todo.append((p.stem, claim))
            files[p.stem] = (p, d)
        out.append({"hid": p.stem, "claim": claim, "short": short, "time": d.get("time"),
                    "findings": [{"page": f.get("page"), "quote": f.get("quote"), "stance": f.get("stance"),
                                  "note": f.get("note") or ""} for f in fs]})
    tokens = 0
    if todo:
        try:
            got, tokens = _shorten(todo[:30])
        except Exception:
            got = {}
        for hid, title in got.items():
            if hid in files:
                p, d = files[hid]
                d["short"] = title
                p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        for x in out:
            x["short"] = x["short"] or got.get(x["hid"]) or x["claim"][:60] + "…"
    out.sort(key=lambda x: x.get("time") or 0, reverse=True)
    return out, tokens


def load_history(hid):
    p = _hist_path(hid)
    if not p:
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    con = core.connect()
    for f in d.get("findings", []):
        row = con.execute(core.PAPER_SQL + "WHERE c.id=?", (f.get("chunk_id"),)).fetchone()
        if row:
            f["paper"] = core.paper_info(row)
    return d


# ---- after the search: repair, score, read more of one paper ----

def rewrite_history(res):
    p = _hist_path(res.get("history_id") or "")
    if p:
        p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


def _in_paper(quote, pid, near, con):
    """The passage of this paper that holds the quote, nearest to the passage the model named first. The model often
    gives a neighboring passage's id (one page off); a quote cut by a passage boundary is matched across the pair."""
    rows = con.execute(core.PAPER_SQL + "WHERE c.paper_id=? ORDER BY ABS(c.id-?)", (pid, near or 0)).fetchall()
    for r in rows:
        if verify(quote, r["text"]):
            return r
    by = {r["id"]: r for r in rows}
    for r in rows:
        n = by.get(r["id"] + 1)
        if n and verify(quote, r["text"] + " " + n["text"]):
            return r
    return None


def repair_findings(res):
    """A quote the model attributed to the wrong passage: look for it in the library; drop it when it exists nowhere."""
    con = core.connect()
    out, seen = [], set()
    for f in res.get("findings", []):
        if f.get("passage"):
            f["verified"] = verify(f["quote"], f["passage"])
        if f.get("passage") and not f["verified"] and (f.get("paper") or {}).get("id"):
            row = _in_paper(f["quote"], f["paper"]["id"], f.get("chunk_id"), con)
            if row:
                f.update(chunk_id=row["id"], page=row["page"], passage=row["text"], verified=True, paper=core.paper_info(row))
        if f.get("passage") and not f["verified"]:
            found = None
            try:
                for x in core.search(f["quote"][:300], limit=6, max_per_paper=2)["results"]:
                    if verify(f["quote"], x["passage"]):
                        found = x
                        break
            except Exception:
                found = None
            if found:
                row = con.execute(core.PAPER_SQL + "WHERE c.id=?", (found["chunk_id"],)).fetchone()
                if row:
                    f.update(chunk_id=row["id"], page=row["page"], passage=row["text"], verified=True,
                             paper=core.paper_info(row))
            elif cover(f["quote"], f["passage"]) < 0.5:
                continue
        key = (f["chunk_id"], _norm(f.get("quote") or "")[:120])  # two different quotes from one passage both stay
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    clean_findings(out)
    res["findings"] = out


def score_papers(res):
    """Whole-paper relevance without the model: for the input and every query, the share (%) of each paper in the
    hybrid ranking over all its passages; averaged. Keyed by paper id."""
    ids = {f["paper"]["id"] for f in res.get("findings", [])}
    if not ids:
        return
    qs = [res["claim"]] + [q for q in (res.get("queries") or []) if q and q != res["claim"]]
    acc = {}
    for q in qs:
        for x in core.search(q, limit=100, by_paper=True, per_paper=3)["results"]:
            pid = x["paper"]["id"]
            if pid in ids:
                acc[pid] = acc.get(pid, 0) + x["share"]
    res["paper_scores"] = {str(pid): round(acc.get(pid, 0) / len(qs), 2) for pid in ids}


READ_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {"summary": {"type": "string"}, "findings": SELECT_SCHEMA["properties"]["findings"]},
    "required": ["summary", "findings"],
}


CHAT_SCHEMA = {"type": "object", "additionalProperties": False,
               "properties": {"answer": {"type": "string"}}, "required": ["answer"]}


def chat(claim, findings, messages, backend=None, language=None, emit=None):
    """Follow-up discussion of one search: the topic and its quotes are the background, numbered [1].. in list order."""
    cfg = config.get()
    language = language or cfg["llm"]["language"]
    call = BACKENDS.get(backend or cfg["llm"]["backend"])
    if not call:
        return {"ok": False, "error": "unknown LLM backend"}

    def src(f):
        p = f.get("paper") or {}
        a = (p.get("authors") or "").split("; ")[0].split(",")[0]
        who = " ".join(x for x in (a + (" et al." if ";" in (p.get("authors") or "") else ""), str(p.get("year") or "")) if x.strip())
        return f"{who or p.get('title') or p.get('file') or '?'} ({(p.get('title') or '')[:90]})"

    quotes = "\n\n".join(f"[{i}] {src(f)}, p.{f.get('page')}, {f.get('stance')}: \"{(f.get('quote') or '')[:600]}\""
                          + (f"\n    note: {f['note']}" if f.get("note") else "") for i, f in enumerate(findings, 1)) or "(none)"
    system = prompt("chat", claim=claim, quotes=quotes.replace("{", "(").replace("}", ")"), language=language)
    turns = [m for m in messages if m.get("text")][-12:]
    convo = "\n\n".join(("Researcher: " if m.get("role") == "user" else "You: ") + m["text"] for m in turns[:-1])
    user = (f"Conversation so far:\n\n{convo}\n\n" if convo else "") + "Researcher: " + turns[-1]["text"]
    usage = Usage()
    try:
        out = call(system, user, CHAT_SCHEMA, usage, emit or (lambda e: None))
    except Exception as e:
        return {"ok": False, "error": str(e)}
    answer = (out or {}).get("answer") if isinstance(out, dict) else None
    if not answer:
        return {"ok": False, "error": "could not parse the model's answer"}
    return {"ok": True, "answer": answer.strip(), "tokens": usage.total()}


def read_paper(claim, paper_id, backend=None, language=None, per_paper=5, have=(), emit=None):
    """The model reads one whole paper against the input and returns findings (support / refute / context).
    per_paper 0 lets the model decide how many (at most 15)."""
    cfg = config.get()
    language = language or cfg["llm"]["language"]
    call = BACKENDS.get(backend or cfg["llm"]["backend"])
    if not call:
        return {"ok": False, "error": "unknown LLM backend"}
    con = core.connect()
    rows = con.execute("SELECT c.id, c.page, c.text, p.filename, p.folder FROM chunks c JOIN papers p ON p.id=c.paper_id "
                       "WHERE c.paper_id=? AND c.is_ref=0 ORDER BY c.ord LIMIT 60", (paper_id,)).fetchall()
    if not rows:
        return {"ok": False, "error": "no readable text in this paper"}
    per_paper = max(0, min(int(per_paper), 20))
    limit = f"At most {per_paper} quotes" if per_paper else "As many quotes as are truly relevant, at most 15"
    block = "\n\n".join(f"[#{r['id']}] {r['filename']} | {r['folder']} | p.{r['page']}\n{r['text']}" for r in rows)
    shown = "\n".join("- " + q[:160] for q in list(have)[:30]) or "(none)"
    usage = Usage()
    try:
        out = call(prompt("read_paper", language=language, limit=limit),
                   f"Input: {claim}\n\nAlready shown:\n{shown}\n\nPassages:\n\n{block}", READ_SCHEMA, usage, emit or (lambda e: None))
    except Exception as e:
        return {"ok": False, "error": str(e)}
    if not out:
        return {"ok": False, "error": "could not parse the model's answer"}
    findings = []
    for f in out.get("findings", [])[:(per_paper or 15)]:
        row = con.execute(core.PAPER_SQL + "WHERE c.id=? AND p.id=?", (f.get("chunk_id"), paper_id)).fetchone()
        if row:
            findings.append({"chunk_id": row["id"], "page": row["page"], "quote": f["quote"], "stance": f["stance"],
                             "note": f.get("note", ""), "relevance": f.get("relevance", "medium"),
                             "verified": verify(f["quote"], row["text"]), "passage": row["text"], "added": True,
                             "paper": core.paper_info(row)})
    clean_findings(findings)
    return {"ok": True, "findings": findings, "tokens": usage.total()}

def clean_findings(findings):
    """Drop margin line numbers from each quote and passage. Returns True if anything changed."""
    changed = False
    for f in findings:
        if not f.get("passage") or not core.paper_numbered(f["paper"]["id"]):
            continue
        q, p = core.strip_quote_numbers(f["quote"], f["passage"]), core.strip_line_numbers(f["passage"])
        if q != f["quote"] or p != f["passage"]:
            f["quote"], f["passage"], changed = q, p, True
    return changed
