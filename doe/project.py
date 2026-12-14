"""Native DoE Studio project files (.doestudio).

Format: a ZIP archive whose members are UTF-8 JSON (no pickle). Schema version is in
manifest.json; project.json holds the experiment state. Derived fits are recomputed from
saved data and analysis settings when the project is opened.
"""
from __future__ import annotations

import json
import zipfile
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import analysis as an
from .designs import NUMERIC, DesignInfo, Factor, is_mixture
from .optimize import Goal, ManualCandidateResult, SearchReport
from .version import PROJECT_EXTENSION, SCHEMA_VERSION, __version__

MANIFEST_NAME = "manifest.json"
PROJECT_NAME = "project.json"


class ProjectError(ValueError):
    """Invalid, corrupted or unsupported project file."""


# --------------------------------------------------------------------------- #
# Encoding helpers (JSON-safe, preserve NaN / ordering / dtypes)
# --------------------------------------------------------------------------- #
def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _frame_to_json(df: pd.DataFrame | None) -> dict | None:
    if df is None:
        return None
    out = df.copy()
    # Keep column order; represent missing as null; datetimes as ISO strings.
    records = json.loads(out.to_json(orient="split", date_format="iso", default_handler=str))
    records["dtypes"] = {c: str(out[c].dtype) for c in out.columns}
    return records


def _frame_from_json(payload: dict | None) -> pd.DataFrame | None:
    if payload is None:
        return None
    cols = list(payload["columns"])
    rows = []
    for row in payload["data"]:
        rows.append([None if (isinstance(v, float) and not np.isfinite(v)) else v for v in row])
    df = pd.DataFrame(rows, columns=cols)
    for c, dt in (payload.get("dtypes") or {}).items():
        if c not in df.columns:
            continue
        if dt.startswith(("float", "Float")):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        elif dt.startswith(("int", "Int", "uint")):
            num = pd.to_numeric(df[c], errors="coerce")
            df[c] = num.astype("Int64") if num.isna().any() else num.astype(np.int64)
        else:
            df[c] = df[c].astype(object)
    return df.reset_index(drop=True)


def _factor_to_json(f: Factor) -> dict:
    return {"name": f.name, "low": float(f.low), "high": float(f.high), "unit": f.unit,
            "kind": f.kind, "levels": list(f.levels), "mix_scale": float(f.mix_scale)}


def _factor_from_json(d: dict) -> Factor:
    return Factor(name=d["name"], low=float(d.get("low", -1)), high=float(d.get("high", 1)),
                  unit=d.get("unit", ""), kind=d.get("kind", NUMERIC),
                  levels=list(d.get("levels") or []), mix_scale=float(d.get("mix_scale", 1.0)))


def _info_to_json(info: DesignInfo | None) -> dict | None:
    if info is None:
        return None
    return {"kind": info.kind, "name": info.name, "n_runs": int(info.n_runs),
            "notes": list(info.notes), "alias": list(info.alias)}


def _info_from_json(d: dict | None) -> DesignInfo | None:
    if d is None:
        return None
    return DesignInfo(kind=d["kind"], name=d["name"], n_runs=int(d["n_runs"]),
                      notes=list(d.get("notes") or []), alias=list(d.get("alias") or []))


def _goal_to_json(g: Goal) -> dict:
    return {"kind": g.kind, "low": float(g.low), "high": float(g.high),
            "target": None if g.target is None else float(g.target),
            "weight": float(g.weight), "importance": float(g.importance)}


def _goal_from_json(d: dict) -> Goal:
    return Goal(kind=d["kind"], low=float(d["low"]), high=float(d["high"]),
                target=None if d.get("target") is None else float(d["target"]),
                weight=float(d.get("weight", 1)), importance=float(d.get("importance", 1)))


def _report_to_json(r: SearchReport) -> dict:
    return asdict(r)


def _report_from_json(d: dict) -> SearchReport:
    return SearchReport(**{k: d[k] for k in SearchReport.__dataclass_fields__ if k in d})


def _ndarray_to_json(a: np.ndarray | None) -> list | None:
    if a is None:
        return None
    return np.asarray(a, float).tolist()


def _manual_result_to_json(r: ManualCandidateResult | None) -> dict | None:
    if r is None:
        return None
    return {
        "ok": bool(r.ok),
        "message": str(r.message or ""),
        "coded": _ndarray_to_json(r.coded),
        "actual": dict(r.actual or {}),
        "predictions": {str(k): float(v) for k, v in (r.predictions or {}).items()},
        "individual_d": {str(k): float(v) for k, v in (r.individual_d or {}).items()},
        "D": float(r.D),
        "feasible": bool(r.feasible),
        "acceptance": {str(k): str(v) for k, v in (r.acceptance or {}).items()},
        "acceptance_ok": None if r.acceptance_ok is None else bool(r.acceptance_ok),
        "reliability": {str(k): str(v) for k, v in (r.reliability or {}).items()},
        "reliability_notes": {str(k): list(v) for k, v in (r.reliability_notes or {}).items()},
        "gradient_notes": list(r.gradient_notes or []),
        "snapped_to_reference": bool(r.snapped_to_reference),
        "zero_d_responses": list(r.zero_d_responses or []),
    }


def _manual_result_from_json(d: dict | None) -> ManualCandidateResult | None:
    if not d:
        return None
    coded = d.get("coded")
    return ManualCandidateResult(
        ok=bool(d.get("ok", False)),
        message=str(d.get("message") or ""),
        coded=None if coded is None else np.asarray(coded, float),
        actual=dict(d.get("actual") or {}),
        predictions={str(k): float(v) for k, v in (d.get("predictions") or {}).items()},
        individual_d={str(k): float(v) for k, v in (d.get("individual_d") or {}).items()},
        D=float(d.get("D", 0.0)),
        feasible=bool(d.get("feasible", False)),
        acceptance={str(k): str(v) for k, v in (d.get("acceptance") or {}).items()},
        acceptance_ok=(None if d.get("acceptance_ok") is None else bool(d.get("acceptance_ok"))),
        reliability={str(k): str(v) for k, v in (d.get("reliability") or {}).items()},
        reliability_notes={str(k): list(v) for k, v in (d.get("reliability_notes") or {}).items()},
        gradient_notes=list(d.get("gradient_notes") or []),
        snapped_to_reference=bool(d.get("snapped_to_reference", False)),
        zero_d_responses=list(d.get("zero_d_responses") or []),
    )


def _manual_candidate_to_json(payload: dict | None) -> dict | None:
    if not payload:
        return None
    return {
        "actual_input": dict(payload.get("actual_input") or {}),
        "ref_idx": int(payload.get("ref_idx", 0)),
        "ref_coded": _ndarray_to_json(payload.get("ref_coded")),
        "estimand": str(payload.get("estimand") or "median"),
        "result": _manual_result_to_json(payload.get("result")),
    }


def _manual_candidate_from_json(d: dict | None) -> dict | None:
    if not d:
        return None
    return {
        "actual_input": dict(d.get("actual_input") or {}),
        "ref_idx": int(d.get("ref_idx", 0)),
        "ref_coded": None if d.get("ref_coded") is None else np.asarray(d["ref_coded"], float),
        "estimand": str(d.get("estimand") or "median"),
        "result": _manual_result_from_json(d.get("result")),
    }


def library_fingerprint() -> dict[str, str]:
    out = {"doe_studio": __version__}
    for name in ("numpy", "pandas", "scipy", "matplotlib", "plotly", "streamlit", "openpyxl"):
        try:
            import importlib.metadata as md
            out[name] = md.version(name)
        except Exception:  # noqa: BLE001
            out[name] = "unknown"
    return out


# --------------------------------------------------------------------------- #
# Snapshot / restore of session-facing state (plain dict, no Streamlit)
# --------------------------------------------------------------------------- #
# Planning / analysis widget keys persisted so reopening restores the same UI choices.
_PLANNING_KEY_PREFIXES = (
    "plan_", "dopt_", "ccd_", "cp_", "reps_", "blocks_", "rep_blk_", "frac_p_", "lev_",
    "mix_", "aug_", "process_design", "mixture_design", "opt_cat_", "opt_estimand",
    "opt_use_full_region", "order_", "tr_", "alpha_", "auto_", "terms_",
    "robust_", "manual_cand_",
)
_PLANNING_EXACT_KEYS = frozenset({
    "process_design_kind", "mixture_design_kind", "exp_type", "analysis_response",
})
# Buttons, download buttons and previews are read-only in Streamlit session_state.
# Restoring them on open raises StreamlitValueAssignmentNotAllowedError.
_UI_STATE_SKIP_KEYS = frozenset({
    "aug_go", "aug_add", "aug_preview",
    "robust_save_crit", "robust_go_space", "robust_go_bound",
    "robust_conf_csv", "robust_conf_xlsx", "robust_rep_md", "robust_rep_xlsx",
})
_UI_STATE_SKIP_SUFFIXES = ("_go", "_reset", "_add_row", "_rm_row")


def _is_data_editor_widget_state(value: Any) -> bool:
    """True for the session value of ``st.data_editor``.

    That key is read-only. Writing it back on open raises
    ``StreamlitValueAssignmentNotAllowedError`` and stops the script after the
    data table (the red box on tab 2). The edited table is stored separately
    (criteria, goals, the data matrix).
    """
    return isinstance(value, dict) and set(value) == {"edited_rows", "added_rows", "deleted_rows"}


def _is_persistable_ui_key(sk: str) -> bool:
    if sk in _UI_STATE_SKIP_KEYS or any(sk.endswith(suf) for suf in _UI_STATE_SKIP_SUFFIXES):
        return False
    return sk in _PLANNING_EXACT_KEYS or any(sk.startswith(p) for p in _PLANNING_KEY_PREFIXES)


def _jsonable(value: Any) -> bool:
    if value is None or isinstance(value, (bool, int, float, str)):
        return True
    if isinstance(value, (list, tuple)):
        return all(_jsonable(v) for v in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and _jsonable(v) for k, v in value.items())
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        return True
    return False


def _to_jsonable(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        x = float(value)
        return None if not np.isfinite(x) else x
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, tuple):
        return [_to_jsonable(v) for v in value]
    if isinstance(value, list):
        return [_to_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _to_jsonable(v) for k, v in value.items()}
    return value


def snapshot_ui_state(ss: Any) -> dict:
    """Serializable planning / analysis widget values (design type, D-opt counts, model, …)."""
    out = {}
    for k, v in ss.items():
        sk = str(k)
        if _is_persistable_ui_key(sk) and _jsonable(v) and not _is_data_editor_widget_state(v):
            out[sk] = _to_jsonable(v)
    return out


def snapshot_state(ss: Any) -> dict:
    """Build a JSON-serializable project dict from a Streamlit session_state-like mapping."""
    analysis = {}
    for resp, cfg in (ss.get("analysis_settings") or {}).items():
        analysis[resp] = {
            "order": cfg["order"], "transform": cfg["transform"], "alpha": float(cfg["alpha"]),
            "auto": bool(cfg["auto"]),
            "terms": [list(t) for t in cfg["terms"]],
        }

    opt_snap = None
    if ss.get("opt_settings"):
        os_ = ss["opt_settings"]
        opt_snap = {
            "estimand": os_.get("estimand", "median"),
            "use_full_region": bool(os_.get("use_full_region", False)),
            "goals": {k: _goal_to_json(v) for k, v in (os_.get("goals") or {}).items()},
            "lower": _ndarray_to_json(os_.get("lower")),
            "upper": _ndarray_to_json(os_.get("upper")),
            "cat_levels": {str(k): list(v) for k, v in (os_.get("cat_levels") or {}).items()},
            "goals_table": _frame_to_json(os_.get("goals_table")),
        }
    opt_result = None
    if ss.get("opt_result") is not None and len(ss["opt_result"]) == 6:
        res, coded, goals, lower, upper, report = ss["opt_result"]
        opt_result = {
            "table": _frame_to_json(res),
            "coded": _ndarray_to_json(coded),
            "goals": {k: _goal_to_json(v) for k, v in goals.items()},
            "lower": _ndarray_to_json(lower),
            "upper": _ndarray_to_json(upper),
            "report": _report_to_json(report),
        }

    robust_snap = None
    if ss.get("robust_settings"):
        rs = ss["robust_settings"]
        robust_snap = {
            "mode": rs.get("mode", "mean"),
            "n_levels": int(rs.get("n_levels", 11)),
            "level": float(rs.get("level", 0.95)),
            "lower": _ndarray_to_json(rs.get("lower")),
            "upper": _ndarray_to_json(rs.get("upper")),
            "criteria": [c if isinstance(c, dict) else c.to_dict()
                         for c in (rs.get("criteria") or [])],
            "criteria_table": _frame_to_json(rs.get("criteria_table")),
            "ref_coded": _ndarray_to_json(rs.get("ref_coded")),
        }

    manual_snap = _manual_candidate_to_json(ss.get("manual_candidate_eval"))

    style = {k[4:]: ss[k] for k in ss if str(k).startswith("sty_") and k[4:] in _style_keys()}
    meta = ss.get("project_meta") or {}
    data_payload = _frame_to_json(ss.get("data") if ss.get("data") is not None else ss.get("base_data"))
    return {
        "name": (ss.get("project_name") or meta.get("name") or ""),
        "description": meta.get("description") or "",
        "created": meta.get("created") or _now(),
        "modified": _now(),
        "lang": ss.get("lang", "pt"),
        "experiment_type": ss.get("exp_type"),
        "factors_df": _frame_to_json(ss.get("factors_df")),
        "mix_df": _frame_to_json(ss.get("mix_df")),
        "mixproc_df": _frame_to_json(ss.get("mixproc_df")),
        "factors": [_factor_to_json(f) for f in (ss.get("factors") or [])],
        "responses": list(ss.get("responses") or []),
        "block_col": ss.get("block_col"),
        "design_info": _info_to_json(ss.get("design_info")),
        "base_data": data_payload,
        "data": data_payload,
        "analysis": analysis,
        "optimization": opt_snap,
        "optimization_result": opt_result,
        "robustness": robust_snap,
        "manual_candidate": manual_snap,
        "ui_state": snapshot_ui_state(ss),
        "style": style,
        "chart_ov": ss.get("chart_ov") or {},
        "libraries": library_fingerprint(),
    }


def _style_keys() -> set[str]:
    from . import style as sty
    return set(sty.DEFAULT_STYLE)


def empty_project_state() -> dict:
    """Minimal planning-stage project (no design yet)."""
    return {
        "name": "", "description": "", "created": _now(), "modified": _now(),
        "lang": "pt", "experiment_type": None,
        "factors_df": None, "mix_df": None, "mixproc_df": None,
        "factors": [], "responses": [], "block_col": None, "design_info": None,
        "base_data": None, "data": None, "analysis": {}, "optimization": None,
        "optimization_result": None, "robustness": None, "manual_candidate": None,
        "ui_state": {}, "style": {}, "chart_ov": {},
        "libraries": library_fingerprint(),
    }


def apply_state(ss: Any, project: dict, *, mark_clean: bool = True) -> list[str]:
    """Write a decoded project into session_state. Returns reproducibility notices."""
    notices = []
    saved_libs = project.get("libraries") or {}
    current = library_fingerprint()
    diffs = [f"{k}: saved {saved_libs[k]}, now {current.get(k)}"
             for k in saved_libs if k in current and saved_libs[k] != current[k]]
    if diffs:
        notices.append("library versions differ: " + "; ".join(diffs))

    ss["project_meta"] = {
        "name": project.get("name") or "",
        "description": project.get("description") or "",
        "created": project.get("created") or _now(),
        "modified": project.get("modified") or _now(),
    }
    ss["project_name"] = ss["project_meta"]["name"]
    # Widget-bound keys: caller must invoke apply_state before those widgets are created
    # (see app.consume_pending_open). Writing them after instantiation raises Streamlit errors.
    if project.get("lang") in ("pt", "en"):
        ss["lang"] = project["lang"]
    et = project.get("experiment_type")
    if et in ("process", "Processo", "Processo (fatores independentes)"):
        ss["exp_type"] = "Processo"
    elif et in ("mixture", "Mistura", "Mistura (componentes somam um total fixo)"):
        ss["exp_type"] = "Mistura"
    elif et is not None:
        ss["exp_type"] = et
    ss["proj_name_input"] = ss["project_name"] or ""
    ss["proj_desc_input"] = ss["project_meta"].get("description") or ""

    for key in ("factors_df", "mix_df", "mixproc_df", "base_data", "data"):
        if project.get(key) is not None:
            ss[key] = _frame_from_json(project[key])
        elif key in ("base_data", "data"):
            ss[key] = None
    # Keep base_data and data identical after load (edits were snapshotted from data).
    if ss.get("data") is not None:
        ss["base_data"] = ss["data"].copy()
    elif ss.get("base_data") is not None:
        ss["data"] = ss["base_data"].copy()

    ss["factors"] = [_factor_from_json(f) for f in (project.get("factors") or [])]
    ss["responses"] = list(project.get("responses") or [])
    ss["block_col"] = project.get("block_col")
    ss["design_info"] = _info_from_json(project.get("design_info"))
    # Prefill design-type selectboxes when older files lack ui_state.
    ui = project.get("ui_state") or {}
    info = ss["design_info"]
    if info is not None and getattr(info, "kind", None):
        kind = info.kind
        mix_kinds = ("lattice", "centroid", "dopt")
        proc_kinds = ("full2", "fullgen", "frac", "pb", "bbd", "ccd", "dopt")
        if ss.get("exp_type") == "Mistura" and kind in mix_kinds and "mixture_design_kind" not in ui:
            ss["mixture_design_kind"] = kind
        elif kind in proc_kinds and "process_design_kind" not in ui:
            ss["process_design_kind"] = kind

    ss["chart_ov"] = dict(project.get("chart_ov") or {})
    for k, v in (project.get("style") or {}).items():
        ss[f"sty_{k}"] = v

    # Restore planning / analysis widget values (design type, D-opt counts, model terms, …).
    for k, v in (project.get("ui_state") or {}).items():
        # Skip data_editor payloads saved before this filter (read-only widget keys).
        if _is_persistable_ui_key(str(k)) and not _is_data_editor_widget_state(v):
            ss[k] = v

    analysis = {}
    for resp, cfg in (project.get("analysis") or {}).items():
        terms = [tuple(t) for t in cfg["terms"]]
        analysis[resp] = {
            "order": cfg["order"], "transform": cfg["transform"], "alpha": float(cfg["alpha"]),
            "auto": bool(cfg["auto"]), "terms": terms,
        }
        # Prefill Streamlit widget keys so Analysis tab restores the same choices.
        mixture = is_mixture(ss["factors"])
        ss[f"order_{resp}_{mixture}"] = cfg["order"]
        ss[f"tr_{resp}"] = cfg["transform"]
        ss[f"alpha_{resp}"] = float(cfg["alpha"])
        ss[f"auto_{resp}"] = bool(cfg["auto"])
        # Stable terms key used by render_analysis (must match app.py).
        from .model import term_display  # local import
        try:
            labels = [term_display(t, ss["factors"]) for t in terms]
            ss[f"terms_{resp}"] = labels
        except Exception:  # noqa: BLE001
            pass
    ss["analysis_settings"] = analysis

    # Recompute fits from data + settings (source of truth), do not trust pickled models.
    ss["fits"] = {}
    if ss.get("data") is not None and ss["factors"] and analysis:
        for resp, cfg in analysis.items():
            if resp not in ss["responses"]:
                continue
            try:
                fit = refit_response(ss, resp, cfg)
                ss["fits"][resp] = (fit, _data_fingerprint(ss["data"], ss["responses"]))
            except Exception as exc:  # noqa: BLE001
                notices.append(f"could not refit {resp}: {exc}")

    ss["opt_settings"] = None
    ss["opt_result"] = None
    if project.get("optimization"):
        os_ = project["optimization"]
        goals = {k: _goal_from_json(v) for k, v in (os_.get("goals") or {}).items()}
        ss["opt_settings"] = {
            "estimand": os_.get("estimand", "median"),
            "use_full_region": bool(os_.get("use_full_region", False)),
            "goals": goals,
            "lower": np.asarray(os_["lower"], float) if os_.get("lower") is not None else None,
            "upper": np.asarray(os_["upper"], float) if os_.get("upper") is not None else None,
            "cat_levels": {int(k): list(v) for k, v in (os_.get("cat_levels") or {}).items()},
            "goals_table": _frame_from_json(os_.get("goals_table")),
        }
        if os_.get("estimand"):
            ss["opt_estimand"] = os_["estimand"]
        ss["opt_use_full_region"] = bool(os_.get("use_full_region", False))
        # Force Optimization tab to seed the goals editor from the saved table (not UI defaults).
        ss["_opt_goals_force_restore"] = True
        ss["_opt_goals_sig"] = None
        if ss["opt_settings"].get("goals_table") is not None:
            ss["_opt_goals_df"] = ss["opt_settings"]["goals_table"].copy()
    if project.get("optimization_result") and ss.get("opt_settings"):
        snap = project["optimization_result"]
        try:
            res = _frame_from_json(snap["table"])
            coded = np.asarray(snap["coded"], float)
            goals = {k: _goal_from_json(v) for k, v in snap["goals"].items()}
            lower = np.asarray(snap["lower"], float)
            upper = np.asarray(snap["upper"], float)
            report = _report_from_json(snap["report"])
            ss["opt_result"] = (res, coded, goals, lower, upper, report)
        except Exception as exc:  # noqa: BLE001
            notices.append(f"could not restore optimization snapshot: {exc}")

    ss["manual_candidate_eval"] = None
    ss.pop("_manual_cand_force_inputs", None)
    ss.pop("_manual_cand_restored_inputs", None)
    if project.get("manual_candidate"):
        try:
            mc = _manual_candidate_from_json(project["manual_candidate"])
            ss["manual_candidate_eval"] = mc
            ss["manual_cand_ref_idx"] = int(mc.get("ref_idx", 0))
            ss["_manual_cand_force_inputs"] = True
            ss["_manual_cand_restored_inputs"] = dict(mc.get("actual_input") or {})
        except Exception as exc:  # noqa: BLE001
            notices.append(f"could not restore manual candidate: {exc}")

    ss["robust_settings"] = None
    ss["robust_result"] = None
    if project.get("robustness"):
        rs = project["robustness"]
        try:
            from .robustness import AcceptanceCriterion
            crit = []
            if rs.get("criteria"):
                crit = [AcceptanceCriterion.from_dict(c) for c in rs["criteria"]]
            elif rs.get("criteria_table") is not None:
                from .robustness import criteria_from_frame
                crit = criteria_from_frame(_frame_from_json(rs["criteria_table"]))
            ss["robust_settings"] = {
                "mode": rs.get("mode", "mean"),
                "n_levels": int(rs.get("n_levels", 11)),
                "level": float(rs.get("level", 0.95)),
                "lower": np.asarray(rs["lower"], float) if rs.get("lower") is not None else None,
                "upper": np.asarray(rs["upper"], float) if rs.get("upper") is not None else None,
                "criteria": crit,
                "criteria_table": _frame_from_json(rs["criteria_table"]) if rs.get("criteria_table") else None,
                "ref_coded": np.asarray(rs["ref_coded"], float) if rs.get("ref_coded") is not None else None,
            }
        except Exception as exc:  # noqa: BLE001
            notices.append(f"could not restore robustness settings: {exc}")

    ss["factors_version"] = int(ss.get("factors_version", 0)) + 1
    ss["editor_version"] = int(ss.get("editor_version", 0)) + 1
    ss["aug_preview"] = None
    if mark_clean:
        ss["dirty"] = False
    return notices


def refit_response(ss: Any, resp: str, cfg: dict):
    from .model import candidate_terms  # local to avoid cycles at import for tests that only serialize

    df = ss["data"]
    factors = ss["factors"]
    Xc = an.coded_data(df, factors)
    y = pd.to_numeric(df[resp], errors="coerce").to_numpy(float)
    mask = np.isfinite(y)
    Xc, y = Xc[mask], y[mask]
    blocks = None
    if ss.get("block_col") and ss["block_col"] in df.columns:
        blocks = df.loc[mask, ss["block_col"]].astype(str).tolist()
    run_order = None
    if "Ordem Execução" in df.columns:
        run_order = pd.to_numeric(df.loc[mask, "Ordem Execução"], errors="coerce").to_numpy()
    terms = [tuple(t) for t in cfg["terms"]]
    # Validate terms belong to the candidate set of the saved order (tolerance: allow subset).
    cand = set(map(tuple, candidate_terms(factors, cfg["order"])))
    if not all(t in cand for t in terms):
        # Fall back to fitting the saved term list directly (custom / reduced models).
        pass
    return an.fit_model(Xc, y, terms, factors, resp, cfg["transform"], cfg["alpha"], run_order, blocks)


def _data_fingerprint(df: pd.DataFrame, responses: list[str]) -> str:
    cols = [c for c in responses if c in df.columns]
    return str(pd.util.hash_pandas_object(df[cols], index=False).sum())


# --------------------------------------------------------------------------- #
# File I/O
# --------------------------------------------------------------------------- #
def build_archive(project: dict, *, schema_version: int = SCHEMA_VERSION) -> bytes:
    manifest = {
        "format": "doestudio",
        "schema_version": schema_version,
        "app_version": __version__,
        "created": project.get("created") or _now(),
        "modified": project.get("modified") or _now(),
    }
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(MANIFEST_NAME, json.dumps(manifest, indent=2, ensure_ascii=False))
        z.writestr(PROJECT_NAME, json.dumps(project, indent=2, ensure_ascii=False,
                                            default=_json_default))
    return buf.getvalue()


def _json_default(obj):
    if isinstance(obj, (np.floating, float)):
        x = float(obj)
        return None if not np.isfinite(x) else x
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if is_dataclass(obj):
        return asdict(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def read_archive(data: bytes | Path) -> tuple[dict, dict]:
    """Return (manifest, project). Raises ProjectError on failure."""
    try:
        raw = Path(data).read_bytes() if isinstance(data, (str, Path)) else data
    except OSError as exc:
        raise ProjectError(f"Cannot read file: {exc}") from exc
    try:
        with zipfile.ZipFile(BytesIO(raw)) as z:
            names = set(z.namelist())
            if MANIFEST_NAME not in names or PROJECT_NAME not in names:
                raise ProjectError("Not a DoE Studio project (missing manifest.json or project.json).")
            try:
                manifest = json.loads(z.read(MANIFEST_NAME).decode("utf-8"))
                project = json.loads(z.read(PROJECT_NAME).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ProjectError(f"Corrupted project JSON: {exc}") from exc
    except zipfile.BadZipFile as exc:
        raise ProjectError("Corrupted or not a ZIP-based .doestudio file.") from exc
    validate_manifest(manifest)
    validate_project(project)
    return manifest, project


def validate_manifest(manifest: dict) -> None:
    if not isinstance(manifest, dict):
        raise ProjectError("Invalid manifest.")
    if manifest.get("format") != "doestudio":
        raise ProjectError("Unsupported file format (expected format=doestudio).")
    try:
        ver = int(manifest["schema_version"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ProjectError("Missing or invalid schema_version in manifest.") from exc
    if ver > SCHEMA_VERSION:
        raise ProjectError(
            f"This project uses schema version {ver}, but this application only supports "
            f"up to {SCHEMA_VERSION}. Please update DoE Studio.")
    if ver < 1:
        raise ProjectError(f"Invalid schema version {ver}.")


def validate_project(project: dict) -> None:
    if not isinstance(project, dict):
        raise ProjectError("Invalid project payload.")
    for key in ("factors", "responses", "analysis", "chart_ov"):
        if key in project and project[key] is not None and not isinstance(project[key], (list, dict)):
            raise ProjectError(f"Invalid field: {key}")


def save_bytes(ss: Any) -> bytes:
    project = snapshot_state(ss)
    return build_archive(project)


def save_to_path(ss: Any, path: Path | str) -> Path:
    path = Path(path)
    if path.suffix.lower() != PROJECT_EXTENSION:
        path = path.with_suffix(PROJECT_EXTENSION)
    data = save_bytes(ss)
    path.write_bytes(data)
    return path


def load_from_path(path: Path | str) -> tuple[dict, dict]:
    return read_archive(Path(path))


def default_filename(ss: Any) -> str:
    name = (ss.get("project_name") or ss.get("project_meta", {}).get("name") or "projeto")
    safe = "".join(c if c.isalnum() or c in "-_ " else "_" for c in str(name)).strip() or "projeto"
    return f"{safe}{PROJECT_EXTENSION}"
