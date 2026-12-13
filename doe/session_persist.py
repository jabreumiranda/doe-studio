"""Local prefs + unsaved-work recovery outside Streamlit session_state.

Prefs survive session drops so the language welcome is not shown every reconnect.
Recovery snapshots use the same .doestudio ZIP bytes as a normal save, stored in a
dedicated app data folder — never overwriting the user's project file.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from .version import PROJECT_EXTENSION

APP_DIR_NAME = "DoEStudio"
PREFS_NAME = "prefs.json"
RECOVERY_NAME = f"recovery{PROJECT_EXTENSION}"
RECOVERY_META_NAME = "recovery_meta.json"

# Keep recovery for a week; older files are ignored (and can be discarded).
RECOVERY_MAX_AGE_S = 7 * 24 * 3600
# At most one recovery write per this many seconds while dirty.
RECOVERY_THROTTLE_S = 60.0


def app_data_dir(base: Path | None = None) -> Path:
    """Platform app-data folder for DoE Studio (overridable for tests via ``base``)."""
    if base is not None:
        d = Path(base) / APP_DIR_NAME
    elif os.name == "nt":
        root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        d = Path(root) / APP_DIR_NAME
    else:
        d = Path.home() / ".local" / "share" / APP_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def prefs_path(base: Path | None = None) -> Path:
    return app_data_dir(base) / PREFS_NAME


def recovery_path(base: Path | None = None) -> Path:
    return app_data_dir(base) / RECOVERY_NAME


def recovery_meta_path(base: Path | None = None) -> Path:
    return app_data_dir(base) / RECOVERY_META_NAME


def load_prefs(base: Path | None = None) -> dict:
    path = prefs_path(base)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_prefs(prefs: dict, base: Path | None = None) -> Path:
    path = prefs_path(base)
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: v for k, v in prefs.items() if v is not None}
    path.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def update_prefs(base: Path | None = None, **kwargs) -> dict:
    prefs = load_prefs(base)
    prefs.update(kwargs)
    save_prefs(prefs, base)
    return prefs


def write_recovery(data: bytes, *, base: Path | None = None, project_name: str = "") -> Path:
    """Write recovery .doestudio bytes + sidecar meta (mtime for age checks)."""
    path = recovery_path(base)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    meta = {
        "saved_at": time.time(),
        "project_name": project_name or "",
        "size": len(data),
    }
    recovery_meta_path(base).write_text(json.dumps(meta), encoding="utf-8")
    return path


def clear_recovery(base: Path | None = None) -> None:
    for p in (recovery_path(base), recovery_meta_path(base)):
        try:
            if p.is_file():
                p.unlink()
        except OSError:
            pass


def recovery_info(base: Path | None = None, *, max_age_s: float = RECOVERY_MAX_AGE_S) -> dict | None:
    """Return meta if a usable recovery file exists; else None (and prune stale files)."""
    path = recovery_path(base)
    if not path.is_file() or path.stat().st_size < 32:
        clear_recovery(base)
        return None
    meta: dict[str, Any] = {}
    mpath = recovery_meta_path(base)
    if mpath.is_file():
        try:
            meta = json.loads(mpath.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            meta = {}
    saved_at = float(meta.get("saved_at") or path.stat().st_mtime)
    age = time.time() - saved_at
    if age > max_age_s:
        clear_recovery(base)
        return None
    return {
        "path": path,
        "saved_at": saved_at,
        "age_s": age,
        "project_name": str(meta.get("project_name") or ""),
        "size": int(meta.get("size") or path.stat().st_size),
    }


def should_write_recovery(last_write_ts: float | None, *, now: float | None = None,
                          throttle_s: float = RECOVERY_THROTTLE_S) -> bool:
    t = time.time() if now is None else now
    if last_write_ts is None:
        return True
    return (t - float(last_write_ts)) >= throttle_s
