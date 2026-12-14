"""Native .doestudio project round-trips and error handling.

Run with:  .venv\\Scripts\\python.exe tests\\test_project.py
"""
from __future__ import annotations

import json
import sys
import zipfile
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import optimize as opt  # noqa: E402
from doe import project as proj  # noqa: E402
from doe.model import candidate_terms  # noqa: E402
from doe.version import PROJECT_EXTENSION, SCHEMA_VERSION, __version__  # noqa: E402


class Bag(dict):
    """Minimal session_state stand-in."""

    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __setattr__(self, key, value):
        self[key] = value


def _base_ss(**extra) -> Bag:
    ss = Bag(
        lang="pt", factors_df=None, mix_df=None, mixproc_df=None, factors=[], responses=[],
        block_col=None, design_info=None, base_data=None, data=None, analysis_settings={},
        opt_settings=None, opt_result=None, fits={}, chart_ov={}, dirty=False, project_path=None,
        project_name="", project_meta={"name": "", "description": "", "created": None, "modified": None},
        exp_type="Processo", factors_version=0, editor_version=0, sty_colorscale="Viridis",
    )
    ss.update(extra)
    return ss


def _process_design(partial=False, missing=False, analyzed=False):
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 1, 5),
               ds.Factor("K", kind=ds.CATEGORICAL, levels=["L0", "L1"])]
    df, info = ds.build_design("full2", factors, ["Y"], center_points=2, seed=3)
    X = an.coded_data(df, factors)
    rng = np.random.default_rng(0)
    y = 10 + 2 * X[:, 0] - X[:, 1] + 1.5 * (X[:, 2] == 1).astype(float) + rng.normal(0, 0.2, len(df))
    df = df.copy()
    df["Y"] = np.round(y, 4)
    if partial:
        df.loc[df.index[::2], "Y"] = np.nan
    if missing:
        df.loc[0, "Y"] = np.nan
        df.loc[1, "A"] = np.nan  # factor missing in one run — still stored
        df.loc[1, "Y"] = 11.0
    ss = _base_ss(factors=factors, responses=["Y"], design_info=info, base_data=df, data=df.copy(),
                  project_name="proc_test", exp_type="Processo")
    ss.project_meta = {"name": "proc_test", "description": "round-trip", "created": "2026-01-01T00:00:00+00:00",
                       "modified": "2026-01-01T00:00:00+00:00"}
    if analyzed and not partial:
        ok = df["Y"].notna() & df["A"].notna() & df["B"].notna()
        Xc = an.coded_data(df.loc[ok], factors)
        yy = df.loc[ok, "Y"].to_numpy(float)
        terms = candidate_terms(factors, "2fi")
        fit = an.fit_model(Xc, yy, terms, factors, "Y", "Nenhuma", 0.05)
        ss.analysis_settings = {"Y": {"order": "2fi", "transform": "Nenhuma", "alpha": 0.05, "auto": False,
                                      "terms": [tuple(t) for t in fit.terms]}}
        ss.fits = {"Y": (fit, "x")}
        # Optional transform case
        if analyzed == "log":
            ypos = np.clip(yy, 1e-3, None)
            tr_name = "ln(y)"
            fit = an.fit_model(Xc, ypos, terms[:3], factors, "Y", tr_name, 0.05)
            ss.data.loc[ok, "Y"] = ypos
            ss.base_data = ss.data.copy()
            ss.analysis_settings = {"Y": {"order": "2fi", "transform": tr_name, "alpha": 0.05, "auto": False,
                                          "terms": [tuple(t) for t in fit.terms]}}
            ss.fits = {"Y": (fit, "x")}
    return ss


def _roundtrip(ss: Bag) -> Bag:
    raw = proj.save_bytes(ss)
    assert raw[:2] == b"PK"
    _manifest, project = proj.read_archive(raw)
    out = _base_ss()
    notices = proj.apply_state(out, project, mark_clean=True)
    out["_notices"] = notices
    out["_raw"] = raw
    out["_project"] = project
    return out


def test_empty_planning_project_roundtrip():
    ss = _base_ss(project_name="vazio", exp_type="Mistura")
    ss.factors_df = pd.DataFrame({"Nome": ["T"], "Unidade": ["C"], "Tipo": ["Numérico"],
                                  "Mínimo (-1)": [0.0], "Máximo (+1)": [1.0], "Níveis (categóricos)": [""]})
    out = _roundtrip(ss)
    assert out.base_data is None and out.data is None and out.factors == []
    assert out.project_name == "vazio"
    assert out.exp_type == "Mistura"
    assert list(out.factors_df["Nome"]) == ["T"]


def test_generated_design_roundtrip():
    ss = _process_design()
    ss.data["Y"] = np.nan  # design only, no results
    ss.base_data = ss.data.copy()
    out = _roundtrip(ss)
    assert out.design_info.kind == ss.design_info.kind
    assert out.design_info.n_runs == ss.design_info.n_runs
    assert [f.name for f in out.factors] == [f.name for f in ss.factors]
    assert out.factors[2].levels == ["L0", "L1"]
    pd.testing.assert_frame_equal(out.data.reset_index(drop=True), ss.data.reset_index(drop=True),
                                  check_dtype=False)


def test_partial_results_roundtrip():
    ss = _process_design(partial=True)
    out = _roundtrip(ss)
    assert out.data["Y"].isna().sum() == ss.data["Y"].isna().sum()
    assert out.data["Y"].notna().sum() >= 1
    pd.testing.assert_series_equal(out.data["Y"], ss.data["Y"], check_names=False, check_dtype=False)


def test_save_prefers_edited_data_over_stale_base_data():
    """Edits live in ``data`` while ``base_data`` can lag; the file must keep the edits."""
    ss = _process_design(partial=True)
    ss.base_data = ss.data.copy()
    ss.base_data["Y"] = np.nan  # stale baseline (what the bug used to persist)
    ss.data = ss.data.copy()
    ss.data.loc[0, "Y"] = 123.456
    out = _roundtrip(ss)
    assert float(out.data.loc[0, "Y"]) == 123.456
    assert float(out.base_data.loc[0, "Y"]) == 123.456
    assert out.data["Y"].isna().sum() == ss.data["Y"].isna().sum()


def test_missing_values_roundtrip():
    ss = _process_design(missing=True)
    out = _roundtrip(ss)
    assert pd.isna(out.data.loc[0, "Y"])
    assert pd.isna(out.data.loc[1, "A"])
    assert np.isclose(float(out.data.loc[1, "Y"]), float(ss.data.loc[1, "Y"]))


def test_analyzed_project_refits_with_same_coefficients():
    ss = _process_design(analyzed=True)
    beta0 = ss.fits["Y"][0].beta.copy()
    out = _roundtrip(ss)
    assert "Y" in out.fits
    fit = out.fits["Y"][0]
    assert fit.transform == "Nenhuma"
    assert np.allclose(fit.beta, beta0, rtol=0, atol=1e-10)
    assert out.analysis_settings["Y"]["order"] == "2fi"
    assert out[f"order_Y_{False}"] == "2fi"


def test_transformed_model_roundtrip():
    ss = _process_design(analyzed="log")
    beta0 = ss.fits["Y"][0].beta.copy()
    out = _roundtrip(ss)
    assert out.analysis_settings["Y"]["transform"] in an.TRANSFORMS
    assert out.analysis_settings["Y"]["transform"] != "Nenhuma"
    assert np.allclose(out.fits["Y"][0].beta, beta0, rtol=0, atol=1e-9)


def test_save_as_creates_independent_copy(tmp_path: Path | None = None):
    tmp = Path(tmp_path) if tmp_path else Path(__file__).resolve().parents[1] / "dist"
    tmp.mkdir(exist_ok=True)
    ss = _process_design(analyzed=True)
    ss.project_name = "original"
    p1 = tmp / f"orig_rt{PROJECT_EXTENSION}"
    proj.save_to_path(ss, p1)
    ss2 = _base_ss()
    proj.apply_state(ss2, proj.load_from_path(p1)[1])
    ss2.project_name = "copia"
    ss2.project_meta["name"] = "copia"
    ss2.data.loc[ss2.data.index[0], "Y"] = 999.0
    p2 = tmp / f"copia_rt{PROJECT_EXTENSION}"
    proj.save_to_path(ss2, p2)
    _, a = proj.load_from_path(p1)
    _, b = proj.load_from_path(p2)
    assert a["name"] == "original" and b["name"] == "copia"
    ya = _frame_y(a)
    yb = _frame_y(b)
    assert not np.array_equal(ya, yb)
    # cleanup copies we wrote into dist/
    for p in (p1, p2):
        if p.name.endswith("_rt" + PROJECT_EXTENSION):
            p.unlink(missing_ok=True)


def _frame_y(project: dict) -> np.ndarray:
    df = proj._frame_from_json(project["data"])
    return pd.to_numeric(df["Y"], errors="coerce").to_numpy()


def test_malformed_and_corrupted_files():
    try:
        proj.read_archive(b"not-a-zip")
        assert False, "expected ProjectError"
    except proj.ProjectError as exc:
        assert "ZIP" in str(exc) or "Corrupted" in str(exc) or "corrupt" in str(exc).lower()
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("manifest.json", "{bad")
        z.writestr("project.json", "{}")
    try:
        proj.read_archive(buf.getvalue())
        assert False
    except proj.ProjectError:
        pass
    good = proj.build_archive(proj.empty_project_state())
    with zipfile.ZipFile(BytesIO(good)) as z:
        names = z.namelist()
    assert "manifest.json" in names and "project.json" in names


def test_unsupported_schema_version():
    project = proj.empty_project_state()
    raw = proj.build_archive(project, schema_version=SCHEMA_VERSION)
    # rewrite manifest with a future schema
    buf = BytesIO()
    with zipfile.ZipFile(BytesIO(raw)) as zin, zipfile.ZipFile(buf, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "manifest.json":
                man = json.loads(data)
                man["schema_version"] = SCHEMA_VERSION + 99
                data = json.dumps(man).encode()
            zout.writestr(info.filename, data)
    try:
        proj.read_archive(buf.getvalue())
        assert False
    except proj.ProjectError as exc:
        assert "schema" in str(exc).lower() or "version" in str(exc).lower()


def test_reopen_after_simulated_restart():
    """Save → discard session → load bytes again (as after closing the browser)."""
    ss = _process_design(analyzed=True)
    ss.chart_ov = {"pareto_Y": {"title": "Custom"}}
    raw = proj.save_bytes(ss)
    fresh = _base_ss()
    _manifest, project = proj.read_archive(raw)
    proj.apply_state(fresh, project)
    assert fresh.chart_ov["pareto_Y"]["title"] == "Custom"
    assert np.allclose(fresh.fits["Y"][0].beta, ss.fits["Y"][0].beta, atol=1e-10)
    assert fresh.dirty is False


def test_manifest_records_versions():
    ss = _process_design()
    raw = proj.save_bytes(ss)
    man, project = proj.read_archive(raw)
    assert man["format"] == "doestudio"
    assert man["schema_version"] == SCHEMA_VERSION
    assert man["app_version"] == __version__
    assert "numpy" in project["libraries"]


def test_planning_ui_and_results_roundtrip():
    """Design type, D-opt options, filled responses and analysis model survive save/open."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 1, 5), ds.Factor("C", 0, 1)]
    df, info = ds.build_design("bbd", factors, ["Y1", "Y2"], center_points=3, n_blocks=1, seed=1)
    rng = np.random.default_rng(2)
    X = an.coded_data(df, factors)
    df = df.copy()
    df["Y1"] = np.round(10 + X.sum(axis=1) + rng.normal(0, 0.1, len(df)), 4)
    df["Y2"] = np.round(5 - X[:, 0] + rng.normal(0, 0.1, len(df)), 4)
    terms = candidate_terms(factors, "quadratic")
    fit = an.fit_model(an.coded_data(df, factors), df["Y1"].to_numpy(float), terms[:6], factors, "Y1")
    ss = _base_ss(
        factors=factors, responses=["Y1", "Y2"], design_info=info, base_data=df, data=df.copy(),
        project_name="bbd_ui", exp_type="Processo",
        analysis_settings={"Y1": {"order": "quadratic", "transform": "Nenhuma", "alpha": 0.05,
                                  "auto": False, "terms": [tuple(t) for t in fit.terms]}},
        fits={"Y1": (fit, "x")},
    )
    ss.process_design_kind = "bbd"
    ss.dopt_lof = 7  # should round-trip even if unused for BBD
    ss.plan_responses_input = "Y1, Y2"
    ss[f"order_Y1_{False}"] = "quadratic"
    ss["terms_Y1"] = ["A", "B", "C"]
    out = _roundtrip(ss)
    assert out.process_design_kind == "bbd"
    assert out.design_info.kind == "bbd"
    assert out.dopt_lof == 7
    assert out.plan_responses_input == "Y1, Y2"
    assert list(out.responses) == ["Y1", "Y2"]
    pd.testing.assert_series_equal(out.data["Y1"], ss.data["Y1"], check_names=False, check_dtype=False)
    pd.testing.assert_series_equal(out.data["Y2"], ss.data["Y2"], check_names=False, check_dtype=False)
    assert out.analysis_settings["Y1"]["order"] == "quadratic"
    assert out.analysis_settings["Y1"]["auto"] is False
    assert [tuple(t) for t in out.analysis_settings["Y1"]["terms"]] == [tuple(t) for t in fit.terms]
    assert out[f"order_Y1_{False}"] == "quadratic"
    assert "Y1" in out.fits
    assert np.allclose(out.fits["Y1"][0].beta, fit.beta, atol=1e-10)
    # ui_state present in the archive
    assert "ui_state" in out["_project"]
    assert out["_project"]["ui_state"]["process_design_kind"] == "bbd"


def test_open_clears_then_restores_ui(monkeypatch=None):
    """Regression: clearing ephemeral widgets must not wipe values just restored from the file."""
    ss = _process_design(analyzed=True)
    ss.process_design_kind = "full2"
    ss.dopt_lof = 4
    raw = proj.save_bytes(ss)
    _manifest, project = proj.read_archive(raw)
    fresh = _base_ss()
    fresh.dopt_lof = 99  # stale value from a previous session
    # Simulate app.open_project_bytes order: clear then apply.
    for k in list(fresh.keys()):
        if str(k).startswith(("dopt_", "process_design", "order_", "terms_")):
            del fresh[k]
    proj.apply_state(fresh, project)
    assert fresh.process_design_kind == "full2"
    assert fresh.analysis_settings["Y"]["order"] == "2fi"
    assert "Y" in fresh.fits


def test_optimization_snapshot_roundtrip():
    ss = _process_design(analyzed=True)
    fit = ss.fits["Y"][0]
    goals = {"Y": opt.Goal("max", float(np.min(fit.y)), float(np.max(fit.y)))}
    lower, upper = -np.ones(3), np.ones(3)
    lower[2] = upper[2] = 0.0
    res, coded, report = opt.optimize_desirability_report({"Y": fit}, goals, lower, upper, seed=1)
    ss.opt_result = (res, coded, goals, lower, upper, report)
    ss.opt_settings = {"estimand": "median", "use_full_region": False, "goals": goals,
                       "lower": lower, "upper": upper, "cat_levels": {2: [0, 1]}, "goals_table": None}
    out = _roundtrip(ss)
    assert out.opt_result is not None
    r2, c2, g2, lo2, hi2, rep2 = out.opt_result
    assert np.allclose(c2, coded)
    assert np.allclose(r2["Desejabilidade"].to_numpy(float), res["Desejabilidade"].to_numpy(float))
    assert rep2.seed == report.seed


def test_goals_table_and_manual_candidate_roundtrip():
    ss = _process_design(analyzed=True)
    fit = ss.fits["Y"][0]
    goals = {"Y": opt.Goal("target", 2.0, 8.0, target=5.0, weight=1.5, importance=4.0)}
    goals_table = pd.DataFrame({
        "Resposta": ["Y"], "Objetivo": ["Alvo"], "Limite inferior": [2.0],
        "Limite superior": [8.0], "Alvo": [5.0], "Peso": [1.5], "Importância": [4],
    })
    lower, upper = -np.ones(3), np.ones(3)
    lower[2] = upper[2] = 0.0
    res, coded, report = opt.optimize_desirability_report(
        {"Y": fit}, {"Y": opt.Goal("max", float(np.min(fit.y)), float(np.max(fit.y)))},
        lower, upper, seed=2, n_solutions=3)
    ss.opt_result = (res, coded, goals, lower, upper, report)
    ss.opt_settings = {
        "estimand": "median", "use_full_region": False, "goals": goals,
        "lower": lower, "upper": upper, "cat_levels": {2: [0]}, "goals_table": goals_table,
    }
    man = opt.evaluate_manual_candidate(
        {"Y": fit}, goals, ss.factors,
        {"A": 5.0, "B": 3.0, "K": "L0"},
        reference_coded=coded[0],
    )
    ss.manual_candidate_eval = {
        "result": man,
        "actual_input": {"A": 5.0, "B": 3.0, "K": "L0"},
        "ref_idx": 0,
        "ref_coded": coded[0].copy(),
        "estimand": "median",
    }
    ss.manual_cand_ref_idx = 0
    ss.manual_cand_val_0 = 5.0
    ss.manual_cand_val_1 = 3.0
    ss.manual_cand_val_2 = "L0"

    out = _roundtrip(ss)
    assert out.opt_settings is not None
    assert out.opt_settings["goals"]["Y"].kind == "target"
    assert out.opt_settings["goals"]["Y"].importance == 4.0
    assert float(out.opt_settings["goals_table"]["Alvo"].iloc[0]) == 5.0
    assert out["_opt_goals_force_restore"] is True
    assert out.manual_candidate_eval is not None
    assert out.manual_candidate_eval["actual_input"]["A"] == 5.0
    assert out.manual_candidate_eval["actual_input"]["K"] == "L0"
    assert isinstance(out.manual_candidate_eval["result"], opt.ManualCandidateResult)
    assert out.manual_candidate_eval["result"].ok
    assert out["_manual_cand_force_inputs"] is True
    assert out["_manual_cand_restored_inputs"]["B"] == 3.0
    assert out.manual_cand_ref_idx == 0
    assert out["_project"]["manual_candidate"]["actual_input"]["A"] == 5.0


def test_data_editor_widget_state_is_not_restored():
    """Opening a project must not assign st.data_editor's read-only session key."""
    ss = _process_design(analyzed=True)
    ss.robust_n_levels = 11
    ss.robust_save_crit = False
    ss["robust_crit_ed_Y"] = {
        "edited_rows": {},
        "added_rows": [],
        "deleted_rows": [],
    }
    raw = proj.save_bytes(ss)
    _manifest, project = proj.read_archive(raw)
    assert "robust_crit_ed_Y" not in project["ui_state"]
    assert "robust_save_crit" not in project["ui_state"]
    assert project["ui_state"]["robust_n_levels"] == 11
    # Files saved before the filter still contain the key.
    project["ui_state"]["robust_crit_ed_Y"] = {
        "edited_rows": {"0": {"Ativo": True}},
        "added_rows": [],
        "deleted_rows": [],
    }
    project["ui_state"]["robust_save_crit"] = False
    fresh = _base_ss()
    proj.apply_state(fresh, project)
    assert "robust_crit_ed_Y" not in fresh
    assert "robust_save_crit" not in fresh
    assert fresh.robust_n_levels == 11


def test_robustness_settings_roundtrip():
    from doe.robustness import AcceptanceCriterion
    ss = _process_design(analyzed=True)
    ss.robust_settings = {
        "mode": "conservative",
        "n_levels": 9,
        "level": 0.95,
        "lower": -np.ones(3),
        "upper": np.ones(3),
        "criteria": [AcceptanceCriterion("Y", "min", low=1.5, active=True)],
        "criteria_table": None,
        "ref_coded": np.zeros(3),
    }
    out = _roundtrip(ss)
    assert out.robust_settings is not None
    assert out.robust_settings["mode"] == "conservative"
    assert out.robust_settings["n_levels"] == 9
    assert out.robust_settings["criteria"][0].low == 1.5
    assert np.allclose(out.robust_settings["ref_coded"], 0.0)


if __name__ == "__main__":
    import tempfile
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                if name == "test_save_as_creates_independent_copy":
                    with tempfile.TemporaryDirectory() as d:
                        fn(Path(d))
                else:
                    fn()
                print("ok", name)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                import traceback
                traceback.print_exc()
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
