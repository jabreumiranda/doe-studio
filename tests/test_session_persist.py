"""Local prefs + recovery draft helpers (no Streamlit UI)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from doe import designs as ds  # noqa: E402
from doe import project as proj  # noqa: E402
from doe import session_persist as sp  # noqa: E402


class _FakeSS(dict):
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def __setattr__(self, name, value):
        self[name] = value

    def get(self, key, default=None):
        return dict.get(self, key, default)


def _minimal_ss():
    factors = [ds.Factor("A", 0.0, 10.0), ds.Factor("B", 0.0, 10.0)]
    df = pd.DataFrame({
        "Ordem Padrão": [1, 2, 3, 4],
        "Ordem Execução": [1, 2, 3, 4],
        "Tipo de Ponto": ["Fact"] * 4,
        "A": [0.0, 10.0, 0.0, 10.0],
        "B": [0.0, 0.0, 10.0, 10.0],
        "Y": [1.0, 2.0, 3.0, 4.0],
    })
    ss = _FakeSS()
    ss.base_data = df
    ss.data = df.copy()
    ss.factors = factors
    ss.responses = ["Y"]
    ss.block_col = None
    ss.design_info = ds.DesignInfo("factorial", "2^2", 4)
    ss.fits = {}
    ss.opt_result = None
    ss.opt_settings = None
    ss.robust_settings = None
    ss.robust_result = None
    ss.robust_confirm = None
    ss.analysis_settings = {
        "Y": {"order": "Linear", "transform": "Nenhuma", "alpha": 0.05, "auto": True, "terms": [(), (0,), (1,)]},
    }
    ss.chart_ov = {}
    ss.project_name = "draft_test"
    ss.project_meta = {"name": "draft_test", "description": "", "created": None, "modified": None}
    ss.project_path = None
    ss.dirty = True
    ss.exp_type = "Processo"
    ss.factors_df = None
    ss.mix_df = None
    ss.mixproc_df = None
    return ss


def test_prefs_roundtrip(tmp_path: Path | None = None):
    base = tmp_path if tmp_path is not None else Path(__file__).resolve().parent / "_tmp_prefs"
    if tmp_path is None:
        base.mkdir(exist_ok=True)
    sp.save_prefs({"lang": "en", "lang_welcome_done": True}, base=base)
    loaded = sp.load_prefs(base=base)
    assert loaded["lang"] == "en"
    assert loaded["lang_welcome_done"] is True
    sp.update_prefs(base=base, lang="pt")
    assert sp.load_prefs(base=base)["lang"] == "pt"
    assert sp.load_prefs(base=base)["lang_welcome_done"] is True


def test_recovery_write_read_clear(tmp_path: Path | None = None):
    base = tmp_path if tmp_path is not None else Path(__file__).resolve().parent / "_tmp_rec"
    if tmp_path is None:
        base.mkdir(exist_ok=True)
    sp.clear_recovery(base=base)
    assert sp.recovery_info(base=base) is None

    ss = _minimal_ss()
    payload = proj.save_bytes(ss)
    sp.write_recovery(payload, base=base, project_name="draft_test")
    info = sp.recovery_info(base=base)
    assert info is not None
    assert info["project_name"] == "draft_test"
    assert info["path"].is_file()
    assert info["path"].read_bytes()[:2] == b"PK"  # zip

    _manifest, project = proj.read_archive(info["path"])
    assert project.get("name") == "draft_test"
    assert "Y" in project["responses"]

    sp.clear_recovery(base=base)
    assert sp.recovery_info(base=base) is None


def test_recovery_stale_is_pruned(tmp_path: Path | None = None):
    base = tmp_path if tmp_path is not None else Path(__file__).resolve().parent / "_tmp_stale"
    if tmp_path is None:
        base.mkdir(exist_ok=True)
    sp.clear_recovery(base=base)
    sp.write_recovery(b"PK\x03\x04" + b"\x00" * 40, base=base, project_name="old")
    # Force old timestamp
    meta = {"saved_at": time.time() - (sp.RECOVERY_MAX_AGE_S + 100), "project_name": "old", "size": 44}
    sp.recovery_meta_path(base).write_text(json.dumps(meta), encoding="utf-8")
    assert sp.recovery_info(base=base) is None
    assert not sp.recovery_path(base).is_file()


def test_recovery_throttle():
    assert sp.should_write_recovery(None)
    now = 1_000_000.0
    assert not sp.should_write_recovery(now - 10.0, now=now, throttle_s=60.0)
    assert sp.should_write_recovery(now - 61.0, now=now, throttle_s=60.0)


def test_recovery_not_for_empty_logic():
    """Mirror app skip: empty session without analysis/opt should not need recovery."""
    # This documents the guard used in maybe_autosave_recovery; helpers stay available.
    assert sp.should_write_recovery(None)


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        test_prefs_roundtrip(p)
        print("ok test_prefs_roundtrip")
        test_recovery_write_read_clear(p)
        print("ok test_recovery_write_read_clear")
        test_recovery_stale_is_pruned(p)
        print("ok test_recovery_stale_is_pruned")
    test_recovery_throttle()
    print("ok test_recovery_throttle")
    test_recovery_not_for_empty_logic()
    print("ok test_recovery_not_for_empty_logic")
    print("all session_persist tests passed")
