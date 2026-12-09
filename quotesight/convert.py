"""Word and HTML reports to PDF, so they are indexed, read and highlighted like any PDF.

The PDF goes to <data_dir>/converted/<report folder name>/<path below that folder>.pdf; the original is only read.
A PDF is made again when the original changes.

  HTML        a Chromium browser (Chrome, Edge, Chromium) printing headless, without page header and footer
  Word        LibreOffice (any system) if installed; else pandoc to HTML, then the browser as above (.docx, .odt,
              .rtf); else Microsoft Word through PowerShell (Windows). On macOS, Word itself is not used: its sandbox
              keeps other programs out of the folder it writes to.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import config

HTML = (".html", ".htm")
WORD = (".docx", ".doc", ".rtf", ".odt")
EXTS = HTML + WORD


def target(src, root):
    """The PDF path for an original file below a report folder."""
    rel = Path(src).relative_to(root)
    tag = hashlib.sha1(str(Path(root)).encode()).hexdigest()[:6]
    return config.get().converted_dir / f"{Path(root).name}-{tag}" / rel.parent / (rel.name + ".pdf")


def fresh(src, pdf):
    """True when the PDF exists and is newer than the original."""
    try:
        return Path(pdf).stat().st_mtime >= Path(src).stat().st_mtime
    except OSError:
        return False


def _first(paths):
    return next((p for p in paths if p and Path(p).is_file()), None)


def chromium():
    if sys.platform == "darwin":
        return _first([f"/Applications/{a}.app/Contents/MacOS/{a}" for a in
                       ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser")])
    if sys.platform.startswith("win"):
        pf = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        return _first([str(Path(b) / s) for b in pf if b for s in
                       ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")])
    return next((shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")
                 if shutil.which(n)), None)


def soffice():
    return shutil.which("soffice") or shutil.which("libreoffice") or _first(
        ["/Applications/LibreOffice.app/Contents/MacOS/soffice", r"C:\Program Files\LibreOffice\program\soffice.exe"])


def word_app():
    return sys.platform.startswith("win")


def tools():
    """Which converters this computer has, for the settings panel and error messages."""
    return {"html": bool(chromium()), "word": bool(soffice() or (shutil.which("pandoc") and chromium()) or word_app())}


def _run(cmd, timeout=180):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "failed").strip().splitlines()[-1][:300])


def _html(src, dst):
    exe = chromium()
    if not exe:
        raise RuntimeError("HTML needs Chrome, Edge or Chromium to make a PDF")
    with tempfile.TemporaryDirectory() as prof:
        _run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--no-first-run",
              f"--user-data-dir={prof}", f"--print-to-pdf={dst}", Path(src).resolve().as_uri()])


def _word(src, dst):
    exe = soffice()
    if exe:
        with tempfile.TemporaryDirectory() as out:
            _run([exe, "--headless", "--convert-to", "pdf", "--outdir", out, str(src)])
            made = next(Path(out).glob("*.pdf"), None)
            if not made:
                raise RuntimeError("LibreOffice made no PDF")
            shutil.move(str(made), dst)
        return
    if shutil.which("pandoc") and chromium() and Path(src).suffix.lower() != ".doc":
        with tempfile.TemporaryDirectory() as out:
            page = Path(out) / "page.html"
            _run(["pandoc", str(src), "-s", "--embed-resources", "--metadata", f"title={Path(src).stem}",
                  "-c", str(_css(out)), "-o", str(page)])
            _html(page, dst)
        return
    if sys.platform.startswith("win"):
        s, d = str(src).replace("'", "''"), str(dst).replace("'", "''")
        _run(["powershell", "-NoProfile", "-Command",
              f"$w = New-Object -ComObject Word.Application; $w.Visible = $false; "
              f"$doc = $w.Documents.Open('{s}', $false, $true); $doc.SaveAs([ref]'{d}', [ref]17); "
              f"$doc.Close($false); $w.Quit()"], timeout=300)
        return
    raise RuntimeError("Word files need LibreOffice, or pandoc and Chrome, to make a PDF"
                       + (" (old .doc files need LibreOffice)" if Path(src).suffix.lower() == ".doc" else ""))


def _css(folder):
    p = Path(folder) / "page.css"
    p.write_text("body { max-width: none; margin: 0 1.5cm; font: 11pt/1.45 Georgia, serif; } "
                 "table { border-collapse: collapse; } td, th { border: 1px solid #999; padding: 2px 6px; } "
                 "img { max-width: 100%; } header#title-block-header { display: none; }", encoding="utf-8")
    return p


def to_pdf(src, dst):
    src, dst = Path(src), Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    part = dst.with_name(dst.name + ".part.pdf")
    part.unlink(missing_ok=True)
    (_html if src.suffix.lower() in HTML else _word)(src, part)
    if not part.is_file() or part.stat().st_size == 0:
        raise RuntimeError("no PDF was made")
    os.replace(part, dst)
    return dst
