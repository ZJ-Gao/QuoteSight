"""Write a close read as a Markdown note next to its PDF, for Obsidian or any Markdown notebook. No LLM call.

The note is "<pdf name>.md" in the PDF's folder, with YAML front matter (Date, Importance, To_be_Read, Kindle,
Title, Tags, Journal, Year) and the sections of the close-read introduction in board order. A note that already
exists is never touched: the user may have written in it. Figures framed on the board are cropped out of the PDF
as PNG files next to the note (needs poppler's pdftoppm and pdfinfo; without them the figures are left out).
"""
import datetime
import re
import shutil
import subprocess
from pathlib import Path

from . import closeread, config, core, docnotes

FIELDS = ("Date", "Importance", "To_be_Read", "Kindle", "Title", "Tags", "Journal", "Year")


def _q(s):
    """A YAML scalar in double quotes (titles and journals often hold a colon)."""
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _tag(s):
    return re.sub(r"[\s/]+", "-", str(s).strip()).strip("-")


def _meta(pdf):
    r = core.connect().execute(
        "SELECT COALESCE(m.title, p.title) AS title, COALESCE(m.journal, p.journal) AS journal, "
        "COALESCE(m.year, p.year) AS year FROM papers p LEFT JOIN meta m ON m.path=p.path WHERE p.path=?",
        (pdf,)).fetchone()
    return dict(r) if r else {}


def _crop(pdf, fig, out, dpi=200):
    """Cut a figure (page and a box in page fractions) out of the PDF as a PNG. Returns True when written."""
    if not (shutil.which("pdftoppm") and shutil.which("pdfinfo")):
        return False
    pg = int(fig["page"])
    info = subprocess.run(["pdfinfo", "-f", str(pg), "-l", str(pg), pdf], capture_output=True, text=True).stdout
    m = re.search(rf"Page\s+{pg} size:\s*([\d.]+) x ([\d.]+)", info)
    if not m:
        return False
    w, h = (float(x) * dpi / 72 for x in m.groups())
    x0, y0, x1, y1 = fig["box"]
    r = subprocess.run(["pdftoppm", "-png", "-singlefile", "-r", str(dpi), "-f", str(pg), "-l", str(pg),
                        "-x", str(int(x0 * w)), "-y", str(int(y0 * h)), "-W", str(int((x1 - x0) * w)),
                        "-H", str(int((y1 - y0) * h)), pdf, str(out.with_suffix(""))], capture_output=True)
    return r.returncode == 0 and out.is_file()


def figures(pdf, write=True):
    """The figures framed on the board as (png path, page, note); crops each one unless the PNG already exists."""
    res = []
    for f in (docnotes.get(pdf) or {}).get("figures") or []:
        png = Path(pdf).with_name(f"{Path(pdf).stem}-fig-{f['id']}.png")
        if png.exists() or (write and _crop(pdf, f, png)) or not write:
            res.append((png, f["page"], f.get("note") or ""))
    return res


def cover(pdf, write=True):
    """The cover crop shown on the close-read card, as a PNG next to the note, or None."""
    c = (docnotes.get(pdf) or {}).get("cover")
    if not c:
        return None
    png = Path(pdf).with_name(f"{Path(pdf).stem}-cover.png")
    return png if png.exists() or not write or _crop(pdf, c, png) else None


def render(pdf, d, figs=(), cov=None):
    S, name = d.get("summary") or {}, Path(pdf).name
    H = {h["id"]: h for h in d.get("highlights", [])}
    pages = lambda ids: list(dict.fromkeys(H[i]["page"] for i in ids or [] if i in H))
    refs = lambda ids: " ".join(f"[[{name}#page={p}|p.{p}]]" for p in pages(ids))
    line = lambda text, ids: (text + (" " + refs(ids) if refs(ids) else "")).strip()
    m = _meta(pdf)
    tags = (docnotes.get(pdf) or {}).get("tags") or S.get("tags") or []
    date = datetime.date.fromtimestamp(d.get("created") or 0).isoformat() if d.get("created") else ""

    y = ["---", f"Date: {date}", "Importance:", "To_be_Read:", "Kindle:",
         f"Title: {_q(m.get('title') or d.get('title') or Path(pdf).stem)}", "Tags:"]
    y += [f"  - {_tag(t)}" for t in tags if _tag(t)]
    y += [f"Journal: {_q(m['journal'])}" if m.get("journal") else "Journal:",
          f"Year: {_q(m['year'])}" if m.get("year") else "Year:", "---", f"[[{name}]]", ""]
    if cov:
        y += [f"![[{cov.name}]]", ""]

    out = []
    sec = lambda title, body: out.extend([f"## {title}", "", body.rstrip(), ""]) if body.strip() else None
    sec("Summary", S.get("gist") or S.get("overview") or "")
    sec("Question", S.get("question") or "")
    sec("Data", "\n".join(f"- {x}" for x in S.get("data") or []))
    sec("Methods", "\n".join(f"- {x}" for x in S.get("methods") or []))
    if S.get("approach") and not (S.get("data") or S.get("methods")):
        sec("Data and Methods", S["approach"])
    sec("Main Findings", "\n".join(f"{i}. {line(f['text'], f.get('highlight_ids'))}"
                                   for i, f in enumerate(S.get("findings") or [], 1)))
    sec("How It Builds Its Case", "\n\n".join(f"{i}. **{f['heading']}**  \n   {line(f['text'], f.get('highlight_ids'))}"
                                              for i, f in enumerate(S.get("flow") or [], 1)))
    sec("Takeaways", "\n".join(f"{i}. {x}" for i, x in enumerate(S.get("takeaways") or [], 1)))
    sec("Questions to Check", "\n".join(f"- {x}" for x in S.get("questions") or []))
    sec("Figures", "\n\n".join(f"![[{png.name}]]\n[[{name}#page={pg}|p.{pg}]]" + (f" {note}" if note else "")
                                for png, pg, note in figs))
    sec("My Notes", (docnotes.get(pdf) or {}).get("note") or "")
    return "\n".join(y + out).rstrip() + "\n"


def export(paths=None, dry=False, log=print):
    """Write notes for these PDFs (default: every close-read paper in the library). Returns counts."""
    roots = [str(r) for r in config.get().roots]
    if paths:
        todo = [str(Path(p).expanduser().resolve()) for p in paths]
    else:
        todo = [r["path"] for r in core.connect().execute("SELECT path FROM papers WHERE kind='paper' ORDER BY path")
                if any(r["path"].startswith(x) for x in roots)]
    n = {"written": 0, "exists": 0, "no_close_read": 0}
    for pdf in todo:
        d = closeread.load(pdf)
        if not d:
            n["no_close_read"] += 1
            continue
        note = Path(pdf).with_suffix(".md")
        if note.exists():
            n["exists"] += 1
            continue
        if not dry:
            note.write_text(render(pdf, d, figures(pdf), cover(pdf)), encoding="utf-8")
        n["written"] += 1
        log(("would write " if dry else "wrote ") + str(note))
    return n
