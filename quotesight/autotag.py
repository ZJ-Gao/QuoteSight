"""Tags from keyword rules, no AI: each workspace may keep a short rule list, one tag per line,
"tag: keyword, keyword, ...". A file gets a tag when a keyword is in its title or file name, or appears often enough
in its first pages (text that is already in the index, so tagging costs no tokens and takes milliseconds).

A keyword with a capital letter matches case-sensitively ("US", "Fed"), one in lower case matches any case
("inflation"). Latin keywords match whole words only; Chinese keywords match anywhere.
"""
import hashlib
import re

PAGES = 3          # pages read from the start of each file
BODY_HITS = 6      # keyword hits in those pages that earn the tag when the title has none

DEFAULT_FINANCE = """宏观: macro, macroeconomic, GDP, inflation, monetary policy, fiscal policy, central bank, interest rates, recession, economic outlook, economy, economics, stimulus, fiscal, property sector, 宏观, 经济, 刺激, 房地产, 通胀, 货币政策, 财政政策, 利率, 央行
美国: United States, U.S., US, USA, Fed, FOMC, Federal Reserve, Treasury, Treasuries, Wall Street, 美国, 美联储, 美债
中国: China, Chinese, PBOC, PBoC, renminbi, RMB, CNY, yuan, Beijing, 中国, 人民币, 人民银行, A股, 港股
欧洲: Europe, European, euro area, Eurozone, ECB, Germany, 欧洲, 欧元区, 欧央行
日本: Japan, Japanese, BoJ, BOJ, yen, 日本, 日元"""


def parse(text):
    """[(tag, [keywords])] from the rule text; lines without a colon or keywords are skipped."""
    out = []
    for line in (text or "").splitlines():
        line = line.replace("：", ":")
        if ":" not in line:
            continue
        tag, kws = line.split(":", 1)
        tag = " ".join(tag.split())[:40]
        kws = [k.strip() for k in re.split(r"[,，、;；]", kws) if k.strip()]
        if tag and kws:
            out.append((tag, kws))
    return out


def _rx(kw):
    flags = 0 if any(c.isupper() for c in kw) else re.I
    body = re.escape(kw)
    if re.search(r"[A-Za-z]", kw):
        body = r"(?<![A-Za-z])" + body + r"(?![A-Za-z])"
    return re.compile(body, flags)


_rx_cache, _tag_cache = {}, {}


def _compiled(text):
    h = hashlib.sha1((text or "").encode()).hexdigest()[:12]
    if h not in _rx_cache:
        _rx_cache[h] = [(tag, [_rx(k) for k in kws]) for tag, kws in parse(text)]
    return h, _rx_cache[h]


def tags_for(con, pid, stamp, title, filename, rules_text):
    """The rule tags of one indexed file (cached until the file is re-indexed or the rules change)."""
    if not rules_text:
        return []
    h, rules = _compiled(rules_text)
    key = (pid, stamp, h)
    if key in _tag_cache:
        return _tag_cache[key]
    head = f"{title or ''} {filename or ''}"
    body = " ".join(r[0] for r in con.execute(
        "SELECT text FROM chunks WHERE paper_id=? AND is_ref=0 AND page<=? ORDER BY page, ord", (pid, PAGES)))
    out = []
    for tag, rxs in rules:
        if any(r.search(head) for r in rxs) or sum(len(r.findall(body)) for r in rxs) >= BODY_HITS:
            out.append(tag)
    _tag_cache[key] = out
    return out

