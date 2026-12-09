"""Reference definitions for terms, looked up on public reference sites by this program (no AI, no tokens).

The AI that close-reads a document explains each term in its context and labels its field. This module then looks the
term up on a reference site chosen by field and keeps the site's own definition with a link to the exact entry, so a
reader can check the AI's explanation against a citable source:

- geology and petroleum: SLB Energy Glossary (glossary.slb.com), then Wikipedia
- climate and general science: Wikipedia (English), with the title of the matching Chinese Wikipedia article
- everyday words: Wiktionary, then Wikipedia

An entry is used only when its title matches the term (case, hyphens, plural and Wikipedia's own redirects aside);
otherwise the term is marked as having no matching entry. Sites that refuse programs (Britannica, the AMS Glossary of
Meteorology, SEG Wiki) and sites without a public interface (术语在线, 中国大百科全书) are only offered as search
links in the board. Only the term itself is sent to these sites.
"""
import html
import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "QuoteSight/0.1 (local reading tool)"
FIELDS = ["geology", "climate", "science", "everyday"]


def _get(url, timeout=12):
    from .meta import SSL_CTX  # certificates that work with every Python install (as for Crossref)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
            return r.status, r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def norm(s):
    return re.sub(r"[\s\-‐-―_]+", " ", (s or "").lower()).strip()


def _variants(term):
    t = term.strip()
    out = [t]
    if re.search(r"[^s]s$", t):
        out.append(t[:-1])
    if t.endswith("es"):
        out.append(t[:-2])
    return out


def _same(a, b):
    a, b = norm(a), norm(b)
    return a == b or a.rstrip("s") == b.rstrip("s")


def _clip(text, n=420):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= n:
        return text
    cut = text[:n]
    end = max(cut.rfind(". "), cut.rfind("; "))
    return (cut[:end + 1] if end > 120 else cut.rsplit(" ", 1)[0] + "…").strip()


def slb(term):
    for v in _variants(term):
        slug = re.sub(r"[^a-z0-9]+", "_", v.lower()).strip("_")
        if not slug:
            continue
        url = f"https://glossary.slb.com/en/terms/{slug[0]}/{slug}"
        code, page = _get(url)
        if code != 200 or not page:
            continue
        m = re.search(r'<meta name="description" content="([^"]+)"', page)
        title = re.search(r"<title>\s*([^<|]+)", page)
        if m and (not title or _same(html.unescape(title.group(1)), v)):
            return {"source": "SLB Energy Glossary", "title": v, "url": url, "definition": _clip(html.unescape(m.group(1)))}
    return None


def wikipedia(term):
    titles = "|".join(_variants(term))
    q = urllib.parse.urlencode({"action": "query", "titles": titles, "redirects": 1, "prop": "extracts|langlinks|info|pageprops",
                                "exintro": 1, "explaintext": 1, "exsentences": 3, "lllang": "zh", "inprop": "url",
                                "format": "json", "formatversion": 2})
    code, body = _get("https://en.wikipedia.org/w/api.php?" + q)
    if code != 200:
        return None
    try:
        d = json.loads(body)["query"]
    except (ValueError, KeyError):
        return None
    for p in d.get("pages", []):
        if p.get("missing") or "disambiguation" in (p.get("pageprops") or {}) or not p.get("extract"):
            continue
        res = {"source": "Wikipedia", "title": p["title"], "url": p.get("fullurl") or
               "https://en.wikipedia.org/wiki/" + urllib.parse.quote(p["title"].replace(" ", "_")), "definition": _clip(p["extract"])}
        zh = (p.get("langlinks") or [{}])[0].get("title")
        if zh:
            res["zh"] = {"name": zh, "url": "https://zh.wikipedia.org/wiki/" + urllib.parse.quote(zh)}
        return res
    return None


def wiktionary(term):
    for v in _variants(term):
        code, body = _get("https://en.wiktionary.org/api/rest_v1/page/definition/" + urllib.parse.quote(v.replace(" ", "_")))
        if code != 200:
            continue
        try:
            senses = json.loads(body).get("en") or []
        except ValueError:
            continue
        for s in senses:
            for d in s.get("definitions", []):
                text = html.unescape(re.sub(r"<[^>]+>", "", d.get("definition", ""))).strip()
                if text:
                    return {"source": "Wiktionary", "title": v, "url": "https://en.wiktionary.org/wiki/" + urllib.parse.quote(v.replace(" ", "_")),
                            "definition": _clip(f"({s.get('partOfSpeech', '').lower()}) {text}")}
    return None


ORDER = {"geology": [slb, wikipedia], "climate": [wikipedia], "science": [wikipedia], "everyday": [wiktionary, wikipedia]}


def lookup(term, field=None):
    """The first matching entry on the sites for this field; {"none": True} when none matches. The Chinese name
    comes from the Chinese Wikipedia article linked to the matching English one."""
    found = None
    for fn in ORDER.get(field, [wikipedia, slb]):
        found = fn(term)
        if found:
            break
    zh = (found or {}).get("zh")
    if not zh and (not found or found["source"] != "Wikipedia"):
        w = wikipedia(term)
        zh = w.get("zh") if w else None
    out = dict(found or {"none": True}, checked=time.time())
    if zh:
        out["zh"] = zh
    return out


def lookup_all(terms, workers=4):
    """Fill term["ref"] for each term (in place). Network errors leave a term without ref, to try again later."""
    def one(t):
        try:
            t["ref"] = lookup(t["term"], t.get("field"))
        except Exception:
            pass
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, terms))
    return terms
