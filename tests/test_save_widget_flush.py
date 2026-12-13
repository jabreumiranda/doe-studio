"""Save must prefer live Streamlit widget keys over stale mirror DataFrames."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from doe import designs as ds  # noqa: E402
from doe import optimize as opt  # noqa: E402
from doe import project as proj  # noqa: E402


class Bag(dict):
    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __setattr__(self, key, value):
        self[key] = value


def _pull_live_editor_frames(ss: Bag) -> None:
    """Mirror of app._pull_live_editor_frames (kept local to avoid importing Streamlit app)."""
    ver = ss.get("editor_version", 0)
    dek = f"data_editor_{ver}"
    if dek in ss and isinstance(ss[dek], pd.DataFrame):
        ss.data = ss[dek]
        ss.base_data = ss[dek].copy()
    goals_sig = ss.get("_opt_goals_sig")
    if goals_sig is not None:
        gk = f"goals_ed_{goals_sig}"
        if gk in ss and isinstance(ss[gk], pd.DataFrame):
            ss["_opt_goals_df"] = ss[gk]
    rob_sig = ss.get("_robust_crit_sig")
    if rob_sig is not None:
        rk = f"robust_crit_ed_{rob_sig}"
        if rk in ss and isinstance(ss[rk], pd.DataFrame):
            ss["_robust_crit_df"] = ss[rk]


def _flush_goals(ss: Bag) -> None:
    gdf = ss["_opt_goals_df"]
    goals = {}
    for _, r in gdf.iterrows():
        goals[str(r["Resposta"])] = opt.Goal(
            opt.GOALS.get(str(r["Objetivo"]), "max"),
            float(r["Limite inferior"]),
            float(r["Limite superior"]),
            float(r["Alvo"]) if pd.notna(r.get("Alvo")) else None,
            float(r["Peso"]),
            float(r["Importância"]),
        )
    os_ = dict(ss.opt_settings)
    os_["goals"] = goals
    os_["goals_table"] = gdf.copy()
    ss.opt_settings = os_


def test_widget_keys_win_over_stale_mirrors_on_save():
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df = pd.DataFrame({
        "Ordem Padrão": [1, 2], "Ordem Execução": [1, 2], "Tipo de Ponto": ["Fact", "Fact"],
        "A": [0.0, 10.0], "B": [0.0, 10.0], "Y": [1.0, 2.0],
    })
    ss = Bag(
        lang="pt", factors=factors, responses=["Y"],
        design_info=ds.DesignInfo("f", "2", 2),
        base_data=df.copy(), data=df.copy(),
        analysis_settings={"Y": {"order": "Linear", "transform": "Nenhuma", "alpha": 0.05,
                                 "auto": True, "terms": [(), (0,), (1,)]}},
        opt_settings={
            "goals": {"Y": opt.Goal("max", 0, 5, None, 1, 3)},
            "goals_table": None, "estimand": "median", "use_full_region": False,
            "lower": np.array([-1.0, -1.0]), "upper": np.array([1.0, 1.0]), "cat_levels": {},
        },
        opt_result=None, robust_settings=None, fits={}, chart_ov={}, dirty=True,
        project_path=None, project_name="probe",
        project_meta={"name": "probe", "description": "", "created": None, "modified": None},
        exp_type="Processo", factors_df=None, mix_df=None, mixproc_df=None,
        editor_version=0, factors_version=0, _opt_goals_sig="Y",
    )
    # Stale mirrors still show old Maximizar / Y=1
    ss["_opt_goals_df"] = pd.DataFrame({
        "Resposta": ["Y"], "Objetivo": ["Maximizar"], "Limite inferior": [0.0],
        "Limite superior": [5.0], "Alvo": [2.5], "Peso": [1.0], "Importância": [3],
    })
    # Live widgets already hold the pending edits (Streamlit applies these at rerun start)
    ss["goals_ed_Y"] = pd.DataFrame({
        "Resposta": ["Y"], "Objetivo": ["Alvo"], "Limite inferior": [2.0],
        "Limite superior": [8.0], "Alvo": [5.0], "Peso": [1.5], "Importância": [4],
    })
    edited = df.copy()
    edited.loc[0, "Y"] = 99.0
    ss["data_editor_0"] = edited

    _pull_live_editor_frames(ss)
    _flush_goals(ss)
    raw = proj.save_bytes(ss)
    _, project = proj.read_archive(raw)
    assert project["optimization"]["goals"]["Y"]["kind"] == "target"
    assert project["optimization"]["goals"]["Y"]["importance"] == 4.0
    assert project["optimization"]["goals"]["Y"]["low"] == 2.0

    out = Bag(
        lang="pt", factors_df=None, mix_df=None, mixproc_df=None, factors=[], responses=[],
        block_col=None, design_info=None, base_data=None, data=None, analysis_settings={},
        opt_settings=None, opt_result=None, fits={}, chart_ov={}, dirty=False,
        project_path=None, project_name="", project_meta={}, exp_type="Processo",
        factors_version=0, editor_version=0,
    )
    proj.apply_state(out, project, mark_clean=True)
    assert out.opt_settings["goals"]["Y"].kind == "target"
    assert float(out.data["Y"].iloc[0]) == 99.0


if __name__ == "__main__":
    test_widget_keys_win_over_stale_mirrors_on_save()
    print("ok test_widget_keys_win_over_stale_mirrors_on_save")
