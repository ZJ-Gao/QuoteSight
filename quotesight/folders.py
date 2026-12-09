"""Folders the board can change from its settings panel: the paper folders, the report folders and the index
folder. Choosing uses the system's own folder dialog, opened by this local server, because a web
page cannot learn the full path of a folder the user picks. Each change is written to config.toml."""
import shutil
import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException

from . import config

router = APIRouter(prefix="/api/folders")

# key -> (config section, config key, is a list, what it holds)
KEYS = {
    "papers_roots": ("library", "roots", True, "input"),
    "reports_roots": ("reports", "roots", True, "input"),
    "papers_data": ("index", "data_dir", False, "output"),
}


def _info(p):
    p = Path(p)
    return {"path": str(p), "exists": p.is_dir()}


@router.get("")
def get_folders():
    cfg = config.get()
    return {"papers_roots": [_info(r) for r in cfg.roots],
            "reports_roots": [_info(r) for r in cfg.report_roots],
            "papers_data": _info(cfg.resolve(cfg["index"]["data_dir"])),
            "config_file": str(cfg.path) if cfg.path else None}


def _check(path, kind):
    p = Path(str(path).strip().strip('"').strip("'")).expanduser()
    if not p.is_absolute():
        raise HTTPException(400, "use a full path, e.g. /Users/me/Papers")
    if kind == "input" and not p.is_dir():
        raise HTTPException(400, f"not a folder: {p}")
    if kind == "output" and not p.is_dir():
        if not p.parent.is_dir():
            raise HTTPException(400, f"the folder that should hold it does not exist: {p.parent}")
        p.mkdir()
    return str(p.resolve())


@router.post("")
def set_folder(body: dict):
    key = body.get("key")
    if key not in KEYS:
        raise HTTPException(400, "unknown folder")
    section, name, is_list, kind = KEYS[key]
    if is_list:
        vals = [_check(v, kind) for v in body.get("value") or []]
        value = list(dict.fromkeys(vals))
    else:
        value = _check(body.get("value") or "", kind)
    config.set_value(section, name, value)
    if key == "papers_data":
        from . import core
        core._vec_cache.clear()
    return get_folders()


def _pick(prompt, start):
    if sys.platform == "darwin":
        loc = f' default location (POSIX file "{start}")' if start and Path(start).is_dir() and '"' not in start else ""
        script = (f'tell application (path to frontmost application as text) to '
                  f'POSIX path of (choose folder with prompt "{prompt}"{loc})')
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=600)
        return r.stdout.strip().rstrip("/") or None if r.returncode == 0 else None
    if sys.platform.startswith("win"):
        ps = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
              "Add-Type -AssemblyName System.Windows.Forms; $f = New-Object System.Windows.Forms.FolderBrowserDialog; "
              f"$f.Description = '{prompt}'; $f.SelectedPath = '{start or ''}'; "
              "if ($f.ShowDialog() -eq 'OK') { $f.SelectedPath }")
        r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600)
        return r.stdout.strip() or None
    if shutil.which("zenity"):
        r = subprocess.run(["zenity", "--file-selection", "--directory", f"--title={prompt}"]
                           + ([f"--filename={start}/"] if start else []), capture_output=True, text=True, timeout=600)
        return r.stdout.strip() or None
    raise HTTPException(501, "no folder dialog on this system; paste the path instead")


@router.post("/pick")
def pick(body: dict):
    prompt = "".join(c for c in str(body.get("prompt") or "Choose a folder") if c not in "\"'\\")[:80]
    start = str(body.get("start") or "")
    start = start if start and "'" not in start else ""
    return {"path": _pick(prompt, start)}
