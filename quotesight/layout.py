"""Reading order for multi-column pages.

The markdown extractor sometimes reads a two- or three-column page straight across, line by line, so a passage
mixes the columns ("submarine can-58 ka; Lambeck ... yons in the"). Quotes taken from such a passage cannot be
found on the PDF page. Here each page is also read from the positions of its text lines, cut into blocks and
columns: lines stacked in one column form a block, and blocks are put in reading order by Breuel's rules.
A page whose extractor text has words broken at a line end and joined to the other column (see broken_joins) is
re-read in column order.
"""
import re
from statistics import median

ENABLED = True       # pages with broken column joins are re-read in column order
MIXED_AT = 2         # broken joins on a page from which it counts as read straight across
MIN_WORDS = 80       # pages with fewer words are not judged
MAX_ITEMS = 1500     # pages with more text pieces than this are not judged (ordering grows fast with their number)
MAX_BLOCKS = 400     # above this many blocks the page keeps the extractor's order


def _lines(items):
    """Text items of one page merged into lines: (x0, x1, top, bottom, text). PDF y grows upward."""
    rows = []
    for it in sorted(items, key=lambda i: (-round(i.y), i.x)):
        t = it.text
        if not t or not t.strip():
            continue
        h = it.height or it.font_size or 10
        x0, x1, top = it.x, it.x + (it.width or 0), it.y + h
        r = rows[-1] if rows else None
        if r and abs(r["y"] - it.y) < h * 0.4 and -h * 0.3 <= x0 - r["x1"] < h * 0.6:
            r["text"] += ("" if r["text"].endswith(" ") or t.startswith(" ") else " ") + t
            r["x1"] = max(r["x1"], x1)
            r["top"] = max(r["top"], top)
        else:
            rows.append({"x0": x0, "x1": x1, "y": it.y, "top": top, "bot": it.y, "h": h, "text": t})
    return rows


def _blocks(rows):
    """Lines stacked in one column (each just below the last, overlapping it sideways) form a block."""
    lh = median(r["h"] for r in rows) if rows else 10
    blocks = []
    for r in sorted(rows, key=lambda r: (-r["y"], r["x0"])):
        best = None
        for b in blocks:
            last = b["rows"][-1]
            dy = last["y"] - r["y"]
            ov = min(last["x1"], r["x1"]) - max(last["x0"], r["x0"])
            if 0 < dy <= max(last["h"], r["h"]) * 1.7 and ov > 0.5 * min(last["x1"] - last["x0"], r["x1"] - r["x0"]) \
                    and abs(last["h"] - r["h"]) < lh * 0.35:
                if best is None or dy < best[0]:
                    best = (dy, b)
        if best:
            b = best[1]
            b["rows"].append(r)
            b["x0"], b["x1"], b["bot"] = min(b["x0"], r["x0"]), max(b["x1"], r["x1"]), r["bot"]
        else:
            blocks.append({"rows": [r], "x0": r["x0"], "x1": r["x1"], "top": r["top"], "bot": r["bot"]})
    return blocks


def _order(blocks):
    """Reading order (Breuel's rules): a comes before b when they overlap sideways and a is higher, or when a lies
    left of b and no block between them (by height) overlaps both sideways. Topological sort, highest first."""
    n = len(blocks)
    tol = 2
    xo = lambda a, b: min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]) > tol
    before = [set() for _ in range(n)]
    over = [[k for k, c in enumerate(blocks) if k != i and xo(c, a)] for i, a in enumerate(blocks)]  # sideways neighbors
    for i, a in enumerate(blocks):
        for j, b in enumerate(blocks):
            if i == j:
                continue
            if xo(a, b):
                if a["top"] > b["top"]:
                    before[j].add(i)
            elif a["x1"] <= b["x0"] + tol:
                lo, hi = sorted((a["top"], b["top"]))
                if not any(k != j and lo < blocks[k]["top"] < hi and xo(blocks[k], b) for k in over[i]):
                    before[j].add(i)
    out, done = [], set()
    while len(out) < n:
        ready = [k for k in range(n) if k not in done and before[k] <= done]
        if not ready:  # a cycle: take the highest remaining block
            ready = [k for k in range(n) if k not in done]
        k = min(ready, key=lambda k: (-blocks[k]["top"], blocks[k]["x0"]))
        out.append(blocks[k]); done.add(k)
    return out


def page_text(items):
    """A page's text in column reading order, blocks separated by blank lines (lines kept, so hyphens join)."""
    bl = _blocks(_lines(items))
    if len(bl) > MAX_BLOCKS:
        return ""
    return "\n\n".join("\n".join(r["text"].strip() for r in b["rows"]) for b in _order(bl))


_TOK = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*-?")


def broken_joins(markdown, column_text):
    """Hyphenated words in the extractor's text that do not exist in the column-ordered text, such as "can-58" or
    "colli-Earth": a word broken at a line end and joined to the next line of the other column. A page read
    straight across has several; a page read in order has none or one (a compound the two readings spell apart)."""
    md = re.sub(r"[*#_`|>\[\]]", " ", markdown)
    md = re.sub(r"-[ \t]*\n[ \t]*(?=[a-z])", "", md)
    md = re.sub(r"(?<=[a-z])- (?=[a-z])", "", md)  # "po- tential": a line-end hyphen already joined with a space
    col = re.sub(r"(?<=[a-z])- (?=[a-z])", "", column_text)
    have = set(_TOK.findall(re.sub(r"-[ \t]*\n[ \t]*(?=[a-z])", "", col)))
    have |= set(_TOK.findall(re.sub(r"-[ \t]*\n[ \t]*", "-", column_text)))
    have |= {t.split("-", 1)[1] for t in have if "-" in t}  # "tronomically-driven" from a broken "as-tronomically-driven"
    out = []
    for t in _TOK.findall(md):
        if "-" in t.strip("-") and t not in have and t not in out and not re.search(r"\d.*-.*\d", t):  # ids like D42684E1-2B26
            out.append(t)
    return out


def by_page(items):
    pages = {}
    for it in items:
        pages.setdefault(it.page, []).append(it)
    return pages


def fix_pages(path, pages_md):
    """pages_md: {page_number (1-based): markdown}. Returns ({page: text} for mixed pages, {page: broken joins})."""
    import pdf_inspector as p
    items = by_page(p.extract_text_with_positions(path))
    fixed, scores = {}, {}
    for n, md in pages_md.items():
        if n not in items or len(items[n]) > MAX_ITEMS:  # maps and tables full of labels: not judged
            continue
        col = page_text(items[n])
        if not col or len(md.split()) < MIN_WORDS:
            continue
        bad = broken_joins(md, col)
        scores[n] = len(bad)
        if len(bad) >= MIXED_AT:
            fixed[n] = col
    return fixed, scores


def reanchor(quote, page_text, min_chars=16):
    """A quote copied while its page was stored with the columns mixed, matched again against the page's text in
    column order. The quote's pieces (runs of words found on the page) are grouped where they lie next to each other
    in the new text; the group holding the quote's first piece is the sentence the quote meant, and the text it
    spans becomes the quote. Pieces from the other column are dropped. Returns None when nothing fits."""
    def nmap(s):
        out, idx = [], []
        for k, ch in enumerate(s):
            for c in re.sub(r"[^a-z0-9]", "", ch.lower()):
                out.append(c)
                idx.append(k)
        return "".join(out), idx
    page = re.sub(r"\s+", " ", page_text)
    P, pidx = nmap(page)
    words = quote.split()
    if P.find(nmap(quote)[0]) >= 0:
        return None  # already on the page as it is
    pieces, i = [], 0
    while i < len(words):  # longest run of words from i that occurs on the page
        best, j = None, i + 1
        while j <= len(words):
            q = nmap(" ".join(words[i:j]))[0]
            at = P.find(q) if len(q) >= 4 else -1
            if at < 0 and best is not None:
                break
            if at >= 0 and len(q) >= min_chars:
                best = (at, at + len(q), j)
            j += 1
        if best:
            pieces.append(best[:2])
            i = best[2]
        else:
            i += 1
    if not pieces:
        return None
    first = pieces[0]
    group = [first]
    for a, b in sorted(pieces[1:]):
        lo, hi = min(x[0] for x in group), max(x[1] for x in group)
        if a >= hi and a - hi <= 15:  # continues soon after the group (a short word the pieces missed)
            group.append((a, b))
    lo, hi = min(x[0] for x in group), max(x[1] for x in group)
    s, e = pidx[lo], pidx[hi - 1] + 1
    end = re.search(r"[.!?](?=\s+[A-Z(]|\s*$)", page[e - 1:e + 400])  # finish the sentence the pieces broke off
    if end:
        e = e - 1 + end.end()
    return re.sub(r"(?<=[a-z])- (?=[a-z])", "", page[s:e].strip())  # "sedi- mentation": a line-end hyphen
