"""DoE Studio — design and analysis of experiments.

Run with:  streamlit run app.py   (or double-click Start_DoE.bat)

To open a project from the command line:
  streamlit run app.py -- path/to/file.doestudio
"""
from __future__ import annotations

import itertools
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from doe import about as ab
from doe import analysis as an
from doe import augment as ag
from doe import designs as ds
from doe import evaluate as ev
from doe import guide as gd
from doe import interpret as ip
from doe import mixture as mx
from doe import optimal as od
from doe import optimize as opt
from doe import plots as pl
from doe import project as proj
from doe import robustness as rob
from doe import session_persist as sp
from doe import style as sty
from doe.excel_io import META_COLS, read_upload, to_excel, workbook
from doe.i18n import tr, tr_df
from doe.model import MODEL_ORDERS, candidate_terms, model_matrix, orders_for, uses_intercept
from doe.version import PROJECT_EXTENSION, __version__

st.set_page_config(page_title="DoE Studio", layout="wide", initial_sidebar_state="expanded")
# Theme tokens live in .streamlit/config.toml (native Streamlit theme — no fragile DOM CSS).
# Keep only Plotly chrome tweaks here; chart defaults remain in doe.style.DEFAULT_STYLE.
st.html(
    "<style>"
    ".js-plotly-plot .js-placeholder{opacity:0!important}"
    ".js-plotly-plot .js-placeholder:hover{opacity:.35!important}"
    "</style>"
)

# --------------------------------------------------------------------------- #
# Defer full-app reruns until a real command (button / file upload / language).
# Patching only `st.number_input` is NOT enough: columns/sidebar use other
# DeltaGenerator instances. Patch the Mixins on the class so every container
# inherits on_change="ignore" (Streamlit 1.66+). Explicit on_change= stays as-is.
# --------------------------------------------------------------------------- #
def _defer_widget_rerun(fn):
    """Force on_change='ignore' unless the caller set an explicit on_change."""
    def _wrapped(*args, **kwargs):
        if "on_change" not in kwargs:
            kwargs["on_change"] = "ignore"
        return fn(*args, **kwargs)
    _wrapped.__name__ = getattr(fn, "__name__", "widget")
    _wrapped.__doc__ = getattr(fn, "__doc__", None)
    return _wrapped


def _patch_streamlit_defer_reruns() -> None:
    # Only typing / cell-edit widgets. Selectors (selectbox/radio) still rerun so
    # changing "Resposta" / design type refreshes the panel immediately.
    from streamlit.elements.widgets.data_editor import DataEditorMixin
    from streamlit.elements.widgets.number_input import NumberInputMixin
    from streamlit.elements.widgets.text_widgets import TextWidgetsMixin

    patches = [
        (NumberInputMixin, "number_input"),
        (TextWidgetsMixin, "text_input"),
        (TextWidgetsMixin, "text_area"),
        (DataEditorMixin, "data_editor"),
    ]
    for cls, name in patches:
        current = getattr(cls, name)
        if getattr(current, "_doe_defer_patched", False):
            continue
        wrapped = _defer_widget_rerun(current)
        wrapped._doe_defer_patched = True  # type: ignore[attr-defined]
        setattr(cls, name, wrapped)


_patch_streamlit_defer_reruns()

KIND_OPTIONS = ["Numérico", "Categórico", "Mistura"]
NO_BLOCK = "(nenhuma)"
ss = st.session_state

# The interface is English only. A saved language preference is ignored.
ss.setdefault("recovery_prompt_done", False)
ss.setdefault("_recovery_last_write", None)
for _k, _v in sty.DEFAULT_STYLE.items():
    ss.setdefault(f"sty_{_k}", _v)
sty.set_style({k: ss[f"sty_{k}"] for k in sty.DEFAULT_STYLE})


# --------------------------------------------------------------------------- #
# State and helpers
# --------------------------------------------------------------------------- #
def init_state() -> None:
    ss.setdefault("factors_df", pd.DataFrame({
        "Nome": [("Temperature"), ("Time"), ("Concentration"),
                 ("Catalyst")],
        "Unidade": ["°C", "min", "%", ""],
        "Tipo": ["Numérico", "Numérico", "Numérico", "Categórico"],
        "Mínimo (-1)": [60.0, 10.0, 1.0, np.nan],
        "Máximo (+1)": [90.0, 30.0, 5.0, np.nan],
        "Níveis (categóricos)": ["", "", "", "A; B"],
    }))
    ss.setdefault("mix_df", pd.DataFrame({
        "Nome": [("Polyethylene"), ("Polystyrene"),
                 ("Polypropylene")],
        "Mínimo": [0.0, 0.0, 0.0],
        "Máximo": [100.0, 100.0, 100.0],
    }))
    ss.setdefault("mixproc_df", pd.DataFrame({
        "Nome": pd.Series(dtype=str), "Unidade": pd.Series(dtype=str), "Tipo": pd.Series(dtype=str),
        "Mínimo (-1)": pd.Series(dtype=float), "Máximo (+1)": pd.Series(dtype=float),
        "Níveis (categóricos)": pd.Series(dtype=str),
    }))
    ss.setdefault("aug_preview", None)
    ss.setdefault("factors_version", 0)
    ss.setdefault("base_data", None)
    ss.setdefault("data", None)
    ss.setdefault("factors", [])
    ss.setdefault("responses", [])
    ss.setdefault("block_col", None)
    ss.setdefault("design_info", None)
    ss.setdefault("editor_version", 0)
    ss.setdefault("fits", {})
    ss.setdefault("opt_result", None)
    ss.setdefault("chart_ov", {})
    ss.setdefault("analysis_settings", {})
    ss.setdefault("opt_settings", None)
    ss.setdefault("robust_settings", None)
    ss.setdefault("robust_result", None)
    ss.setdefault("robust_confirm", None)
    ss.setdefault("dirty", False)
    ss.setdefault("project_path", None)
    ss.setdefault("project_name", "")
    ss.setdefault("project_meta", {"name": "", "description": "", "created": None, "modified": None})
    ss.setdefault("exp_type", "Processo")
    ss.setdefault("project_notices", [])
    ss.setdefault("pending_open", None)
    ss.setdefault("cli_project_loaded", False)


def explain(key: str, label: str | None = None) -> None:
    with st.expander("ℹ️ " + (label or ("What does this mean?"))):
        st.markdown(gd.text(key))


def labeled(df: pd.DataFrame, cfg: dict | None = None) -> dict:
    """column_config with the column headers translated (data keys stay the same)."""
    cfg = dict(cfg or {})
    for c in df.columns:
        lab = tr(c)
        if lab != c:
            cfg[c] = {**cfg[c], "label": lab} if c in cfg else st.column_config.Column(label=lab)
    return cfg


def kind_column(options=KIND_OPTIONS, **kw):
    return st.column_config.SelectboxColumn(options=options, format_func=tr, **kw)


# ----- charts ----- #
def _store_override(key: str, slot: str, wkey: str) -> None:
    val = ss[wkey]
    if slot == "h":
        try:
            val = max(200, min(int(float(val)), 2000))
            ss[wkey] = val
        except (TypeError, ValueError):
            return
    elif slot == "w":
        if ss.get(f"ov_{key}_wfull", True):
            ss.chart_ov.setdefault(key, {}).pop("w", None)
            return
        try:
            val = max(320, min(int(float(val)), 2400))
            ss[wkey] = val
        except (TypeError, ValueError):
            return
    elif slot.startswith("fs_"):
        try:
            val = max(6, min(int(float(val)), 48))
            ss[wkey] = val
        except (TypeError, ValueError):
            return
    ss.chart_ov.setdefault(key, {})[slot] = val


def _store_full_width(key: str) -> None:
    """Full width clears a saved pixel width; unchecking it keeps the width field."""
    ov = ss.chart_ov.setdefault(key, {})
    if ss.get(f"ov_{key}_wfull", True):
        ov.pop("w", None)
    else:
        _store_override(key, "w", f"ov_{key}_w")


def _wkey(key: str, slot: str) -> str:
    """Stable per-chart override widget id (do not hash the current label — that remounts and drops edits)."""
    return f"ov_{key}_{slot}"


def _reset_chart(key: str) -> None:
    ss.chart_ov.pop(key, None)
    for k in [k for k in ss if str(k).startswith(f"ov_{key}_")]:
        del ss[k]
    # Drop Streamlit's keyed Plotly widget state so a collapsed layout cannot stick.
    ss.pop(f"chart_{key}", None)


def _ensure_widget(key: str, default) -> None:
    """Initialize a keyed widget's session value once (never pass value= alongside key=)."""
    if key not in ss:
        ss[key] = default


def _drop_preassigned_readonly(key: str) -> None:
    """Drop a value assigned earlier this run to a read-only widget key.

    ``st.data_editor`` and buttons reject session_state writes. A saved project
    used to restore those keys on open, and Streamlit then stopped the page
    (the red box under the data table).
    """
    try:
        from streamlit.runtime.state import get_session_state
        if not get_session_state().is_new_state_value(key):
            return
    except Exception:  # noqa: BLE001
        return
    ss.pop(key, None)


def _clamp_session_number(key: str, lo: float, hi: float, default: float) -> None:
    """Keep a keyed numeric widget inside [lo, hi] (avoids Streamlit min/max crashes when switching responses)."""
    if hi < lo:
        lo, hi = hi, lo
    if abs(hi - lo) < 1e-15:
        hi = lo + 1e-9
    if key not in ss:
        ss[key] = float(default)
        return
    try:
        ss[key] = float(min(max(lo, float(ss[key])), hi))
    except (TypeError, ValueError):
        ss[key] = float(default)


def _session_df(store_key: str, factory) -> pd.DataFrame:
    """Keep an editable DataFrame in session_state so data_editor does not reset on every rerun.

    ``factory`` builds the initial frame when ``store_key`` is new. Callers must write the
    editor result back into ``ss[store_key]``.
    """
    if store_key not in ss or not isinstance(ss[store_key], pd.DataFrame):
        ss[store_key] = factory()
    return ss[store_key]


def _blank_df_row(df: pd.DataFrame, defaults: dict | None = None) -> dict:
    row = {c: (np.nan if pd.api.types.is_numeric_dtype(df[c]) else "") for c in df.columns}
    if defaults:
        row.update(defaults)
    return row


def _append_df_row(store_key: str, defaults: dict | None = None) -> None:
    df = ss[store_key]
    ss[store_key] = pd.concat([df, pd.DataFrame([_blank_df_row(df, defaults)])], ignore_index=True)


def _drop_last_df_row(store_key: str, min_rows: int = 0) -> None:
    df = ss[store_key]
    if len(df) > min_rows:
        ss[store_key] = df.iloc[:-1].reset_index(drop=True)


def _fixed_data_editor(store_key: str, *, key: str, column_config=None, **kwargs) -> pd.DataFrame:
    """Session-backed ``st.data_editor`` that keeps cell edits across Tab/click reruns.

    Streamlit 1.66 only stabilizes keyed editors when ``num_rows="fixed"``. With
    ``num_rows="dynamic"``, the full Arrow payload is part of the widget identity, so
    writing the return value back into session_state remounts the grid and undoes the
    last committed cell. Row add/remove must go through buttons (see ``_df_row_controls``).
    """
    df = ss[store_key]
    cfg = column_config if column_config is not None else labeled(df)
    edited = st.data_editor(df, num_rows="fixed", key=key, width="stretch",
                            column_config=cfg, **kwargs)
    ss[store_key] = edited
    return edited


def _df_row_controls(store_key: str, *, add_label: str, remove_label: str,
                     defaults: dict | None = None, min_rows: int = 0,
                     editor_key: str | None = None) -> None:
    c1, c2 = st.columns(2)
    if c1.button(add_label, key=f"{store_key}_add_row"):
        _append_df_row(store_key, defaults)
        if editor_key and editor_key in ss:
            del ss[editor_key]
        st.rerun()
    can_remove = len(ss[store_key]) > min_rows
    if c2.button(remove_label, key=f"{store_key}_rm_row", disabled=not can_remove):
        _drop_last_df_row(store_key, min_rows)
        if editor_key and editor_key in ss:
            del ss[editor_key]
        st.rerun()


def _palette_selectbox(label: str, options: list[str], key: str, *, kind: str = "colorscale",
                       on_change=None, args=None, empty_ok: bool = False) -> str:
    """Selectbox with color-swatch prefix on each option + HTML strip of the current choice."""
    opts = ([""] + list(options)) if empty_ok else list(options)
    empty = ("(default)") if empty_ok else None
    kw = dict(key=key, format_func=lambda v, k=kind, e=empty: sty.palette_option_label(v, kind=k, empty=e))
    if on_change is not None:
        kw["on_change"] = on_change
        if args is not None:
            kw["args"] = args
    chosen = st.selectbox(label, opts, **kw)
    html = sty.palette_swatch_html(chosen, kind=kind) if chosen else ""
    if html:
        st.markdown(html, unsafe_allow_html=True)
    return chosen


def chart_editor(key: str, texts, colors, has_scale: bool, base_height: int) -> None:
    ov = ss.chart_ov.get(key, {})
    with st.popover("✏️ " + ("Edit chart")):
        st.caption(("Tip: click the chart title, axis titles or legend to edit them in place (applies to the image "
                     "downloaded with the 📷 icon). Changes made here are kept."))
        st.markdown("**" + ("Texts") + "**")
        for slot, label, base in texts:
            wk = _wkey(key, slot)
            _ensure_widget(wk, ov.get(slot, base))
            st.text_input(label, key=wk, on_change=_store_override, args=(key, slot, wk))
        if colors:
            st.markdown("**" + ("Colors") + "**")
            cols = st.columns(3)
            for n, (slot, label, base) in enumerate(colors):
                wk = _wkey(key, slot)
                _ensure_widget(wk, ov.get(slot, base))
                cols[n % 3].color_picker(label, key=wk, on_change=_store_override, args=(key, slot, wk))
        if has_scale:
            wk = f"ov_{key}_cs"
            _ensure_widget(wk, ov.get("cs", ""))
            _palette_selectbox(("Palette for this chart"), sty.COLORSCALES, wk,
                               kind="colorscale", empty_ok=True,
                               on_change=_store_override, args=(key, "cs", wk))
            wk = f"ov_{key}_csr"
            _ensure_widget(wk, bool(ov.get("csr", False)))
            st.checkbox(("Reverse palette"), key=wk,
                        on_change=_store_override, args=(key, "csr", wk))
        st.markdown("**" + ("Size") + "**")
        wk_full = f"ov_{key}_wfull"
        _ensure_widget(wk_full, "w" not in ov)
        st.checkbox(("Full width"), key=wk_full, on_change=_store_full_width, args=(key,),
                    help=("Uncheck to set the width in pixels. The image from the 📷 icon uses this size."))
        wk_w = f"ov_{key}_w"
        raw_w = ov.get("w", 900)
        try:
            w0 = int(float(raw_w))
        except (TypeError, ValueError):
            w0 = 900
        w0 = max(320, min(w0, 2400))
        _ensure_widget(wk_w, w0)
        _clamp_session_number(wk_w, 320, 2400, 900)
        size_cols = st.columns(2)
        size_cols[0].number_input(("Width (px)"), min_value=320, max_value=2400, step=20, key=wk_w,
                                  disabled=bool(ss[wk_full]),
                                  on_change=_store_override, args=(key, "w", wk_w))
        wk = f"ov_{key}_h"
        raw_h = ov.get("h", base_height)
        try:
            h0 = int(float(raw_h))
        except (TypeError, ValueError):
            h0 = int(base_height)
        h0 = max(200, min(h0, 2000))
        _ensure_widget(wk, h0)
        try:
            if int(float(ss[wk])) < 200:
                ss[wk] = h0
        except (TypeError, ValueError):
            ss[wk] = h0
        # Keyword-only bounds; never pass value= alongside key= (session conflict → weird heights).
        size_cols[1].number_input(("Height (px)"), min_value=200, max_value=2000, step=50, key=wk,
                                  on_change=_store_override, args=(key, "h", wk))
        st.markdown("**" + ("Fonts") + "**")
        st.caption(("Sizes for this chart. Chart appearance in the sidebar sets the default for every chart."))
        font_specs = (
            ("fs_title", ("Title"), 8, 48, int(sty.S("title_size"))),
            ("fs_axis", ("Axis titles"), 8, 48, int(sty.S("axis_title_size"))),
            ("fs_tick", ("Tick labels"), 6, 48, int(sty.S("tick_size"))),
            ("fs_text", ("Other text"), 6, 48, int(sty.S("font_size"))),
        )
        font_cols = st.columns(2)
        for n, (slot, label, lo, hi, default) in enumerate(font_specs):
            fwk = _wkey(key, slot)
            saved = ov.get(slot, default)
            try:
                f0 = int(float(saved))
            except (TypeError, ValueError):
                f0 = default
            f0 = max(lo, min(f0, hi))
            _ensure_widget(fwk, f0)
            if slot not in ov:
                ss[fwk] = f0
                ss[f"{fwk}_base"] = f0
            _clamp_session_number(fwk, lo, hi, default)
            font_cols[n % 2].number_input(label, min_value=lo, max_value=hi, step=1, key=fwk,
                                          on_change=_store_override, args=(key, slot, fwk))
        st.button(("Reset this chart"), key=f"ov_{key}_reset", on_click=_reset_chart,
                  args=(key,))


def _sync_chart_fonts(key: str) -> None:
    """Copy per-chart font widgets into the override, skipping untouched defaults."""
    specs = (
        ("fs_title", "title_size", 8, 48),
        ("fs_axis", "axis_title_size", 8, 48),
        ("fs_tick", "tick_size", 6, 48),
        ("fs_text", "font_size", 6, 48),
    )
    if not any(f"ov_{key}_{slot}" in ss for slot, *_rest in specs):
        return
    ov = ss.chart_ov.setdefault(key, {})
    for slot, style_key, lo, hi in specs:
        wk = f"ov_{key}_{slot}"
        if wk not in ss:
            continue
        try:
            val = int(float(ss[wk]))
        except (TypeError, ValueError):
            continue
        base = ss.get(f"{wk}_base")
        if slot not in ov and base is not None and int(base) == val:
            continue
        if slot not in ov and base is None and val == int(sty.S(style_key)):
            continue
        ov[slot] = max(lo, min(val, hi))


def _sync_chart_width(key: str) -> None:
    """Copy the Edit-chart width widgets into the override used to draw the figure.

    The checkbox value is already in session state at the start of a rerun. Reading it
    here applies the width on that same rerun, including when the widget callback did
    not run.
    """
    full_key, width_key = f"ov_{key}_wfull", f"ov_{key}_w"
    if full_key not in ss:
        return
    ov = ss.chart_ov.setdefault(key, {})
    if ss[full_key]:
        ov.pop("w", None)
        return
    if width_key not in ss:
        return
    try:
        ov["w"] = max(320, min(int(float(ss[width_key])), 2400))
    except (TypeError, ValueError):
        return


def show(fig, key: str) -> None:
    """Applies the global style and the saved edits of this chart, then draws it with its editor."""
    _sync_chart_width(key)
    _sync_chart_fonts(key)
    sty.apply_global(fig)
    texts, colors = sty.text_slots(fig), sty.color_slots(fig)
    base_height = int(fig.layout.height or 450)
    sty.apply_overrides(fig, ss.chart_ov.get(key, {}))
    # Streamlit 1.66 defaults plotly height to "content"; a missing/tiny layout height
    # collapses the chart in columns (looks "flattened"). Always pass an explicit pixel height.
    try:
        pix_h = int(fig.layout.height or base_height)
    except (TypeError, ValueError):
        pix_h = base_height
    if pix_h < 200:
        pix_h = base_height
        fig.update_layout(height=pix_h)
        # Drop a corrupted saved height so "Reset" is not required forever.
        if isinstance(ss.chart_ov.get(key), dict) and "h" in ss.chart_ov[key]:
            ss.chart_ov[key].pop("h", None)
            ss.pop(f"ov_{key}_h", None)
    chart_width: int | str = "stretch"
    raw_w = fig.layout.width
    if raw_w not in (None, ""):
        try:
            pix_w = int(raw_w)
        except (TypeError, ValueError):
            pix_w = 0
        if pix_w >= 320:
            chart_width = min(pix_w, 2400)
        elif isinstance(ss.chart_ov.get(key), dict) and "w" in ss.chart_ov[key]:
            ss.chart_ov[key].pop("w", None)
            ss.pop(f"ov_{key}_w", None)
    st.plotly_chart(fig, theme=None, config=sty.plot_config(key), key=f"chart_{key}",
                    height=pix_h, width=chart_width)
    chart_editor(key, texts, colors, sty.has_colorscale(fig), base_height)


def PRED_ESTIMAND_NOTE() -> str:
    return ("Transformed response: 'Predicted' is the direct back-transform, which estimates the conditional median; "
             "the CI is the interval for that median and the PI holds for one new observation on the original scale. "
             "'Mean (smearing)' (Duan) and 'Mean (normal)' estimate the conditional mean; the normal one assumes "
             "normal errors on the transformed scale and does not exist for 1/y.")


def show_table(df: pd.DataFrame, alpha: float | None = None) -> None:
    """Shows numbers with 5 significant digits; p-values below alpha in bold red."""
    d = tr_df(df)
    pcol = tr("p-valor")
    num_cfg = {c: st.column_config.NumberColumn(format="%.5g") for c in d.columns
               if c != pcol and pd.api.types.is_float_dtype(d[c])}
    styler = d.style
    if pcol in d.columns:
        styler = styler.format({pcol: lambda v: "" if pd.isna(v) else ("< 0.0001" if v < 1e-4 else f"{v:.4f}")})
        if alpha is not None:
            styler = styler.map(lambda v: f"color: {sty.S('sig_color')}; font-weight: bold"
                                if pd.notna(v) and v < alpha else "", subset=[pcol])
    st.dataframe(styler, column_config=num_cfg, width="stretch", hide_index=True)


# ----- data ----- #
def mark_dirty() -> None:
    ss.dirty = True
    # Stale prepared download must not be offered after new edits.
    ss.pop("_prepared_export", None)
    ss.pop("_prepared_export_name", None)
    ss.pop("_prepared_export_ready", None)
    maybe_autosave_recovery()


def maybe_autosave_recovery() -> None:
    """Throttle-write a recovery .doestudio while the project is dirty (never overwrites the user file)."""
    if not ss.get("dirty"):
        return
    # Skip empty blank sessions (no matrix and no analysis/opt yet).
    if ss.get("base_data") is None and not ss.get("analysis_settings") and not ss.get("opt_settings"):
        return
    if not sp.should_write_recovery(ss.get("_recovery_last_write")):
        return
    try:
        sync_before_save()
        payload = proj.save_bytes(ss)
        sp.write_recovery(payload, project_name=str(ss.get("project_name") or ""))
        ss["_recovery_last_write"] = time.time()
    except Exception:  # noqa: BLE001 — recovery must never break the UI
        pass


def clear_recovery_snapshot() -> None:
    sp.clear_recovery()
    ss["_recovery_last_write"] = None


def _widget_df(*keys: str) -> pd.DataFrame | None:
    """Return the first session key that holds a DataFrame (live Streamlit widget state)."""
    for key in keys:
        val = ss.get(key)
        if isinstance(val, pd.DataFrame):
            return val
    return None


def _pull_live_editor_frames() -> None:
    """Copy Streamlit widget values into the mirror keys used by snapshot/save.

    Widget keys are updated at the start of a rerun, before tab code reassigns the
    mirrors. Preferring them makes Save correct even if called before a tab remounts.
    """
    ver = ss.get("editor_version", 0)
    data_ed = _widget_df(f"data_editor_{ver}")
    if data_ed is not None:
        ss.data = data_ed
        ss.base_data = data_ed.copy()

    goals_sig = ss.get("_opt_goals_sig")
    if goals_sig is not None:
        g = _widget_df(f"goals_ed_{goals_sig}")
        if g is not None:
            ss["_opt_goals_df"] = g

    for key, val in list(ss.items()):
        sk = str(key)
        if not isinstance(val, pd.DataFrame):
            continue
        if sk.startswith("bounds_num_ed_"):
            ss["_opt_num_bounds_df"] = val
        elif sk.startswith("bounds_mix_ed_"):
            ss["_opt_mix_bounds_df"] = val

    rob_sig = ss.get("_robust_crit_sig")
    if rob_sig is not None:
        c = _widget_df(f"robust_crit_ed_{rob_sig}")
        if c is not None:
            ss["_robust_crit_df"] = c


def sync_before_save() -> None:
    """Commit in-memory editor results so .doestudio matches what is on screen.

    The data grid is keyed off ``base_data`` but returns edits in ``data``. Without
    copying ``data`` back into ``base_data``, a save kept the old table and a reopen
    showed the pre-edit values. The same applies to optimization goals, robustness
    criteria and analysis term widgets — they live in session editors until flushed.

    Live ``st.data_editor`` / selectbox keys are preferred over mirror DataFrames so a
    Save click in the same rerun as pending cell edits still captures them.
    """
    _pull_live_editor_frames()
    if ss.get("data") is not None:
        ss.base_data = ss.data.copy()

    # Keep project name/description from the sidebar fields.
    if "proj_name_input" in ss:
        ss.project_name = str(ss.proj_name_input or "")
        ss.project_meta = {**(ss.get("project_meta") or {}), "name": ss.project_name}
    if "proj_desc_input" in ss:
        ss.project_meta = {**(ss.get("project_meta") or {}),
                           "description": str(ss.proj_desc_input or "")}

    _sync_analysis_editors()
    _sync_opt_editors()
    _sync_robust_editors()
    _sync_manual_candidate_inputs()


def prepare_project_export() -> tuple[bytes, str]:
    """Flush editors and build a .doestudio payload for download / disk write."""
    sync_before_save()
    payload = proj.save_bytes(ss)
    name = project_download_name(payload)
    ss["_prepared_export"] = payload
    ss["_prepared_export_name"] = name
    ss["_prepared_export_ready"] = True
    return payload, name


def default_downloads_dir() -> Path:
    """User Downloads folder (Windows USERPROFILE\\Downloads, else ~/Downloads)."""
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    candidate = home / "Downloads"
    return candidate if candidate.is_dir() else home


def write_project_file(payload: bytes, path: Path) -> Path:
    """Write .doestudio bytes to disk (creates parent dirs when needed)."""
    path = Path(path)
    if path.suffix.lower() != PROJECT_EXTENSION:
        path = path.with_suffix(PROJECT_EXTENSION)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def _sync_analysis_editors() -> None:
    """Flush Analysis widgets (order / transform / α / terms) into analysis_settings."""
    factors = ss.get("factors") or []
    settings = dict(ss.get("analysis_settings") or {})
    if not factors or not settings:
        return
    mixture = ds.is_mixture(factors)
    for resp, cfg in list(settings.items()):
        cfg = dict(cfg)
        order_key = f"order_{resp}_{mixture}"
        if order_key in ss and ss[order_key]:
            cfg["order"] = ss[order_key]
        if f"tr_{resp}" in ss and ss[f"tr_{resp}"] in an.TRANSFORMS:
            cfg["transform"] = ss[f"tr_{resp}"]
        if f"alpha_{resp}" in ss:
            try:
                cfg["alpha"] = float(ss[f"alpha_{resp}"])
            except (TypeError, ValueError):
                pass
        if f"auto_{resp}" in ss:
            cfg["auto"] = bool(ss[f"auto_{resp}"])
        terms_key = f"terms_{resp}"
        if terms_key in ss and ss[terms_key]:
            try:
                order = cfg.get("order") or next(iter(orders_for(factors)), "linear")
                cand = candidate_terms(factors, order)
                labels = {an.term_display(t, factors): t for t in cand}
                chosen = [labels[c] for c in ss[terms_key] if c in labels]
                if chosen:
                    cfg["terms"] = [tuple(t) for t in chosen]
            except Exception:  # noqa: BLE001 — keep previous terms if widgets are stale
                pass
        settings[resp] = cfg
    ss.analysis_settings = settings


def _sync_opt_editors() -> None:
    """Flush Optimization goals/bounds editors into opt_settings (even without re-Optimize)."""
    gdf = ss.get("_opt_goals_df")
    if not isinstance(gdf, pd.DataFrame) or not len(gdf):
        # Still persist estimand / region checkbox if opt_settings already exists.
        if ss.get("opt_settings") is None:
            return
        os_ = dict(ss.opt_settings)
        if "opt_estimand" in ss:
            os_["estimand"] = ss["opt_estimand"]
        if "opt_use_full_region" in ss:
            os_["use_full_region"] = bool(ss["opt_use_full_region"])
        ss.opt_settings = os_
        return

    goals = {}
    for _, r in gdf.iterrows():
        name = str(r["Resposta"])
        kind = opt.GOALS.get(str(r["Objetivo"]), "max")
        try:
            low = float(r["Limite inferior"]) if pd.notna(r["Limite inferior"]) else 0.0
            high = float(r["Limite superior"]) if pd.notna(r["Limite superior"]) else low + 1.0
            target = float(r["Alvo"]) if pd.notna(r.get("Alvo")) else None
            weight = float(r["Peso"]) if pd.notna(r.get("Peso")) else 1.0
            importance = float(r["Importância"]) if pd.notna(r.get("Importância")) else 3.0
        except (TypeError, ValueError):
            continue
        goals[name] = opt.Goal(kind, low, high, target, weight, importance)

    os_ = dict(ss.get("opt_settings") or {})
    os_["goals_table"] = gdf.copy()
    os_["goals"] = goals
    if "opt_estimand" in ss:
        os_["estimand"] = ss["opt_estimand"]
    if "opt_use_full_region" in ss:
        os_["use_full_region"] = bool(ss["opt_use_full_region"])

    factors = ss.get("factors") or []
    if factors:
        k = len(factors)
        lower = np.asarray(os_.get("lower") if os_.get("lower") is not None else -np.ones(k), float).copy()
        upper = np.asarray(os_.get("upper") if os_.get("upper") is not None else np.ones(k), float).copy()
        if len(lower) != k:
            lower = -np.ones(k)
        if len(upper) != k:
            upper = np.ones(k)
        numeric = [i for i, f in enumerate(factors) if f.kind == ds.NUMERIC]
        mix = ds.mixture_idx(factors)
        b_ed = ss.get("_opt_num_bounds_df")
        if isinstance(b_ed, pd.DataFrame) and numeric and len(b_ed) == len(numeric):
            for n, i in enumerate(numeric):
                try:
                    lower[i] = factors[i].to_coded(float(b_ed["Mínimo"].iloc[n]))
                    upper[i] = factors[i].to_coded(float(b_ed["Máximo"].iloc[n]))
                except (TypeError, ValueError, KeyError):
                    pass
        m_ed = ss.get("_opt_mix_bounds_df")
        if isinstance(m_ed, pd.DataFrame) and mix and len(m_ed) == len(mix):
            for n, i in enumerate(mix):
                try:
                    lower[i] = factors[i].to_coded(float(m_ed["Mínimo"].iloc[n]))
                    upper[i] = factors[i].to_coded(float(m_ed["Máximo"].iloc[n]))
                except (TypeError, ValueError, KeyError):
                    pass
        os_["lower"], os_["upper"] = lower, upper

        cat_levels = dict(os_.get("cat_levels") or {})
        for i, f in enumerate(factors):
            if not f.is_categorical:
                continue
            key = f"opt_cat_{i}"
            if key in ss and ss[key]:
                cat_levels[i] = [f.levels.index(s) for s in ss[key] if s in f.levels] or list(range(len(f.levels)))
        os_["cat_levels"] = cat_levels

    ss.opt_settings = os_

    # Keep the live goals editor in sync with the last optimization snapshot so Save /
    # Manual Candidate reopen the goals the user actually sees (not only the last Optimize click).
    if ss.get("opt_result") is not None and len(ss.opt_result) == 6 and goals:
        res, coded, _old_goals, lower, upper, report = ss.opt_result
        ss.opt_result = (res, coded, goals, lower, upper, report)


def _sync_manual_candidate_inputs() -> None:
    """Flush manual-candidate number/select widgets into the saved evaluation payload."""
    factors = ss.get("factors") or []
    if not factors:
        return
    actual = {}
    for i, f in enumerate(factors):
        key = f"manual_cand_val_{i}"
        if key not in ss:
            continue
        actual[f.name] = ss[key]
    if not actual:
        return
    payload = dict(ss.get("manual_candidate_eval") or {})
    payload["actual_input"] = actual
    if "manual_cand_ref_idx" in ss:
        try:
            payload["ref_idx"] = int(ss["manual_cand_ref_idx"])
        except (TypeError, ValueError):
            pass
    # Keep a stub payload even before Avaliar, so inputs survive Save/reopen.
    if "result" not in payload:
        payload.setdefault("result", None)
        payload.setdefault("estimand", str((ss.get("opt_settings") or {}).get("estimand") or "median"))
    ss["manual_candidate_eval"] = payload


def _sync_robust_editors() -> None:
    """Flush Robustness criteria / region widgets into robust_settings."""
    cdf = ss.get("_robust_crit_df")
    rs = dict(ss.get("robust_settings") or {})
    changed = False
    if isinstance(cdf, pd.DataFrame) and len(cdf):
        try:
            criteria = rob.criteria_from_frame(cdf)
            rs["criteria"] = criteria
            rs["criteria_table"] = rob.criteria_to_frame(criteria)
            changed = True
        except Exception:  # noqa: BLE001
            pass
    if "robust_mode" in ss:
        rs["mode"] = ss["robust_mode"]
        changed = True
    if "robust_n_levels" in ss:
        try:
            rs["n_levels"] = int(ss["robust_n_levels"])
            changed = True
        except (TypeError, ValueError):
            pass

    factors = ss.get("factors") or []
    if factors:
        k = len(factors)
        units = ss.get("robust_bound_units", "real")
        design_Xc = None
        try:
            if ss.get("data") is not None:
                design_Xc = an.coded_data(ss.data, factors)
        except Exception:  # noqa: BLE001
            design_Xc = None
        design_lo, design_hi = rob.experimental_bounds_coded(factors, design_Xc)
        lower = np.asarray(rs["lower"], float).copy() if rs.get("lower") is not None and len(rs["lower"]) == k \
            else design_lo.copy()
        upper = np.asarray(rs["upper"], float).copy() if rs.get("upper") is not None and len(rs["upper"]) == k \
            else design_hi.copy()
        for i, f in enumerate(factors):
            if f.is_categorical:
                continue
            lo_key, hi_key = f"robust_lo_{units}_{i}", f"robust_hi_{units}_{i}"
            if lo_key not in ss or hi_key not in ss:
                continue
            try:
                if units == "real":
                    lower[i] = float(f.to_coded(float(ss[lo_key])))
                    upper[i] = float(f.to_coded(float(ss[hi_key])))
                else:
                    lower[i] = float(ss[lo_key])
                    upper[i] = float(ss[hi_key])
                changed = True
            except (TypeError, ValueError):
                pass
        lower, upper, _ = rob.clamp_coded_bounds(factors, lower, upper, design_lo, design_hi)
        rs["lower"], rs["upper"] = lower, upper

        # Prefer explicit OFAT / space reference if the user set "opt" or custom.
        for prefix in ("robust_ref_bound", "robust_ref"):
            mode_key = f"{prefix}_mode"
            if mode_key not in ss:
                continue
            mode = ss[mode_key]
            if mode == "opt" and ss.get("opt_result") and len(ss.opt_result) == 6:
                coded = np.asarray(ss.opt_result[1], float)
                if len(coded):
                    rs["ref_coded"] = np.asarray(coded[0], float).copy()
                    changed = True
            elif mode == "custom":
                ref = np.zeros(k)
                for i, f in enumerate(factors):
                    wk = f"{prefix}_{i}"
                    if f.is_categorical:
                        lab = ss.get(wk)
                        ref[i] = float(f.levels.index(lab)) if lab in f.levels else 0.0
                    elif wk in ss:
                        try:
                            ref[i] = float(f.to_coded(float(ss[wk])))
                        except (TypeError, ValueError):
                            ref[i] = 0.0
                rs["ref_coded"] = ref
                changed = True
            break

    if changed or rs:
        ss.robust_settings = rs


def set_data(df, factors, responses, info=None, block_col=None) -> None:
    ss.base_data = df.reset_index(drop=True)
    ss.data = ss.base_data.copy()
    ss.factors = factors
    ss.responses = responses
    ss.design_info = info
    ss.block_col = block_col if block_col in df.columns else ("Bloco" if "Bloco" in df.columns else None)
    ss.editor_version += 1
    ss.fits = {}
    ss.opt_result = None
    ss.opt_settings = None
    ss.robust_settings = None
    ss.robust_result = None
    ss.robust_confirm = None
    ss.analysis_settings = {}
    ss.aug_preview = None
    ss.example_goals = None
    # Opt/config editors are derived from the matrix — drop stale buffers.
    for k in list(ss.keys()):
        if str(k).startswith(("_opt_", "_ranges_", "_robust_")):
            del ss[k]
    mark_dirty()


def _clear_ephemeral_editors() -> None:
    """Drop session-backed form/editor buffers so a new/open project does not reuse stale edits."""
    drop_prefixes = (
        "_opt_", "_ranges_", "_terms_fp_", "plan_", "dopt_", "ccd_", "cp_", "reps_", "blocks_",
        "rep_blk_", "frac_p_", "lev_", "mix_", "aug_", "opt_cat_", "opt_estimand", "opt_use_full_region",
        "order_", "tr_", "alpha_", "auto_", "terms_", "process_design", "mixture_design",
        "robust_", "_robust_", "manual_cand_", "_manual_cand_",
    )
    drop_exact = {"process_design_kind", "mixture_design_kind"}
    for k in list(ss.keys()):
        sk = str(k)
        if sk in drop_exact or any(sk.startswith(p) for p in drop_prefixes):
            del ss[k]


def clear_project_to_new() -> None:
    """Reset to a blank planning session (keeps language and chart style)."""
    for k in ("factors_df", "mix_df", "mixproc_df", "base_data", "data", "factors", "responses", "block_col",
              "design_info", "fits", "opt_result", "opt_settings", "robust_settings", "robust_result",
              "robust_confirm", "manual_candidate_eval", "analysis_settings", "aug_preview", "chart_ov",
              "upload_id", "upload_project_id", "confirm_new", "project_notices", "pending_open"):
        if k in ss:
            del ss[k]
    _clear_ephemeral_editors()
    init_state()
    ss.factors_version = int(ss.get("factors_version", 0)) + 1
    ss.editor_version = int(ss.get("editor_version", 0)) + 1
    ss.dirty = False
    ss.project_path = None
    ss.project_name = ""
    ss.project_meta = {"name": "", "description": "", "created": None, "modified": None}
    ss.exp_type = "Processo"
    clear_recovery_snapshot()


def open_project_bytes(data: bytes, *, path: str | None = None, name: str | None = None) -> None:
    """Apply a .doestudio archive into session_state. Call only before Streamlit widgets are created."""
    try:
        _manifest, project = proj.read_archive(data)
    except proj.ProjectError as exc:
        ss.project_notices = [str(exc)]
        return
    # Drop the previous project's ephemeral widgets first; apply_state then restores
    # saved planning / analysis / optimization keys from the file.
    _clear_ephemeral_editors()
    ss.example_goals = None
    notices = proj.apply_state(ss, project, mark_clean=True)
    ss.project_path = path
    # Opening a real project replaces any previous autosave draft.
    clear_recovery_snapshot()
    if name:
        ss.project_name = name
        ss.project_meta["name"] = name
    elif project.get("name"):
        ss.project_name = project["name"]
    # Mirror keys bound to sidebar / planning widgets (must be set before those widgets exist).
    ss.proj_name_input = ss.project_name or ""
    ss.proj_desc_input = (ss.project_meta.get("description") or "")
    ss.project_notices = notices


def schedule_open_project(data: bytes, *, path: str | None = None, name: str | None = None,
                          success: str | None = None) -> None:
    """Queue a project open for the next script run (before widgets instantiate)."""
    ss.pending_open = {"data": data, "path": path, "name": name, "success": success}


def consume_pending_open() -> None:
    po = ss.pending_open
    if not po:
        return
    ss.pending_open = None
    open_project_bytes(po["data"], path=po.get("path"), name=po.get("name"))
    if po.get("success"):
        ss.open_flash = po["success"]


def project_download_name(payload: bytes | None = None) -> str:
    """Filename for Save / Save as. Optional CRC so the browser does not reuse a cached file."""
    base = proj.default_filename(ss)
    if not payload:
        return base
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    return f"{Path(base).stem}_{crc:08x}{PROJECT_EXTENSION}"


def _cli_project_arg() -> Path | None:
    for a in sys.argv[1:]:
        if a.startswith("-"):
            continue
        p = Path(a)
        if p.suffix.lower() == PROJECT_EXTENSION:
            return p
    return None


def localize_types(df: pd.DataFrame) -> pd.DataFrame:
    if "Tipo de Ponto" in df:
        df = df.copy()
        df["Tipo de Ponto"] = df["Tipo de Ponto"].map(tr)
    return df


# ----- examples ----- #
def apply_example_ui() -> None:
    """Apply Design-tab widget values queued by an example. Must run before those widgets exist."""
    values = ss.pop("_example_ui", None)
    if not values:
        return
    for key, value in values.items():
        ss[key] = value


def example_process() -> None:
    temp, time_, conc, cat = ("Temperature"), ("Time"), ("Concentration"), \
        ("Catalyst")
    y1, y2 = ("Yield"), ("Impurity")
    factors = [ds.Factor(temp, 60, 90, "°C"), ds.Factor(time_, 10, 30, "min"), ds.Factor(conc, 1, 5, "%"),
               ds.Factor(cat, kind=ds.CATEGORICAL, levels=["A", "B"])]
    df, info = ds.build_design("bbd", factors, [y1, y2], center_points=3, seed=7)
    X = an.coded_data(df, factors)
    A, B, C, D = X.T
    cat_b = (D == 1).astype(float)
    rng = np.random.default_rng(42)
    df[y1] = np.round(80 + 6 * A + 3 * B - 2 * C + 2.5 * A * B - 5 * A ** 2 - 3 * B ** 2 - 1.5 * C ** 2
                      + 2.0 * cat_b + 1.5 * A * cat_b + rng.normal(0, 0.8, len(df)), 2)
    df[y2] = np.round(5 + 1.2 * A + 0.4 * B + 0.8 * C + 0.6 * A * C + 0.5 * A ** 2 - 0.7 * cat_b
                      + rng.normal(0, 0.2, len(df)), 2)
    ss.factors_df = ds.factors_to_frame(factors)
    ss.factors_version += 1
    ss._example_ui = {
        "exp_type": "Processo",
        "process_design_kind": "bbd",
        "cp_bbd": 3,
        "reps_bbd": 1,
        "plan_responses_input": f"{y1}, {y2}",
        "plan_randomize": True,
        "plan_seed": 7,
    }
    set_data(localize_types(df), factors, [y1, y2], info)
    # Impurity is a response to reduce. The generic default, Maximize, would search the wrong direction.
    ss.example_goals = {y1: "Maximizar", y2: "Minimizar"}


def example_mixture() -> None:
    # Cornell / Montgomery: yarn elongation, simplex-lattice {3,2} with replicates.
    names = [("Polyethylene"), ("Polystyrene"), ("Polypropylene")]
    resp = ("Elongation")
    factors = ds.mixture_factors(names, [0, 0, 0], [100, 100, 100], 100.0, "%")
    pts = {(1, 0, 0): [11.0, 12.4], (0.5, 0.5, 0): [15.0, 14.8, 16.1], (0, 1, 0): [8.8, 10.0],
           (0, 0.5, 0.5): [10.0, 9.7, 11.8], (0, 0, 1): [16.8, 16.0], (0.5, 0, 0.5): [17.7, 16.4, 16.6]}
    Z = np.array([p for p, ys in pts.items() for _ in ys], float)
    y = [v for ys in pts.values() for v in ys]
    df = ds.assemble_frame(Z, [mx.point_type(z) for z in Z], factors, [resp], None, True, 3)
    df[resp] = np.array(y)[df["Ordem Padrão"].to_numpy() - 1]
    info = ds.DesignInfo("mix_lattice", ("Simplex-lattice {3, 2} with replicates (Cornell)"), len(df))
    ss.mix_df = pd.DataFrame({"Nome": names, "Mínimo": [0.0, 0.0, 0.0], "Máximo": [100.0, 100.0, 100.0]})
    ss.mixproc_df = ss.mixproc_df.iloc[0:0].copy()
    ss.factors_version += 1
    ss._example_ui = {
        "exp_type": "Mistura",
        "mix_total": 100.0,
        "mix_unit": "%",
        "mixture_design_kind": "lattice",
        "mix_lattice_degree": 2,
        "plan_responses_input": resp,
        "plan_randomize": True,
        "plan_seed": 3,
    }
    set_data(localize_types(df), factors, [resp], info)


def example_combined() -> None:
    # Formulation (3 components) x cure temperature, simplex-centroid crossed with a 2-level factorial.
    names = [("Resin"), ("Hardener"), ("Filler")]
    resp = ("Hardness")
    factors = ds.mixture_factors(names, [40, 10, 0], [90, 60, 50], 100.0, "%")
    factors += [ds.Factor(("Cure temperature"), 80, 120, "°C")]
    df, info = mx.build_mixture_design("centroid", factors, [resp], augment=True, process_levels=2, seed=5)
    X = an.coded_data(df, factors)
    a, b, c, t = X.T
    rng = np.random.default_rng(11)
    df[resp] = np.round(60 * a + 75 * b + 50 * c + 40 * a * b - 20 * a * c + 15 * b * c
                        + t * (4 * a + 9 * b - 2 * c) + 12 * a * b * t + rng.normal(0, 0.8, len(df)), 2)
    ss.mix_df = pd.DataFrame({"Nome": names, "Mínimo": [40.0, 10.0, 0.0], "Máximo": [90.0, 60.0, 50.0]})
    ss.mixproc_df = pd.DataFrame({
        "Nome": [("Cure temperature")], "Unidade": ["°C"], "Tipo": ["Numérico"],
        "Mínimo (-1)": [80.0], "Máximo (+1)": [120.0], "Níveis (categóricos)": [""],
    })
    ss.factors_version += 1
    ss._example_ui = {
        "exp_type": "Mistura",
        "mix_total": 100.0,
        "mix_unit": "%",
        "mixture_design_kind": "centroid",
        "mix_augment": True,
        "mix_proc_lv": 2,
        "mix_reps": 1,
        "plan_responses_input": resp,
        "plan_randomize": True,
        "plan_seed": 5,
    }
    set_data(localize_types(df), factors, [resp], info)


def data_hash() -> int:
    cols = [f.name for f in ss.factors] + ss.responses + ([ss.block_col] if ss.block_col else [])
    return int(pd.util.hash_pandas_object(ss.data[cols].astype(str), index=False).sum())


def response_xy(resp: str):
    d = ss.data
    valid = d[resp].notna() & d[[f.name for f in ss.factors]].notna().all(axis=1)
    d = d[valid]
    run_order = d["Ordem Execução"].to_numpy() if "Ordem Execução" in d else np.arange(1, len(d) + 1)
    blocks = d[ss.block_col].astype(str).to_numpy() if ss.block_col else None
    return an.coded_data(d, ss.factors), pd.to_numeric(d[resp], errors="coerce").to_numpy(float), run_order, blocks


def n_coefs(factors, order) -> int:
    return model_matrix(np.zeros((1, len(factors))), candidate_terms(factors, order), factors,
                        uses_intercept(factors))[0].shape[1]


def default_order(Xc: np.ndarray, factors) -> str:
    n = len(Xc)
    if ds.is_combined(factors):
        for o in ("quadratic*linear", "quadratic+linear", "linear+linear"):
            if n > n_coefs(factors, o):
                return o
        return "linear+linear"
    if ds.is_mixture(factors):
        for o in ("quadratic", "linear"):
            if n > n_coefs(factors, o):
                return o
        return "linear"
    num = [i for i, f in enumerate(factors) if not f.is_categorical]
    levels = [len(np.unique(np.round(Xc[:, i], 6))) for i in num]
    if num and min(levels) >= 3 and n > n_coefs(factors, "quadratic"):
        return "quadratic"
    if len(factors) >= 2 and n > n_coefs(factors, "2fi"):
        return "2fi"
    return "linear"


def suggested_fit(resp: str):
    Xc, y, run_order, blocks = response_xy(resp)
    if len(y) < 3:
        return None
    cand = candidate_terms(ss.factors, default_order(Xc, ss.factors))
    terms = an.reduce_model(Xc, y, cand, ss.factors, blocks=blocks)
    return an.fit_model(Xc, y, terms, ss.factors, resp, run_order=run_order, blocks=blocks)


def current_fits():
    fits, auto_fitted = {}, []
    if ss.data is None or not ss.factors:
        return fits, auto_fitted
    try:
        h = data_hash()
    except KeyError:
        return fits, auto_fitted
    for r in ss.responses:
        if r in ss.fits and ss.fits[r][1] == h:
            fits[r] = ss.fits[r][0]
            continue
        try:
            f = suggested_fit(r)
        except ValueError:
            f = None
        if f is not None:
            fits[r] = f
            auto_fitted.append(r)
    return fits, auto_fitted


def _surface_response_picker(default_resp: str, key: str):
    """Response selector for Surface/Contour (and mixture analogues).

    Returns (fit, selected_response_name). Uses Analysis cache when present, else
    the same suggested-fit path as Optimization. Predictions stay block-averaged
    (factor effects estimated with the block in the model).
    """
    fits, auto_fitted = current_fits()
    if not fits:
        st.info(("No response has enough data for the plot."))
        return None, default_resp
    names = list(fits)
    if len(names) == 1:
        rsel = names[0]
    else:
        if key not in ss or ss[key] not in names:
            ss[key] = default_resp if default_resp in fits else names[0]
        rsel = st.selectbox(("Response on the plot"), names, key=key,
                            help=("Model for the chosen response (with block effect, if any)."))
    if rsel in auto_fitted:
        st.caption(("Using the suggested model for this response. Open it in section 1 to choose another model."))
    return fits[rsel], rsel


def render_evaluation(df: pd.DataFrame, factors, key: str, blocks=None) -> None:
    """Design evaluation for a chosen model: degrees of freedom, standard errors, VIF, power and FDS."""
    try:
        Xc = an.coded_data(df, factors)
    except ValueError as exc:
        st.warning(str(exc))
        return
    Xc = Xc[np.all(np.isfinite(Xc), axis=1)]
    orders = orders_for(factors)
    keys = list(orders)
    c = st.columns([2, 1, 1])
    ev_order_key, ev_snr_key, ev_alpha_key = f"ev_order_{key}", f"ev_snr_{key}", f"ev_alpha_{key}"
    _ensure_widget(ev_order_key, default_order(Xc, factors) if default_order(Xc, factors) in keys else keys[0])
    if ss[ev_order_key] not in keys:
        ss[ev_order_key] = keys[0]
    _ensure_widget(ev_snr_key, 2.0)
    _clamp_session_number(ev_snr_key, 0.25, 10.0, 2.0)
    _ensure_widget(ev_alpha_key, 0.05)
    _clamp_session_number(ev_alpha_key, 0.001, 0.2, 0.05)
    order = c[0].selectbox(("Model to evaluate"), keys,
                           format_func=lambda o: tr(orders[o]), key=ev_order_key)
    snr = c[1].number_input(("Effect to detect (in σ)"),
                            min_value=0.25, max_value=10.0, step=0.25, key=ev_snr_key,
                            help=("Response change caused by the term across the factor region (low to high for "
                                   "main effects), divided by the error standard deviation. 2 = effect twice the "
                                   "noise."))
    alpha = c[2].number_input("α", min_value=0.001, max_value=0.2, step=0.01, format="%.3f", key=ev_alpha_key)
    conv_labels = {"range": ("Change caused by the term across the region (A² = centre→edge)"),
                   "half": ("Previous convention: coefficient = effect/2 for every term")}
    convention = st.radio(("Effect definition for power"), list(conv_labels),
                          format_func=conv_labels.get, horizontal=True, key=f"ev_conv_{key}")
    try:
        e = ev.evaluate_design(Xc, factors, order, blocks, alpha, snr, convention)
    except (ValueError, np.linalg.LinAlgError) as exc:
        st.warning(str(exc))
        return
    m = st.columns(6)
    m[0].metric(("Runs"), e["n"])
    m[1].metric(("Coefficients"), e["p"])
    m[2].metric(("Residual df"), e["df_res"])
    m[3].metric(("Pure error df"), e["df_pe"])
    m[4].metric(("Lack-of-fit df"), max(e["df_lof"], 0))
    m[5].metric(("Max leverage"), f"{e['max_leverage']:.3f}")
    if np.isfinite(e["d_efficiency"]):
        st.caption((f"D-efficiency: {e['d_efficiency']:.1f}%"))
    table = e["table"]
    table = table[[c for c in table.columns if not table[c].isna().all()]]
    show_table(table)
    if "Poder (%)" in table:
        st.caption(("Power of the two-sided t test of each coefficient (noncentral t, σ = 1). 'Assumed coefficient' "
                     "is the β matching the chosen effect: main effects and interactions run from −1 to +1 "
                     "(β = effect/2); with the first definition, A² runs from 0 (centre) to 1 (edge), so β = effect."))
        if len(e["joint"]):
            st.markdown(("**Joint F test** (categorical factors with more than 2 levels)"))
            show_table(e["joint"])
            st.caption(("Noncentral F in the least favourable configuration: two levels differ by the chosen "
                         "effect and the others sit at the mean (operating-characteristic curve convention)."))
        low = table.loc[table["Poder (%)"] < 80, "Termo"].tolist()
        if low:
            st.warning((f"Power below 80% for: {', '.join(low)}. Consider more runs or replicates."))
        else:
            st.success(("Every term has power ≥ 80% for the chosen effect."))
    if e["df_res"] == 0:
        st.warning(("No degrees of freedom for error with this model: there will be no significance tests."))
    show(pl.fds_plot(e["fds"]), f"fds_{key}")
    explain("evaluation")


init_state()
# Apply queued / CLI projects before any widget with a session_state key is created
# (otherwise Streamlit raises StreamlitWidgetAlreadyInstantiatedError, e.g. on `lang`).
consume_pending_open()
apply_example_ui()
if not ss.cli_project_loaded:
    ss.cli_project_loaded = True
    cli = _cli_project_arg()
    if cli is not None and cli.is_file():
        try:
            open_project_bytes(cli.read_bytes(), path=str(cli.resolve()), name=cli.stem)
        except Exception as exc:  # noqa: BLE001
            ss.project_notices = [(f"Could not open {cli}: {exc}")]


def _render_recovery_gate() -> bool:
    """Inline recovery prompt (not a dialog). Returns True if the user must decide first."""
    if ss.get("base_data") is not None or ss.get("recovery_prompt_done"):
        return False
    info = sp.recovery_info()
    if info is None:
        ss.recovery_prompt_done = True
        return False
    age_min = max(1, int(round(float(info["age_s"]) / 60.0)))
    pname = info.get("project_name") or ("(unnamed)")
    st.warning((f"Automatic draft found: **{pname}** (~{age_min} min ago). "
        "The previous session dropped or the app was closed without saving."))
    # Stack the actions. A two-column row puts Discard under the mobile sidebar.
    if st.button(("Recover work"), type="primary", width="stretch",
                 key="recovery_yes"):
        try:
            raw = Path(info["path"]).read_bytes()
        except OSError as exc:
            ss.project_notices = [(f"Could not read draft: {exc}")]
            clear_recovery_snapshot()
            ss.recovery_prompt_done = True
            st.rerun()
        open_project_bytes(raw, name=info.get("project_name") or ("recovered"))
        ss.recovery_prompt_done = True
        if ss.get("base_data") is not None:
            ss.dirty = True
            ss["_recovery_last_write"] = None
            maybe_autosave_recovery()
        st.rerun()
    if st.button(("Discard draft"), width="stretch", key="recovery_no"):
        clear_recovery_snapshot()
        ss.recovery_prompt_done = True
        st.rerun()
    return True


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
def _reset_style() -> None:
    for k, v in sty.DEFAULT_STYLE.items():
        ss[f"sty_{k}"] = v


def style_panel() -> None:
    """Global chart appearance. Essentials stay visible; the rest live under Advanced
    (widgets still mount every run so sty_* keys persist). chart_editor() is separate.
    """
    with st.expander("🎨 " + ("Chart appearance"), expanded=False):
        st.caption(("Applies to every chart. For one chart, use ✏️ Edit chart below it."))

        # --- Essentials: high-impact palettes, significance colors, theme, export ---
        _palette_selectbox(("Contour / surface palette"),
                           sty.COLORSCALES, "sty_colorscale", kind="colorscale")
        _palette_selectbox(("Desirability palette"),
                           sty.COLORSCALES, "sty_desir_scale", kind="colorscale")
        _palette_selectbox(("Series palette (lines)"),
                           sty.PALETTES, "sty_palette", kind="qualitative")
        c = st.columns(2)
        c[0].color_picker(("Significant"), key="sty_sig_color")
        c[1].color_picker(("Not significant"), key="sty_ns_color")
        st.selectbox(("Theme"), sty.TEMPLATES, key="sty_template")
        st.markdown("**" + ("Export image (📷 icon)") + "**")
        c = st.columns(2)
        c[0].selectbox(("Format"), sty.EXPORT_FORMATS, key="sty_export_format")
        c[1].number_input(("Resolution (scale)"), 1, 6, key="sty_export_scale")
        st.markdown("**" + ("Fonts") + "**")
        st.caption(("Default sizes for every chart. Edit chart, under a figure, overrides one chart."))
        st.selectbox(("Font"), sty.FONTS, key="sty_font_family")
        c = st.columns(2)
        c[0].number_input(("Title: size"), 8, 40, key="sty_title_size")
        c[1].color_picker(("Title: color"), key="sty_title_color")
        c[0].number_input(("Axis titles: size"), 8, 36, key="sty_axis_title_size")
        c[1].color_picker(("Axis titles: color"), key="sty_axis_title_color")
        c[0].number_input(("Tick labels: size"), 6, 30, key="sty_tick_size")
        c[1].color_picker(("Tick labels: color"), key="sty_tick_color")
        c[0].number_input(("Other text: size"), 6, 30, key="sty_font_size")
        c[1].color_picker(("Other text: color"), key="sty_font_color")
        c = st.columns(2)
        c[0].checkbox(("Bold title"), key="sty_title_bold")
        c[1].checkbox(("Bold axis titles"), key="sty_axis_title_bold")
        st.button(("Reset appearance"), key="sty_reset", on_click=_reset_style,
                  width="stretch")

        # --- Advanced: same keys/defaults; nested expander stays collapsed by default ---
        with st.expander(("Advanced settings"), expanded=False):
            st.markdown("**" + ("Colors and palettes") + "**")
            st.checkbox(("Reverse palette"), key="sty_reverse_scale")
            st.checkbox(("Values on contour lines"), key="sty_contour_labels")
            c = st.columns(2)
            c[0].color_picker(("Design points"), key="sty_point_color")
            c[1].color_picker(("Reference lines"), key="sty_ref_color")
            st.markdown("**" + ("Axes, grid and background") + "**")
            c = st.columns(2)
            c[0].color_picker(("Axis color"), key="sty_axis_color")
            c[1].number_input(("Axis width"), 0, 6, key="sty_axis_width")
            c[0].checkbox(("Axis lines"), key="sty_show_axis_line")
            c[1].checkbox(("Frame (box)"), key="sty_mirror")
            c[0].checkbox(("Ticks outside"), key="sty_ticks_outside")
            c[1].checkbox(("Grid"), key="sty_grid")
            c[0].color_picker(("Grid color"), key="sty_grid_color")
            st.checkbox(("Custom background colors"), key="sty_custom_bg")
            c = st.columns(2)
            c[0].color_picker(("Plot area"), key="sty_plot_bg", disabled=not ss.sty_custom_bg)
            c[1].color_picker(("Outer background"), key="sty_paper_bg",
                               disabled=not ss.sty_custom_bg)
            st.markdown("**" + ("Lines and markers") + "**")
            c = st.columns(2)
            c[0].number_input(("Marker size"), 2, 30, key="sty_marker_size")
            c[1].number_input(("Line width"), 1, 10, key="sty_line_width")

        st.markdown(gd.text("chart_edit"))


# Boot gate: draft recovery. Do NOT st.stop() before the sidebar is mounted —
# it lives at the end of the script; stopping early hid the whole left menu.
_boot_blocked = _render_recovery_gate()

st.title("DoE Studio")
st.caption(("Design and analysis of experiments: factorials, Plackett-Burman, Box-Behnken, CCD, D-optimal, "
             "mixtures, ANOVA, response surfaces and optimization."))
st.divider()

# Sidebar chrome is rendered after the tabs (see end of file) so Project Save uses
# data already synced by the Data editor in the same run. Order: Project →
# Examples (collapsed) → Chart appearance (collapsed) → short workflow tip.

if _boot_blocked:
    # Keep the recovery buttons in the main area and hide the sidebar.
    # On a narrow screen the open sidebar covers Discard draft.
    st.markdown(
        "<style>section[data-testid='stSidebar'],"
        "[data-testid='stSidebarCollapsedControl']{display:none;}</style>",
        unsafe_allow_html=True,
    )
    st.info("Finish draft recovery to continue.")
    st.stop()

tab_plan, tab_data, tab_an, tab_opt, tab_rob, tab_help, tab_about = st.tabs(
    [("1. Design"), ("2. Data"), ("3. Analysis"),
     ("4. Optimization"),
     ("5. Robustness & Design Space"),
     ("📖 Guide"),
     ("ℹ️ About")])


# --------------------------------------------------------------------------- #
# 1. Planning
# --------------------------------------------------------------------------- #
def _plan_section(title: str, caption: str | None = None) -> None:
    """Consistent section heading (### + caption) used across Planning / Data / Analysis."""
    st.markdown(f"### {title}")
    if caption:
        st.caption(caption)


def preview_and_commit(build, factors, responses) -> None:
    try:
        preview, info = build()
    except ValueError as exc:
        st.error(str(exc))
        return
    preview = localize_types(preview)
    _plan_section(
        ("4. Preview and confirm"),
        ("Review the generated matrix. Confirm to send it to the Data tab, or download the lab spreadsheet."))
    st.info((f"**{info.name}**: {info.n_runs} runs."))
    for note in info.notes:
        st.warning(note)
    if info.alias:
        with st.expander(("Alias structure"), expanded=False):
            st.code("\n".join(info.alias))
            st.markdown(gd.text("alias"))
    st.dataframe(preview, column_config=labeled(preview), width="stretch", hide_index=True)
    explain("design_table", ("What does each column mean?"))
    with st.expander("📐 " + ("Design evaluation (power, VIF, prediction precision)"),
                     expanded=False):
        render_evaluation(preview, factors, f"plan_{info.kind}_{len(factors)}_{len(preview)}",
                          preview["Bloco"].astype(str).to_numpy() if "Bloco" in preview else None)
    b1, b2 = st.columns(2)
    if b1.button(("Use this design"), type="primary", width="stretch"):
        set_data(preview, factors, responses, info)
        st.success(("Design created. Go to the **2. Data** tab to type the results."))
    b2.download_button(("Download lab spreadsheet (Excel)"),
                       workbook(preview, factors, responses, info, "Bloco" if "Bloco" in preview else None),
                       ("design.xlsx"), width="stretch")


def common_options(errors: list[str], names: list[str]):
    # Stable keys: unkeyed widgets reset when conditional controls above appear/disappear.
    _ensure_widget("plan_responses_input", ("Yield"))
    _ensure_widget("plan_randomize", True)
    _ensure_widget("plan_seed", 1)
    resp_text = st.text_input(("Responses (comma separated)"),
                              key="plan_responses_input",
                              help=("What you will measure in each run (e.g. Yield, Purity, Cost)."))
    cr = st.columns(2)
    randomize = cr[0].checkbox(("Randomize run order"),
                               key="plan_randomize",
                               help=("Recommended: keeps time effects from being confused with the factors."))
    seed = int(cr[1].number_input(("Seed"), 0, 10 ** 6, key="plan_seed",
                                  disabled=not randomize,
                                  help=("Same seed = same random order (reproducible).")))
    responses = [r.strip() for r in resp_text.split(",") if r.strip()]
    if not responses:
        errors.append(("Type at least one response."))
    if set(responses) & set(names):
        errors.append(("Responses and factors cannot have the same name."))
    return responses, randomize, seed


def dopt_options(factors, orders: dict, default: str | None = None) -> dict:
    keys = list(orders)
    order_key = f"dopt_order_{keys[-1]}"
    if order_key not in ss:
        ss[order_key] = default if default in keys else keys[min(2, len(keys) - 1)]
    order = st.selectbox(("Model the design must estimate"), keys,
                         format_func=lambda o: tr(orders[o]), key=order_key)
    p = n_coefs(factors, order)
    c = st.columns(4)
    _ensure_widget("dopt_blocks", 1)
    n_blocks = int(c[3].number_input(("Blocks"), 1, 10, key="dopt_blocks",
                                     help=("Days, lots or equipment. The runs are chosen accounting for the block "
                                            "effect (each block adds 1 coefficient).")))
    p_min = p + n_blocks - 1
    n_key = f"dopt_n_{order}_{p_min}"
    _ensure_widget(n_key, p_min)
    # Keep value within the legal range when the minimum rises (more blocks / larger model).
    if ss[n_key] < p_min:
        ss[n_key] = p_min
    n_model = int(c[0].number_input(("Model points"), p_min, 10 * p_min, key=n_key,
                                    help=(f"Minimum = {p_min} (model coefficients"
                                           + (" + blocks)." if n_blocks > 1 else ")."))))
    _ensure_widget("dopt_lof", 5)
    _ensure_widget("dopt_rep", 5)
    n_lof = int(c[1].number_input(("Lack-of-fit points"), 0, 50, key="dopt_lof",
                                  help=("Extra points spread over the region, to test whether the model is "
                                         "adequate.")))
    n_rep = int(c[2].number_input(("Replicates"), 0, 50, key="dopt_rep",
                                  help=("Repeats of the most influential points, to estimate pure error.")))
    return dict(order=order, n_model=n_model, n_lof=n_lof, n_rep=n_rep, n_blocks=n_blocks)


def constraints_box(placeholder: str) -> list[str]:
    cons = st.text_area(("Constraints (optional, one per line)"),
                        key="dopt_cons", placeholder=placeholder,
                        help=("Use the factor/component names, numbers, + - * / and <= or >=. Actual units."))
    return [c for c in cons.splitlines() if c.strip()]


def render_process_planning() -> None:
    _plan_section(
        ("2. Factors"),
        ("Numeric: low (−1) and high (+1). Categorical: levels separated by semicolons (e.g. A; B; C). "
          "Use the buttons below the table to add or remove factors."))
    fac_key = f"factors_editor_{ss.factors_version}"
    fdf = _fixed_data_editor(
        "factors_df", key=fac_key,
        column_config=labeled(ss.factors_df, {
            "Nome": st.column_config.TextColumn(required=True),
            "Tipo": kind_column(KIND_OPTIONS[:2], required=True, default="Numérico"),
            "Mínimo (-1)": st.column_config.NumberColumn(format="%.6g"),
            "Máximo (+1)": st.column_config.NumberColumn(format="%.6g"),
            "Níveis (categóricos)": st.column_config.TextColumn(help=("Categorical factors only: A; B; C")),
        }),
    )
    _df_row_controls(
        "factors_df",
        add_label=("Add factor"),
        remove_label=("Remove last factor"),
        defaults={"Tipo": "Numérico"},
        min_rows=1,
        editor_key=fac_key,
    )
    explain("factors", ("How do I fill in the factors?"))
    errors: list[str] = []
    try:
        factors = ds.frame_to_factors(fdf)
    except ValueError as exc:
        errors.append(str(exc))
        factors = []
    names = [f.name for f in factors]
    k = len(factors)
    num = [f for f in factors if not f.is_categorical]
    if k == 0 and not errors:
        errors.append(("Add at least one factor."))
    if len(set(names)) != len(names):
        errors.append(("Factor names must be different."))
    if any(n in META_COLS for n in names):
        errors.append(("Reserved factor name."))

    _plan_section(
        ("3. Design and options"),
        ("Choose the design type and set fraction, blocks, center points, D-optimal options, etc."))
    c1, c2 = st.columns([1, 1])
    with c1:
        st.markdown("**" + ("Design type") + "**")
        _ensure_widget("process_design_kind", list(ds.DESIGN_TYPES)[0])
        kind = st.selectbox(("Design"), list(ds.DESIGN_TYPES),
                            format_func=lambda v: tr(ds.DESIGN_TYPES[v]), label_visibility="collapsed",
                            key="process_design_kind")
        with st.expander(("Which design should I choose?"), expanded=False):
            st.markdown(gd.text("design_choice"))

    opts: dict = {}
    with c2:
        st.markdown("**" + ("Options") + "**")
        if kind == "fullgen":
            st.caption(("Number of levels of each numeric factor (equally spaced between low and high)."))
            lc = st.columns(max(1, min(k, 4)))
            opts["levels"] = []
            for i, f in enumerate(factors):
                if f.is_categorical:
                    opts["levels"].append(2)
                    continue
                lk = f"lev_{i}"
                _ensure_widget(lk, 3)
                try:
                    ss[lk] = int(min(max(2, int(ss[lk])), 10))
                except (TypeError, ValueError):
                    ss[lk] = 3
                opts["levels"].append(int(lc[i % len(lc)].number_input(f.name, 2, 10, key=lk)))
        p_frac = 0
        if kind == "frac":
            options = ds.fractional_options(k)
            if not options:
                errors.append(("Fractional factorial is available for 3 to 10 factors."))
            else:
                roman = {3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII"}
                p = st.selectbox(("Fraction"), options, key=f"frac_p_{k}",
                                 format_func=lambda o: (f"2^({k}-{o[0]}) = {o[1]} runs, resolution {roman.get(o[2], o[2])}"))
                opts["fraction_p"] = p_frac = p[0]
        if kind == "pb" and not 2 <= k <= 23:
            errors.append(("Plackett-Burman is available for 2 to 23 factors."))
        if kind == "bbd" and not 3 <= len(num) <= 10:
            errors.append(("Box-Behnken needs 3 to 10 numeric factors."))
        if kind == "ccd":
            if not 2 <= len(num) <= 8:
                errors.append(("CCD is available for 2 to 8 numeric factors."))
            _ensure_widget("ccd_type", list(ds.CCD_TYPES)[0])
            opts["ccd_type"] = st.radio(("CCD type"), list(ds.CCD_TYPES),
                                        format_func=lambda v: tr(ds.CCD_TYPES[v]), key="ccd_type")
        if kind == "dopt":
            if factors:
                opts.update(dopt_options(factors, MODEL_ORDERS))
            opts["constraints"] = constraints_box(("Temperature + 2*Time <= 150\nTime >= 0.2*Temperature"))
        else:
            default_cp = {"bbd": 3, "ccd": 6 if len(num) > 2 else 5}.get(kind, 0)
            cc = st.columns(2)
            cp_key, rep_key = f"cp_{kind}", f"reps_{kind}"
            _ensure_widget(cp_key, default_cp)
            _ensure_widget(rep_key, 1)
            opts["center_points"] = int(cc[0].number_input(
                ("Center points"), 0, 30, key=cp_key, disabled=not num,
                help=("Repeats at the center: estimate pure error and test curvature.")))
            opts["replicates"] = int(cc[1].number_input(
                ("Design replicates"), 1, 10, key=rep_key,
                help=("Repeats every run (except center points).")))
            bo = ds.block_options(kind, len(num) if kind in ("ccd", "bbd") else k, p_frac)
            bc = st.columns(2)
            if len(bo) > 1:
                opts["n_blocks"] = bc[0].selectbox(
                    ("Blocks"), bo, key=f"blocks_{kind}",
                    help=("Factorials: blocks by confounding high-order interactions. "
                           "CCD: factorial part and axial points in separate blocks. "
                           "Box-Behnken: orthogonal blocks when the factor count allows it "
                           "(4 factors → 3 blocks; 5 factors → 2 blocks)."))
            elif kind == "bbd" and len(num) == 3:
                bc[0].caption(("Box-Behnken with 3 factors cannot be orthogonally blocked. "
                                "With replicates > 1, tick “Each replicate is a block”."))
            if opts["replicates"] > 1:
                opts["blocks_by_replicate"] = bc[1].checkbox(("Each replicate is a block"),
                                                             key=f"rep_blk_{kind}")
        responses, randomize, seed = common_options(errors, names)

    for e in errors:
        st.error(e)
    if errors:
        return

    def build():
        if kind == "dopt":
            return od.build_d_optimal(factors, responses, randomize=randomize, seed=seed, **opts)
        return ds.build_design(kind, factors, responses, randomize=randomize, seed=seed, **opts)

    preview_and_commit(build, factors, responses)


def render_mixture_planning() -> None:
    _plan_section(
        ("2. Components and factors"),
        ("Define the mixture components and, if any, process factors (temperature, cure, etc.)."))
    st.markdown("**" + ("Mixture components") + "**")
    st.caption(("Minimum and maximum in the same units as the total (e.g. % or g). "
                 "Use the buttons below to add or remove components."))
    mix_key = f"mix_editor_{ss.factors_version}"
    mdf = _fixed_data_editor(
        "mix_df", key=mix_key,
        column_config=labeled(ss.mix_df, {
            "Nome": st.column_config.TextColumn(required=True),
            "Mínimo": st.column_config.NumberColumn(format="%.6g"),
            "Máximo": st.column_config.NumberColumn(format="%.6g"),
        }),
    )
    _df_row_controls(
        "mix_df",
        add_label=("Add component"),
        remove_label=("Remove last component"),
        defaults={"Mínimo": 0.0, "Máximo": 100.0},
        min_rows=2,
        editor_key=mix_key,
    )
    tc = st.columns(2)
    _ensure_widget("mix_total", 100.0)
    _ensure_widget("mix_unit", "%")
    total = tc[0].number_input(("Mixture total"), 0.0001, 1e9, format="%.6g",
                               key="mix_total",
                               help=("E.g. 100 (%), 1 (fraction) or the total mass in grams."))
    unit = tc[1].text_input(("Unit"), key="mix_unit")
    errors: list[str] = []
    m = mdf.dropna(subset=["Nome"])
    m = m[m["Nome"].astype(str).str.strip() != ""]
    mix_f = []
    try:
        mix_f = ds.mixture_factors(list(m["Nome"].astype(str).str.strip()), m["Mínimo"].fillna(0),
                                   m["Máximo"].fillna(total), total, unit)
    except ValueError as exc:
        errors.append(str(exc))

    st.markdown("**" + ("Process factors (optional)") + "**")
    st.caption(("Variables outside the formulation (e.g. temperature). Leave empty for mixture-only."))
    mixproc_key = f"mixproc_editor_{ss.factors_version}"
    pdf = _fixed_data_editor(
        "mixproc_df", key=mixproc_key,
        column_config=labeled(ss.mixproc_df, {
            "Nome": st.column_config.TextColumn(required=True),
            "Tipo": kind_column(KIND_OPTIONS[:2], default="Numérico"),
            "Mínimo (-1)": st.column_config.NumberColumn(format="%.6g"),
            "Máximo (+1)": st.column_config.NumberColumn(format="%.6g"),
            "Níveis (categóricos)": st.column_config.TextColumn(help=("Categorical factors only: A; B; C")),
        }),
    )
    _df_row_controls(
        "mixproc_df",
        add_label=("Add process factor"),
        remove_label=("Remove last factor"),
        defaults={"Tipo": "Numérico"},
        min_rows=0,
        editor_key=mixproc_key,
    )
    proc_f = []
    try:
        proc_f = ds.frame_to_factors(pdf.assign(Tipo=pdf["Tipo"].fillna("Numérico")))
    except ValueError as exc:
        errors.append(str(exc))
    factors = mix_f + proc_f
    combined = bool(mix_f) and bool(proc_f)
    names = [f.name for f in factors]
    if len(set(names)) != len(names):
        errors.append(("Component and factor names must be different."))
    if any(n in META_COLS for n in names):
        errors.append(("Reserved factor name."))

    _plan_section(
        ("3. Design and options"),
        ("Lattice, simplex centroid or D-optimal / extreme vertices, with options for the chosen type."))
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**" + ("Design type") + "**")
        _ensure_widget("mixture_design_kind", list(mx.MIXTURE_DESIGNS)[0])
        kind = st.selectbox(("Mixture design"), list(mx.MIXTURE_DESIGNS),
                            key="mixture_design_kind",
                            format_func=lambda v: tr(mx.MIXTURE_DESIGNS[v]), label_visibility="collapsed")
        if mix_f and mx.is_constrained(mix_f) and kind != "dopt":
            st.warning(("An upper bound constrains the region: use **D-optimal / extreme vertices**."))
        with st.expander(("Which mixture design should I choose?"),
                         expanded=False):
            st.markdown(gd.text("mixture_choice"))
    opts: dict = {}
    with c2:
        st.markdown("**" + ("Options") + "**")
        if kind == "lattice":
            _ensure_widget("mix_lattice_degree", 2)
            opts["degree"] = int(st.selectbox(("Lattice degree (m)"), [2, 3, 4],
                                              key="mix_lattice_degree"))
        if kind in ("lattice", "centroid"):
            _ensure_widget("mix_augment", True)
            opts["augment"] = st.checkbox(("Augment with axial points and centroid"), key="mix_augment")
            if combined:
                _ensure_widget("mix_proc_lv", 2)
                opts["process_levels"] = int(st.radio(
                    ("Levels of the numeric process factors"), [2, 3],
                    horizontal=True, key="mix_proc_lv",
                    help=("2 levels estimate linear process effects; 3 levels allow curvature.")))
            rc = st.columns(2)
            _ensure_widget("mix_reps", 1)
            opts["replicates"] = int(rc[0].number_input(("Replicates"), 1, 10, key="mix_reps"))
            if opts["replicates"] > 1:
                opts["blocks_by_replicate"] = rc[1].checkbox(("Each replicate is a block"),
                                                             key="mix_rep_blk")
        if kind == "dopt" and mix_f:
            opts.update(dopt_options(factors, orders_for(factors), "quadratic+linear" if combined else None))
            opts["constraints"] = constraints_box(
                f"{mix_f[0].name} + {mix_f[1].name} <= 80" + (f"\n{proc_f[0].name} <= 100" if combined else ""))
        responses, randomize, seed = common_options(errors, names)

    for e in errors:
        st.error(e)
    if errors or not mix_f:
        return
    preview_and_commit(lambda: mx.build_mixture_design(kind, factors, responses, randomize=randomize, seed=seed,
                                                       **opts), factors, responses)


with tab_plan:
    _plan_section(
        ("1. Experiment type"),
        ("Process: independent factors. Mixture: components that add up to a fixed total."))
    exp = st.radio(("Experiment type"), ["Processo", "Mistura"], horizontal=True,
                   key="exp_type",
                   format_func={"Processo": ("Process (independent factors)"),
                                "Mistura": ("Mixture (components add up to a fixed total)")}.get,
                   label_visibility="collapsed")
    if exp == "Processo":
        render_process_planning()
    else:
        render_mixture_planning()


# --------------------------------------------------------------------------- #
# 2. Data
# --------------------------------------------------------------------------- #
def column_config_ui() -> None:
    cols = [c for c in ss.base_data.columns if c not in META_COLS]
    numeric = [c for c in cols if pd.api.types.is_numeric_dtype(ss.base_data[c])]
    fac_sel = st.multiselect(("Columns that are factors / components"),
                             cols, default=[f.name for f in ss.factors if f.name in cols])
    resp_sel = st.multiselect(("Columns that are responses"),
                              [c for c in numeric if c not in fac_sel],
                              default=[r for r in ss.responses if r in numeric and r not in fac_sel])
    blk_opts = [NO_BLOCK] + [c for c in ss.base_data.columns if c not in fac_sel and c not in resp_sel]
    blk = st.selectbox(("Block column"), blk_opts,
                       index=blk_opts.index(ss.block_col) if ss.block_col in blk_opts else 0,
                       format_func=lambda v: ("(none)") if v == NO_BLOCK else tr(v))
    known = {f.name: f for f in ss.factors}

    def kind_of(c):
        if c in known:
            return {ds.CATEGORICAL: "Categórico", ds.MIXTURE: "Mistura"}.get(known[c].kind, "Numérico")
        return "Numérico" if c in numeric else "Categórico"

    def levels_of(c):
        if c in known and known[c].is_categorical:
            return "; ".join(known[c].levels)
        if kind_of(c) == "Categórico":
            return "; ".join(sorted({ds.label_str(v) for v in ss.base_data[c].dropna()}))
        return ""

    def lim(c, which):
        if kind_of(c) == "Categórico":
            return np.nan
        if c in known and not known[c].is_categorical:
            return known[c].low if which == 0 else known[c].high
        s = pd.to_numeric(ss.base_data[c], errors="coerce")
        return float(s.min() if which == 0 else s.max())

    fac_sig = f"{ss.editor_version}|{'|'.join(fac_sel)}"

    def _ranges_factory() -> pd.DataFrame:
        return pd.DataFrame({
            "Nome": fac_sel,
            "Unidade": [known[c].unit if c in known else "" for c in fac_sel],
            "Tipo": [kind_of(c) for c in fac_sel],
            "Mínimo (-1)": [lim(c, 0) for c in fac_sel],
            "Máximo (+1)": [lim(c, 1) for c in fac_sel],
            "Níveis (categóricos)": [levels_of(c) for c in fac_sel],
        })

    # Recreate only when columns/factors change — not on every cell blur.
    if ss.get("_ranges_sig") != fac_sig:
        ss["_ranges_sig"] = fac_sig
        ss["_ranges_df"] = _ranges_factory()
    rng_df = _session_df("_ranges_df", _ranges_factory)
    st.caption(("**Numeric**: low/high are the -1/+1 levels used for coding (in a circumscribed CCD, use the "
                 "factorial levels). **Categorical**: levels separated by semicolons. **Mixture**: components that "
                 "add up to a fixed total; low/high are the limits of each component."))
    rng_ed = st.data_editor(
        rng_df, num_rows="fixed", key=f"ranges_ed_{fac_sig}", disabled=["Nome"], hide_index=True,
        width="stretch", column_config=labeled(rng_df, {"Tipo": kind_column()}))
    ss["_ranges_df"] = rng_ed
    mix_rows = rng_ed[rng_ed["Tipo"] == "Mistura"]["Nome"].tolist()
    total = None
    if mix_rows:
        sums = ss.base_data[mix_rows].apply(pd.to_numeric, errors="coerce").sum(axis=1)
        default_total = float(ds.mixture_total(ss.factors)) if ds.is_mixture(ss.factors) else float(sums.median())
        total = st.number_input(("Mixture total"), 0.0001, 1e9, default_total, format="%.6g")
    if st.button(("Apply settings"), type="primary"):
        try:
            new_f = ds.frame_to_all_factors(rng_ed, total)
            base = ss.base_data.copy()
            for f in new_f:
                if f.is_categorical:
                    base[f.name] = base[f.name].map(lambda v: v if pd.isna(v) else ds.label_str(v))
            ss.base_data = base
            ss.factors, ss.responses = new_f, resp_sel
            ss.block_col = None if blk == NO_BLOCK else blk
            ss.fits, ss.opt_result = {}, None
            ss.editor_version += 1
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def default_rich_order(factors) -> str:
    if ds.is_combined(factors):
        return "quadratic*linear"
    return "special_cubic" if ds.is_mixture(factors) else "quadratic"


def render_augment() -> None:
    factors = ss.factors
    d = ss.data
    valid = d[[f.name for f in factors]].notna().all(axis=1)
    try:
        Xc = an.coded_data(d[valid], factors)
    except ValueError as exc:
        st.error(str(exc))
        return
    st.markdown(("Use it when the results show that the design is not enough: curvature (significant lack of fit), "
                  "aliased effects or low precision. The runs already made are kept and the new ones appear at the "
                  "end of the table, with empty responses."))
    explain("augment")
    method = st.selectbox(("Augmentation method"), ag.methods_for(factors),
                          format_func=lambda v: tr(ag.AUGMENT_METHODS[v]), key="aug_method")
    opts: dict = {}
    if method == "dopt":
        orders = orders_for(factors)
        keys = list(orders)
        _ensure_widget("aug_order", default_rich_order(factors) if default_rich_order(factors) in keys else keys[0])
        if ss.aug_order not in keys:
            ss.aug_order = keys[0]
        order = st.selectbox(("Model you want to be able to estimate"),
                             keys, format_func=lambda o: tr(orders[o]), key="aug_order")
        p = n_coefs(factors, order)
        F0 = model_matrix(Xc, candidate_terms(factors, order), factors, uses_intercept(factors))[0]
        r0 = int(np.linalg.matrix_rank(F0)) if len(F0) else 0
        suggested = max(2, p - r0 + 2)
        # Large models (many categoricals / high order) can need >200 new runs; keep the cap above the suggestion.
        n_max = max(200, suggested)
        n_key = f"aug_n_{order}"
        if n_key in ss:
            try:
                ss[n_key] = int(min(max(1, int(ss[n_key])), n_max))
            except (TypeError, ValueError):
                ss[n_key] = suggested
        else:
            ss[n_key] = suggested
        opts["n_new"] = int(st.number_input(("Number of new runs"), 1, n_max,
                                            key=n_key))
        st.caption((f"The model has {p} coefficients and the current runs can estimate {r0}. Suggestion: "
                     f"{suggested} runs (a few more than the minimum give degrees of freedom for error)."))
        opts["order"] = order
        cons = st.text_area(("Constraints (optional, one per line)"),
                            key="aug_cons", help=("Same format as the D-optimal design, in actual units."))
        opts["constraints"] = [c for c in cons.splitlines() if c.strip()]
    elif method == "axial":
        _ensure_widget("aug_alpha", "face")
        opts["alpha"] = st.radio(
            ("Axial distance"), ["face", "rotatable"], horizontal=True, key="aug_alpha",
            format_func={"face": ("Face-centered (alpha = 1, inside the limits)"),
                         "rotatable": ("Rotatable (outside the limits)")}.get)
        _ensure_widget("aug_cp", 2)
        if ss.aug_cp < 0 or ss.aug_cp > 20:
            ss.aug_cp = 2
        opts["n_center"] = int(st.number_input(("Additional center points"), 0, 20,
                                               key="aug_cp"))
    elif method == "foldover":
        fold_opts = [None] + [i for i, f in enumerate(factors)
                              if f.kind == ds.NUMERIC or (f.is_categorical and len(f.levels) == 2)]
        if "aug_fold" in ss and ss.aug_fold not in fold_opts:
            del ss["aug_fold"]
        opts["fold"] = st.selectbox(("Mirror"), fold_opts, key="aug_fold", format_func=lambda i: (
            ("All factors (full fold-over)") if i is None
            else (f"Only {factors[i].name}")))
    elif method == "center":
        _ensure_widget("aug_nc", 3)
        if ss.aug_nc < 1 or ss.aug_nc > 20:
            ss.aug_nc = 3
        opts["n_center"] = int(st.number_input(("Number of points per categorical combination"), 1, 20,
                                               key="aug_nc"))
    _ensure_widget("aug_block", True)
    new_block = st.checkbox(("New runs in a new block"), key="aug_block",
                            help=("Recommended: runs made at another time may be shifted (day, raw-material lot). "
                                   "The block removes this effect from the analysis."))
    # aug_go is not written into project files (see doe.project._UI_STATE_SKIP_KEYS).
    # Clearing it before the widget is created also drops a real click.
    if st.button(("Generate new runs"), key="aug_go"):
        try:
            blocks = d.loc[valid, ss.block_col].astype(str).to_numpy() if ss.block_col else None
            X, types, notes = ag.augment(method, Xc, factors, blocks=blocks, new_block=new_block, seed=len(d), **opts)
            ss.aug_preview = (X, [tr(t) for t in types], notes, new_block)
        except ValueError as exc:
            ss.aug_preview = None
            st.error(str(exc))
    if ss.aug_preview is None:
        return
    X, types, notes, nb = ss.aug_preview
    if len(X) == 0 or X.shape[1] != len(factors):
        return
    for note in notes:
        st.info(note)
    prev = ds.coded_to_frame(X, factors)
    prev.insert(0, "Tipo de Ponto", types)
    st.markdown((f"**{len(X)} new runs**")
                + ((" (new block)") if nb else ""))
    st.dataframe(prev, column_config=labeled(prev), width="stretch", hide_index=True)
    if st.button(("Add to the design"), type="primary", key="aug_add"):
        out, bcol = ag.append_runs(ss.data, X, types, factors, ss.responses, ss.block_col, nb, seed=len(d))
        info = ss.design_info
        if info is not None:
            info = ds.DesignInfo(info.kind, info.name + (f" + {len(X)} augmentation runs"),
                                 len(out), info.notes + notes, info.alias)
        set_data(out, factors, ss.responses, info, bcol)
        st.rerun()


def _apply_data_upload(up) -> None:
    """Import Excel/CSV into session (same semantics as before; presentation-agnostic)."""
    if up is None or ss.get("upload_id") == (up.name, up.size):
        return
    try:
        df_up, f_up, r_up, b_up = read_upload(up)
        set_data(df_up, f_up, r_up, block_col=b_up)
        ss.upload_id = (up.name, up.size)
        st.rerun()
    except Exception as exc:  # noqa: BLE001
        st.error((f"Could not read the file: {exc}"))


def _data_matrix_summary(df: pd.DataFrame) -> None:
    """Compact, unambiguous counts only (rows / response columns / empty response cells)."""
    resp_cols = [r for r in ss.responses if r in df.columns]
    n_runs = len(df)
    n_resp = len(resp_cols)
    n_empty = int(sum(int(df[r].isna().sum()) for r in resp_cols)) if resp_cols else 0
    m = st.columns(3)
    m[0].metric(("Runs"), n_runs)
    m[1].metric(("Responses"), n_resp)
    m[2].metric(("Empty response cells"), n_empty)
    if resp_cols:
        st.caption(
            ("Per response (filled / runs): ")
            + " | ".join(f"{r}: {int(df[r].notna().sum())}/{n_runs}" for r in resp_cols))


def _data_import_config_panel(*, expanded: bool) -> None:
    """Import, column roles and add-response — collapsed when the matrix is already configured."""
    with st.expander("📥 " + ("Import and configure"), expanded=expanded):
        st.caption(("Import Excel/CSV, set factors/responses/blocks, or add a response column."))
        up = st.file_uploader(
            ("Import spreadsheet (Excel generated here, or any Excel/CSV with factors and responses "
              "in columns)"),
            type=["xlsx", "xls", "csv"], key="data_uploader")
        _apply_data_upload(up)
        if ss.base_data is not None:
            st.markdown("**" + ("Configure columns") + "**")
            column_config_ui()
            st.markdown("**" + ("Add a response column") + "**")
            ac = st.columns([3, 1])
            new_resp = ac[0].text_input(("Name of the new response"),
                                        placeholder=("e.g. Viscosity"),
                                        key="new_resp_name", label_visibility="collapsed")
            if ac[1].button(("Add"), key="add_resp_btn") and new_resp.strip() \
                    and new_resp.strip() not in ss.data.columns:
                base = ss.data.copy()
                base[new_resp.strip()] = np.nan
                set_data(base, ss.factors, ss.responses + [new_resp.strip()], ss.design_info, ss.block_col)
                st.rerun()


with tab_data:
    if ss.base_data is None:
        _plan_section(
            ("Experimental data"),
            ("Generate a design in tab 1, import a spreadsheet or load an example from the sidebar."))
        up = st.file_uploader(
            ("Import spreadsheet (Excel generated here, or any Excel/CSV with factors and responses "
              "in columns)"),
            type=["xlsx", "xls", "csv"], key="data_uploader")
        _apply_data_upload(up)
        st.info(("There is no data matrix in this session yet."))
    else:
        need_config = not ss.factors or not ss.responses
        _data_import_config_panel(expanded=need_config)

        _plan_section(
            ("Experimental matrix"),
            ("Type or paste (Ctrl+V) results into the response columns. "
              "Runs with an empty response are skipped in the analysis."))
        n_rows = len(ss.base_data)
        editor_h = max(480, min(920, 38 * (n_rows + 1) + 3))
        ss.data = st.data_editor(
            ss.base_data, num_rows="fixed", key=f"data_editor_{ss.editor_version}",
            width="stretch", hide_index=True,
            disabled=[c for c in ("Ordem Padrão", "Tipo de Ponto") if c in ss.base_data.columns],
            height=editor_h, column_config=labeled(ss.base_data),
        )
        # Keep base_data in sync with edits so Save / reopen do not restore the pre-edit table.
        if ss.base_data is None or not ss.data.equals(ss.base_data):
            if ss.base_data is not None and not ss.data.equals(ss.base_data):
                mark_dirty()
            ss.base_data = ss.data.copy()
        data_fp = str(pd.util.hash_pandas_object(ss.data, index=True).sum())
        if ss.get("_data_fp") not in (None, data_fp):
            mark_dirty()
        ss._data_fp = data_fp

        _data_matrix_summary(ss.data)
        explain("data", ("How do I fill in the data?"))
        mix_names = [ss.factors[i].name for i in ds.mixture_idx(ss.factors)]
        if ds.is_mixture(ss.factors) and all(n in ss.data for n in mix_names):
            sums = ss.data[mix_names].apply(pd.to_numeric, errors="coerce").sum(axis=1)
            total = ds.mixture_total(ss.factors)
            if (np.abs(sums - total) > 1e-6 * max(1, total)).any():
                st.warning((f"Some runs have component sums different from the total ({total:g})."))
        if ss.factors:
            with st.expander(("Augment the design (add runs)"),
                             expanded=False):
                render_augment()
            with st.expander("📐 " + ("Evaluate the current design (power, VIF, FDS)"),
                             expanded=False):
                ok = ss.data[[f.name for f in ss.factors]].notna().all(axis=1)
                render_evaluation(ss.data[ok], ss.factors, f"data_{ss.editor_version}",
                                  ss.data.loc[ok, ss.block_col].astype(str).to_numpy() if ss.block_col else None)


# --------------------------------------------------------------------------- #
# 3. Analysis
# --------------------------------------------------------------------------- #

def reference_widgets(factors, exclude, fit, key: str, base: np.ndarray | None = None) -> np.ndarray:
    """Widgets to choose the fixed values of the factors that are not on the plot axes."""
    ref = (fit.reference() if base is None else base).copy()
    others = [v for v in range(len(factors)) if v not in exclude]
    if not others:
        return ref
    st.caption(("Fixed values of the other factors:"))
    oc = st.columns(min(len(others), 4))
    lo, hi = fit.coded_range
    for n, v in enumerate(others):
        f = factors[v]
        col = oc[n % len(oc)]
        if f.is_categorical:
            opts = list(range(len(f.levels)))
            wkey = f"{key}_cat_{v}"
            if wkey in ss:
                try:
                    ss[wkey] = int(ss[wkey]) if int(ss[wkey]) in opts else 0
                except (TypeError, ValueError):
                    ss[wkey] = 0
            ref[v] = col.selectbox(f.name, opts, format_func=lambda i, f=f: f.levels[i], key=wkey)
        else:
            rlo, rhi = float(f.to_real(lo[v])), float(f.to_real(hi[v]))
            default = float(min(max(rlo, f.to_real(ref[v])), rhi)) if rhi >= rlo else rlo
            wkey = f"{key}_num_{v}"
            _clamp_session_number(wkey, rlo, rhi, default)
            val = col.slider(f.name, min_value=min(rlo, rhi), max_value=max(rlo, rhi), key=wkey)
            ref[v] = f.to_coded(val)
    if fit.mixture:
        fixed = sum(ref[v] for v in others if factors[v].kind == ds.MIXTURE)
        if fixed >= 1:
            st.error(("The fixed components add up to the total: there is no room left for the others."))
    return ref


VERTICES = ("Top vertex", "Left vertex", "Right vertex")


def vertex_selectors(factors, mix, key: str) -> tuple:
    sc = st.columns(3)
    comps = []
    for n in range(3):
        avail = [v for v in mix if v not in comps]
        comps.append(sc[n].selectbox(VERTICES[n], avail, index=0, format_func=lambda v: factors[v].name,
                                     key=f"{key}_comp_{n}"))
    return tuple(comps)


def mixture_plot_tab(fit, factors, key: str):
    mix = ds.mixture_idx(factors)
    if len(mix) == 2:
        ref = reference_widgets(factors, mix, fit, key)
        show(pl.binary_mixture_plot(fit, mix[0], mix[1], ref), f"{key}_binary_{fit.response}")
        return None
    comps = vertex_selectors(factors, mix, key)
    ref = reference_widgets(factors, comps, fit, key)
    return comps, ref


def blend_selector(fit, factors, key: str) -> np.ndarray:
    """Reference point with the mixture fixed at a chosen blend (process factors at their reference)."""
    mix = ds.mixture_idx(factors)
    ref = fit.reference().copy()
    blends = np.unique(np.round(fit.Xc[:, mix], 9), axis=0)
    options = [None] + list(range(len(blends)))

    def label(o):
        z = ref[mix] if o is None else blends[o]
        txt = ", ".join(f"{factors[v].name} {factors[v].to_real(zv):.4g}" for v, zv in zip(mix, z))
        return (("Average blend of the design: ") if o is None else "") + txt

    sel = st.selectbox(("Fixed blend"), options, format_func=label, key=f"{key}_blend")
    if sel is not None:
        ref[mix] = blends[sel]
    return ref


ANALYSIS_TABS = {
    "anova": "ANOVA & coefficients", "eq": "Equations",
    "pareto": "Pareto", "halfnormal": "Half-normal",
    "main": "Main effects", "inter": "Interactions",
    "surface": "Surface / Contour", "perturb": "Perturbation",
    "mixplot": "Contour / Surface", "cox": "Cox trace",
    "process": "Process", "resid": "Residuals", "boxcox": "Box-Cox",
    "pred": "Prediction",
}

# Presentation groups only — keys and tab bodies are unchanged.
_ANALYSIS_SUMMARY_KEYS = ("anova", "eq")
_ANALYSIS_EFFECT_KEYS_PROCESS = ("pareto", "halfnormal", "main", "inter", "surface", "perturb")
_ANALYSIS_EFFECT_KEYS_MIXTURE = ("pareto", "mixplot", "cox")  # + optional "process"
_ANALYSIS_DIAG_KEYS = ("resid", "boxcox", "pred")


def render_analysis() -> None:
    if ss.data is None or not ss.factors or not ss.responses:
        st.info(("First generate/import the data and configure factors and responses (tab 2)."))
        return
    factors = ss.factors
    k = len(factors)
    mixture = ds.is_mixture(factors)

    # ----- 1. Model configuration (scientific controls stay visible) ----- #
    _plan_section(
        ("1. Model configuration"),
        ("Choose the response, model family, transform and α. Automatic reduction and the term list remain "
          "optional."))
    c1, c2, c3, c4 = st.columns(4)
    if not ss.responses:
        return
    if ss.get("analysis_response") not in ss.responses:
        ss.analysis_response = ss.responses[0]
    resp = c1.selectbox(("Response"), ss.responses, key="analysis_response",
                        help=("Each response has its own model, plots and diagnostics. "
                               "Switch here to analyse another one."))
    try:
        Xc, y, run_order, blocks = response_xy(resp)
    except ValueError as exc:
        st.error(str(exc))
        return
    if len(y) < 3:
        st.warning((f"Response **{resp}** has only {len(y)} values filled in."))
        return
    orders_map = orders_for(factors)
    orders = list(orders_map)
    saved = ss.analysis_settings.get(resp)
    order_key = f"order_{resp}_{mixture}"
    _ensure_widget(order_key, saved["order"] if saved and saved.get("order") in orders
                   else default_order(Xc, factors))
    _ensure_widget(f"tr_{resp}", saved["transform"] if saved and saved.get("transform") in an.TRANSFORMS
                   else list(an.TRANSFORMS)[0])
    alpha_key = f"alpha_{resp}"
    _ensure_widget(alpha_key, float(saved["alpha"]) if saved else 0.05)
    try:
        ss[alpha_key] = float(min(max(0.001, float(ss[alpha_key])), 0.2))
    except (TypeError, ValueError):
        ss[alpha_key] = 0.05
    _ensure_widget(f"auto_{resp}", bool(saved["auto"]) if saved else False)
    order = c2.selectbox(("Model"), orders,
                         format_func=lambda o: tr(orders_map[o]), key=order_key,
                         help=("Linear: main effects only. 2FI: + interactions. Quadratic: + curvature "
                                "(response surface). Start with the suggested one."))
    transform = c3.selectbox(("Response transform"), list(an.TRANSFORMS),
                             format_func=tr, key=f"tr_{resp}",
                             help=("Use ln/log when the variance grows with the response (funnel-shaped "
                                    "residuals). See the Box-Cox tab."))
    # No value= alongside key= (session already seeded by _ensure_widget / project restore).
    alpha = c4.number_input(("Significance level (α)"),
                            min_value=0.001, max_value=0.2, step=0.01, format="%.3f", key=alpha_key,
                            help=("Accepted probability of declaring an effect that does not "
                                   "exist. 0.05 is the standard."))
    auto = st.checkbox(("Remove non-significant terms automatically (keeping hierarchy)"), key=f"auto_{resp}")

    cand = candidate_terms(factors, order)
    try:
        labels = {an.term_display(t, factors): t for t in cand}
        terms_key = f"terms_{resp}"
        # Seed the term multiselect once from the saved model (or a fresh suggestion).
        if terms_key not in ss:
            if auto:
                seed_terms = an.reduce_model(Xc, y, cand, factors, transform, alpha, blocks=blocks)
            elif (saved and saved.get("order") == order and saved.get("transform") == transform
                  and not saved.get("auto")):
                cand_set = set(map(tuple, cand))
                seed_terms = [tuple(t) for t in saved["terms"] if tuple(t) in cand_set] or list(cand)
            else:
                seed_terms = an.fit_model(Xc, y, cand, factors, transform=transform, blocks=blocks).terms
            ss[terms_key] = [an.term_display(t, factors) for t in seed_terms
                             if an.term_display(t, factors) in labels] or list(labels)
        # If the user changed order/transform/auto, refresh terms to match the new family.
        # Refresh suggested terms when the model family changes (α only matters with auto-reduce).
        settings_fp = f"{order}|{transform}|{auto}" + (f"|{alpha:.6g}" if auto else "")
        prev_fp = ss.get(f"_terms_fp_{resp}")
        if prev_fp is not None and prev_fp != settings_fp:
            if auto:
                seed_terms = an.reduce_model(Xc, y, cand, factors, transform, alpha, blocks=blocks)
            else:
                seed_terms = an.fit_model(Xc, y, cand, factors, transform=transform, blocks=blocks).terms
            ss[terms_key] = [an.term_display(t, factors) for t in seed_terms
                             if an.term_display(t, factors) in labels] or list(labels)
        # Drop stale labels (e.g. after switching model family) so the multiselect stays valid.
        if terms_key in ss:
            ss[terms_key] = [lab for lab in ss[terms_key] if lab in labels] or list(labels)
        ss[f"_terms_fp_{resp}"] = settings_fp
        with st.expander(("Choose terms manually"), expanded=False):
            chosen = st.multiselect(("Model terms"), list(labels), key=terms_key)
        terms = [labels[c] for c in chosen if c in labels]
        if not terms:
            st.error(("Select at least one term."))
            return
        fit = an.fit_model(Xc, y, terms, factors, resp, transform, alpha, run_order, blocks)
    except ValueError as exc:
        st.error(str(exc))
        return
    ss.fits[resp] = (fit, data_hash())
    prev = ss.analysis_settings.get(resp)
    ss.analysis_settings[resp] = {
        "order": order, "transform": transform, "alpha": float(alpha), "auto": bool(auto),
        "terms": [tuple(t) for t in terms],
    }
    if prev != ss.analysis_settings[resp]:
        mark_dirty()
    bc = an.box_cox(fit)
    interpretation = ip.interpret(fit, bc)

    # ----- 2. Fit summary (warnings → metrics → interpretation) ----- #
    _plan_section(
        ("2. Fit summary"),
        ("Indicators and warnings for the current fit. No single indicator validates the model alone — "
          "also use ANOVA, residuals and predictions."))
    for w in fit.warnings:
        st.warning(w)
    s = fit.stats
    st.markdown("**" + ("Fit indicators") + "**")
    m = st.columns(6)
    after_blocks = (" (after adjusting for the block)") if ss.block_col else ""
    help_stats = {
        "R²": ("Fraction of the variation explained by the model.")
              + after_blocks,
        "R² ajustado": ("R² penalized for the number of terms.")
                       + after_blocks,
        "R² predito": ("Ability to predict new runs. Should be within 0.2 of the adjusted one.")
                      + after_blocks,
        "Precisão adequada": ("Signal to noise. Above 4 is good."),
        "Desvio padrão": ("Typical error of one measurement."),
        "CV %": ("Std. dev. as % of the mean."),
    }
    for col, key in zip(m, help_stats):
        v = s[key]
        col.metric(tr(key), "-" if not np.isfinite(v) else f"{v:.4f}", help=help_stats[key])
    letters = ", ".join(f"{ds.LETTERS[i]} = {f.name}" for i, f in enumerate(factors))
    extra = (" | Coefficients in pseudo-components (0 = component minimum).") if mixture else ""
    st.caption(("Legend: ") + letters + extra
               + ((f" | Blocks: column '{tr(ss.block_col)}'.")
                  if ss.block_col else ""))
    interp_open = any(lv in ("warning", "error") for lv, _ in interpretation)
    with st.expander("🧠 " + ("Automatic interpretation (plain language)"),
                     expanded=interp_open):
        for level, msg in interpretation:
            getattr(st, level)(msg)

    # ----- 3. Results in three groups (all former tabs preserved) ----- #
    _plan_section(
        ("3. Results"),
        ("ANOVA and equations · effects and plots · diagnostics and prediction."))
    numeric = fit.numeric_idx
    combined = ds.is_combined(factors)
    if mixture:
        effect_keys = list(_ANALYSIS_EFFECT_KEYS_MIXTURE) + (["process"] if combined else [])
    else:
        effect_keys = list(_ANALYSIS_EFFECT_KEYS_PROCESS)

    grp_summary, grp_effects, grp_diag = st.tabs([
        ("Summary · ANOVA · Equations"),
        ("Effects and plots"),
        ("Diagnostics and prediction"),
    ])

    with grp_summary:
        tabs = dict(zip(_ANALYSIS_SUMMARY_KEYS,
                        st.tabs([ANALYSIS_TABS[t] for t in _ANALYSIS_SUMMARY_KEYS])))
        with tabs["anova"]:
            st.markdown(("**Analysis of variance (ANOVA)** - type III (partial) sums of squares")
                        + ((" — categorical block in the ANOVA; R² after adjusting for the block")
                           if ss.block_col else ""))
            show_table(fit.anova, alpha)
            explain("anova", ("What does the ANOVA mean?"))
            st.markdown(("**Coefficients** ") + (
                ("(pseudo-components)") if mixture else
                ("(coded units: -1 = low, +1 = high; categorical factors with effect coding)"))
                        + (("; block as categorical factor")
                           if ss.block_col else ""))
            show_table(fit.coef_table, alpha)
            if fit.p_method == "Lenth":
                st.caption(("p-values estimated with Lenth's method (saturated model)."))
            if mixture:
                st.caption(("Linear mixture terms have no individual test: they are assessed together in the "
                             "'Linear mixture' row."))
            explain("coef", ("What do the coefficients mean?"))
            with st.expander(("All fit statistics"), expanded=False):
                show_table(pd.DataFrame({"Estatística": list(s), "Valor": [float(v) for v in s.values()]}))
                st.markdown(gd.text("fit_stats"))
        with tabs["eq"]:
            st.markdown(("**Equation in coded units**") +
                        ((" (pseudo-components)") if mixture else
                         (" (compares the relative importance of terms)")))
            st.code(fit.equation_coded(), language=None, wrap_lines=True)
            st.markdown(("**Equation in actual units** (use it for predictions with actual values)"))
            for title, eq in fit.actual_equations():
                if title:
                    st.caption(title)
                st.code(eq, language=None, wrap_lines=True)
            if any(f.is_categorical for f in factors):
                st.caption(("Categorical factors: one equation per combination of levels."))
            st.caption(("Legend: ") + letters)
            explain("equations")

    # Keys for plot controls must include the response — shared keys reuse slider values from
    # another response and can crash Streamlit (min/max) before diagnostics are drawn.
    rk = f"r{zlib.crc32(resp.encode('utf-8')) & 0xffffffff:08x}"

    with grp_effects:
        try:
            tabs = dict(zip(effect_keys, st.tabs([ANALYSIS_TABS[t] for t in effect_keys])))
            with tabs["pareto"]:
                show(pl.pareto_chart(fit), f"pareto_{resp}")
                st.caption(("Bars in the 'significant' color cross the reference line. Terms with more than 1 degree of "
                             "freedom (categorical with 3+ levels) are shown by the t equivalent to their p-value."))
                explain("pareto")

            if mixture:
                with tabs["mixplot"]:
                    fit_mix, rsel_mix = _surface_response_picker(resp, f"mix_resp_{rk}")
                    if fit_mix is not None:
                        sel = mixture_plot_tab(fit_mix, factors, f"ana_{rk}")
                        if sel:
                            comps, ref = sel
                            show_pts = st.checkbox(("Show design points"), True,
                                                   key=f"mix_pts_{rk}")
                            show(pl.ternary_contour(fit_mix, comps, ref, show_pts), f"tern_{rsel_mix}")
                            show(pl.ternary_surface(fit_mix, comps, ref), f"ternsurf_{rsel_mix}")
                    explain("ternary")
                with tabs["cox"]:
                    ref = (reference_widgets(factors, ds.mixture_idx(factors), fit, f"cox_{rk}")
                           if combined else None)
                    show(pl.trace_plot(fit, ref), f"cox_{resp}")
                    explain("cox")
                if combined:
                    with tabs["process"]:
                        st.markdown(("Effect of the process factors with the formulation fixed. Compare different blends "
                                      "to see the mixture × process interactions."))
                        fit_proc, rsel_proc = _surface_response_picker(resp, f"mp_resp_{rk}")
                        if fit_proc is None:
                            pass
                        else:
                            num_proc = fit_proc.numeric_idx
                            ref = blend_selector(fit_proc, factors, f"proc_{rk}")
                            show(pl.main_effects_plot(fit_proc, ref), f"proc_main_{rsel_proc}")
                            if len(num_proc) >= 2:
                                sc = st.columns(2)
                                i = sc[0].selectbox(("X axis"), num_proc,
                                                    format_func=lambda v: factors[v].name, key=f"mp_x_{rk}")
                                j_opts = [v for v in num_proc if v != i]
                                j = sc[1].selectbox(("Y axis"), j_opts,
                                                    format_func=lambda v: factors[v].name, key=f"mp_y_{rk}")
                                ref = reference_widgets(factors, (i, j, *ds.mixture_idx(factors)),
                                                        fit_proc, f"mp_{rk}", base=ref)
                                g1, g2 = st.columns(2)
                                with g1:
                                    show(pl.surface_3d(fit_proc, i, j, ref, True), f"proc_surf_{rsel_proc}")
                                with g2:
                                    show(pl.contour_plot(fit_proc, i, j, ref, True), f"proc_cont_{rsel_proc}")
                        explain("process_tab")
            else:
                with tabs["halfnormal"]:
                    show(pl.half_normal_plot(fit), f"halfnormal_{resp}")
                    explain("half_normal")
                with tabs["main"]:
                    show(pl.main_effects_plot(fit), f"main_{resp}")
                    st.caption(("Band/bars: 95% confidence interval of the predicted mean. Other factors at the center "
                                 "(categorical at the first level)."))
                    explain("main_effects")
                with tabs["inter"]:
                    if k < 2:
                        st.info(("At least 2 factors are needed."))
                    else:
                        pairs = list(itertools.permutations(range(k), 2))
                        pair_key = f"inter_pair_{rk}"
                        if pair_key in ss and ss[pair_key] not in pairs:
                            del ss[pair_key]
                        i, j = st.selectbox(("Factor pair"), pairs, key=pair_key,
                                            format_func=lambda p: (f"{factors[p[0]].name} (X axis) x {factors[p[1]].name} (lines)"))
                        ref = reference_widgets(factors, (i, j), fit, f"inter_{rk}")
                        show(pl.interaction_plot(fit, i, j, ref), f"inter_{resp}")
                    explain("interaction")
                with tabs["surface"]:
                    fit_surf, rsel = _surface_response_picker(resp, f"surf_resp_{rk}")
                    if fit_surf is None:
                        pass
                    elif len(fit_surf.numeric_idx) < 2:
                        st.info(("At least 2 numeric factors are needed."))
                    else:
                        numeric_surf = fit_surf.numeric_idx
                        sc = st.columns(2)
                        sx = f"surf_x_{rk}"
                        sy = f"surf_y_{rk}"
                        if sx in ss and ss[sx] not in numeric_surf:
                            del ss[sx]
                        i = sc[0].selectbox(("X axis"), numeric_surf,
                                            format_func=lambda v: factors[v].name, key=sx)
                        y_opts = [v for v in numeric_surf if v != i]
                        if sy in ss and ss[sy] not in y_opts:
                            del ss[sy]
                        j = sc[1].selectbox(("Y axis"), y_opts,
                                            format_func=lambda v: factors[v].name, key=sy)
                        ref = reference_widgets(factors, (i, j), fit_surf, f"surf_{rk}")
                        show_pts = st.checkbox(("Show design points"), True,
                                               key=f"surf_pts_{rk}")
                        g1, g2 = st.columns(2)
                        with g1:
                            show(pl.surface_3d(fit_surf, i, j, ref, show_pts), f"surf_{rsel}")
                        with g2:
                            show(pl.contour_plot(fit_surf, i, j, ref, show_pts), f"cont_{rsel}")
                    explain("surface")
                with tabs["perturb"]:
                    if not numeric:
                        st.info(("There are no numeric factors."))
                    else:
                        show(pl.perturbation_plot(fit), f"perturb_{resp}")
                    explain("perturbation")
        except Exception as exc:  # noqa: BLE001 — keep diagnostics reachable if a plot control fails
            st.error((f"Could not build the effect plots for this response: {exc}"))

    with grp_diag:
        tabs = dict(zip(_ANALYSIS_DIAG_KEYS, st.tabs([ANALYSIS_TABS[t] for t in _ANALYSIS_DIAG_KEYS])))
        with tabs["resid"]:
            show(pl.residual_plots(fit), f"resid_{resp}")
            explain("residuals")
            show_table(fit.residual_table())
            explain("residual_table", ("What do the columns mean?"))
        with tabs["boxcox"]:
            if bc is None:
                st.info(("Box-Cox needs positive responses and degrees of freedom for error."))
            else:
                show(pl.box_cox_plot(bc, resp), f"boxcox_{resp}")
                st.markdown((f"Best λ = **{bc['best']:.2f}** (95% CI: {bc['low']:.2f} to {bc['high']:.2f}). "
                              f"Current: λ = {bc['current']:g}. Recommended: **{tr(bc['recommended'])}**."))
            explain("boxcox")
        with tabs["pred"]:
            st.markdown(("Compute the predicted response for any settings (e.g. confirmation runs)."))
            pc = st.columns(min(k, 4))
            row = {}
            lo_c, hi_c = fit.coded_range
            for i, f in enumerate(factors):
                col = pc[i % len(pc)]
                if f.is_categorical:
                    row[f.name] = col.selectbox(f.name, f.levels, key=f"pred_{rk}_{i}")
                else:
                    default = float(f.to_real(fit.reference()[i]))
                    rlo, rhi = float(f.to_real(lo_c[i])), float(f.to_real(hi_c[i]))
                    # Allow prediction slightly outside the experimental region.
                    span = max(abs(rhi - rlo), abs(default), 1.0)
                    plo, phi = min(rlo, rhi) - span, max(rlo, rhi) + span
                    pkey = f"pred_{rk}_{i}"
                    _clamp_session_number(pkey, plo, phi, default)
                    row[f.name] = col.number_input(f.name, min_value=plo, max_value=phi, format="%.6g", key=pkey)
            if mixture:
                tot = sum(row[factors[v].name] for v in ds.mixture_idx(factors))
                if abs(tot - ds.mixture_total(factors)) > 1e-6 * max(1, tot):
                    st.warning((f"The component sum ({tot:g}) differs from the total "
                                 f"({ds.mixture_total(factors):g})."))
            xc = ds.frame_to_coded(pd.DataFrame([row]), factors)
            show_table(fit.prediction_table(xc))
            if fit.transform != "Nenhuma":
                st.caption(PRED_ESTIMAND_NOTE())
            explain("prediction")

    # ----- 4. Cross-response significance heatmap (any design with ≥2 fitted responses) ----- #
    _plan_section(
        ("4. Cross-response significance map"),
        ("Joint view: which terms are significant (p < α) for which responses. "
          "Works for any DoE (factorial, RSM, mixture, with or without blocks) when ≥2 responses are fitted."))
    fits_hm, auto_hm = current_fits()
    fits_hm = dict(fits_hm)
    fits_hm[resp] = fit  # always prefer the model just fitted above
    if len(fits_hm) < 2:
        st.info(("The map needs at least two responses with a model. "
                  "Fill another response in tab **2. Data** (and fit its model here if you want)."))
    else:
        _ensure_widget("heatmap_alpha", 0.05)
        _ensure_widget("heatmap_sig_only", True)
        _ensure_widget("heatmap_include_block", False)
        try:
            ss["heatmap_alpha"] = float(min(max(0.001, float(ss["heatmap_alpha"])), 0.2))
        except (TypeError, ValueError):
            ss["heatmap_alpha"] = 0.05
        hm_c1, hm_c2, hm_c3 = st.columns(3)
        hm_alpha = hm_c1.number_input(
            ("Map α"), min_value=0.001, max_value=0.2, step=0.01, format="%.3f",
            key="heatmap_alpha",
            help=("Significance threshold used only for this map (independent of each response's α)."))
        hm_sig_only = hm_c2.checkbox(
            ("Significant terms only"), key="heatmap_sig_only",
            help=("If unchecked, shows all terms with a p-value (including n.s.)."))
        hm_block = hm_c3.checkbox(
            ("Include block"), key="heatmap_include_block",
            help=("Include block terms (e.g. Block 1) on the map."))
        if auto_hm:
            st.caption(("Using suggested model for: ")
                       + ", ".join(r for r in auto_hm if r != resp)
                       + (". Open each response in section 1 to choose another model."))
        responses_hm, terms_hm, P_hm = an.significance_matrix(
            fits_hm, alpha=float(hm_alpha), include_block=bool(hm_block),
            significant_only=bool(hm_sig_only))
        if not terms_hm:
            st.info(("No terms with p-values match the current filter. "
                      "Adjust α or uncheck «Significant terms only»."))
        else:
            show(pl.significance_heatmap(
                responses_hm, terms_hm, P_hm, alpha=float(hm_alpha)), "sig_heatmap")
            # Quick summary: terms that appear in the most responses
            counts = {t: int(np.sum(np.isfinite(P_hm[:, j]))) for j, t in enumerate(terms_hm)}
            top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
            st.caption(("Most recurring terms across responses: ")
                       + ", ".join(f"{t} ({n})" for t, n in top))
            explain("significance_heatmap")

    report = an.report_tables(fit)
    report[("Interpretation")] = pd.DataFrame({
        ("Level"): [lv for lv, _ in interpretation],
        ("Message"): [msg.replace("**", "") for _, msg in interpretation]})
    st.download_button(("Download report for this response (Excel)"),
                       to_excel(report), (f"report_{resp}.xlsx"), type="primary")


with tab_an:
    render_analysis()


# --------------------------------------------------------------------------- #
# 4. Optimization
# --------------------------------------------------------------------------- #
def render_optimization() -> None:
    fits, auto_fitted = current_fits()
    if not fits:
        st.info(("Fill in the results of at least one response (tab **2. Data**)."))
        return
    if auto_fitted:
        st.info(("Using the suggested model (non-significant terms removed) for: ") + ", ".join(auto_fitted)
                + (". To choose another model, open the response in tab **3. Analysis**; that model is then used "
                    "here."))
    factors = ss.factors
    k = len(factors)
    mixture = ds.is_mixture(factors)
    st.markdown(("Simultaneous optimization with the **desirability function** (Derringer-Suich): each response "
                  "gets a d between 0 (unacceptable) and 1 (ideal), and the overall desirability D is the weighted "
                  "geometric mean."))
    st.subheader(("Response goals"))
    goals_sig = "|".join(fits)
    goals_ed_key = f"goals_ed_{goals_sig}"
    _goal_label = {v: k for k, v in opt.GOALS.items()}

    def _default_goals_frame() -> pd.DataFrame:
        presets = ss.get("example_goals") or {}
        return pd.DataFrame({
            "Resposta": list(fits),
            "Objetivo": [presets.get(name, "Maximizar") if presets.get(name, "Maximizar") in opt.GOALS
                         else "Maximizar" for name in fits],
            "Limite inferior": [float(np.min(f.y)) for f in fits.values()],
            "Limite superior": [float(np.max(f.y)) for f in fits.values()],
            "Alvo": [float(np.mean(f.y)) for f in fits.values()],
            "Peso": [1.0] * len(fits),
            "Importância": [3] * len(fits),
        })

    def _goals_from_project() -> pd.DataFrame | None:
        """Restore goals from the opened .doestudio (opt_settings), aligned to current fits."""
        os_ = ss.get("opt_settings") or {}
        gt = os_.get("goals_table")
        by = None
        if isinstance(gt, pd.DataFrame) and len(gt) and "Resposta" in gt.columns:
            by = gt.drop_duplicates("Resposta").set_index("Resposta")
        goals_map = os_.get("goals") or {}
        if by is None and not goals_map:
            return None
        rows = []
        for name, f in fits.items():
            if by is not None and name in by.index:
                r = by.loc[name]
                rows.append({
                    "Resposta": name,
                    "Objetivo": str(r["Objetivo"]),
                    "Limite inferior": float(r["Limite inferior"]),
                    "Limite superior": float(r["Limite superior"]),
                    "Alvo": (float(r["Alvo"]) if pd.notna(r["Alvo"]) else float(np.mean(f.y))),
                    "Peso": float(r["Peso"]) if pd.notna(r["Peso"]) else 1.0,
                    "Importância": int(r["Importância"]) if pd.notna(r["Importância"]) else 3,
                })
                continue
            g = goals_map.get(name)
            if g is not None:
                rows.append({
                    "Resposta": name,
                    "Objetivo": _goal_label.get(g.kind, "Maximizar"),
                    "Limite inferior": float(g.low),
                    "Limite superior": float(g.high),
                    "Alvo": float(g.target) if g.target is not None else float(np.mean(f.y)),
                    "Peso": float(g.weight),
                    "Importância": int(g.importance),
                })
            else:
                preset = (ss.get("example_goals") or {}).get(name, "Maximizar")
                rows.append({
                    "Resposta": name, "Objetivo": preset if preset in opt.GOALS else "Maximizar",
                    "Limite inferior": float(np.min(f.y)), "Limite superior": float(np.max(f.y)),
                    "Alvo": float(np.mean(f.y)), "Peso": 1.0, "Importância": 3,
                })
        return pd.DataFrame(rows)

    def _goals_factory() -> pd.DataFrame:
        restored = _goals_from_project()
        return restored if restored is not None else _default_goals_frame()

    force_restore = bool(ss.pop("_opt_goals_force_restore", False))
    if force_restore or ss.get("_opt_goals_sig") != goals_sig:
        ss["_opt_goals_sig"] = goals_sig
        ss["_opt_goals_df"] = _goals_factory()
        # Clear Streamlit widget cache so project goals (e.g. Nenhum for symmetries) are not
        # overwritten by a previous session's "Maximizar" defaults.
        ss.pop(goals_ed_key, None)
    gdf = _session_df("_opt_goals_df", _goals_factory)
    g_ed = st.data_editor(
        gdf, num_rows="fixed", key=goals_ed_key, hide_index=True, width="stretch",
        disabled=["Resposta"],
        column_config=labeled(gdf, {
            "Objetivo": st.column_config.SelectboxColumn(options=list(opt.GOALS), required=True, format_func=tr),
            "Peso": st.column_config.NumberColumn(min_value=0.1, max_value=10.0,
                                                  help=("1 = linear; >1 demands getting closer to the ideal.")),
            "Importância": st.column_config.NumberColumn(
                min_value=1, max_value=5, step=1,
                help=("Response weight in overall desirability D and in ranking the solutions (1–5).")),
            "Alvo": st.column_config.NumberColumn(help=("Used only when the goal is 'Target'.")),
        }),
    )
    ss["_opt_goals_df"] = g_ed
    none_goals = [str(r["Resposta"]) for _, r in g_ed.iterrows() if r["Objetivo"] == "Nenhum"]
    if none_goals:
        st.caption(("Goal 'None' (excluded from D): ") + ", ".join(none_goals))
    st.caption(("Maximize: d = 0 below the lower limit and 1 above the upper one. Minimize: the opposite. "
                 "Target: d = 1 at the target and 0 outside the limits. In range: d = 1 between the limits."))
    explain("desirability", ("How do I set the goals?"))

    st.subheader(("Search region"))
    fit0 = next(iter(fits.values()))
    lo_c, hi_c = fit0.coded_range
    numeric = [i for i, f in enumerate(factors) if f.kind == ds.NUMERIC]
    cat = [i for i, f in enumerate(factors) if f.is_categorical]
    mix = ds.mixture_idx(factors)
    m_ed = None
    if mixture:
        mix_sig = "|".join(factors[i].name for i in mix)

        def _mix_bounds_factory() -> pd.DataFrame:
            return pd.DataFrame({"Componente": [factors[i].name for i in mix],
                                 "Mínimo": [factors[i].low for i in mix],
                                 "Máximo": [factors[i].high for i in mix]})

        if ss.get("_opt_mix_bounds_sig") != mix_sig:
            ss["_opt_mix_bounds_sig"] = mix_sig
            ss["_opt_mix_bounds_df"] = _mix_bounds_factory()
        mdf = _session_df("_opt_mix_bounds_df", _mix_bounds_factory)
        m_ed = st.data_editor(mdf, num_rows="fixed", key=f"bounds_mix_ed_{mix_sig}", hide_index=True,
                              width="stretch", disabled=["Componente"], column_config=labeled(mdf))
        ss["_opt_mix_bounds_df"] = m_ed
        st.caption((f"The components always add up to {ds.mixture_total(factors):g}."))
    b_ed = None
    use_full = False
    if numeric:
        _ensure_widget("opt_use_full_region", False)
        use_full = st.checkbox(("Allow the whole experimental region (includes CCD axial points)"),
                               key="opt_use_full_region")
        # Domain only — does not refit models or change desirability settings.
        b_lo, b_hi = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=bool(use_full))
        bounds_sig = f"{use_full}|{'|'.join(factors[i].name for i in numeric)}"
        # Stable editor key (no use_full): forked keys True|… vs False|… used to resurrect stale
        # manually edited bounds when toggling the checkbox, changing D even when coded domains match.
        bounds_ed_key = f"bounds_num_ed_|{'|'.join(factors[i].name for i in numeric)}"

        def _num_bounds_factory() -> pd.DataFrame:
            return pd.DataFrame({"Fator": [factors[i].name for i in numeric],
                                 "Mínimo": [float(factors[i].to_real(b_lo[i])) for i in numeric],
                                 "Máximo": [float(factors[i].to_real(b_hi[i])) for i in numeric]})

        if ss.get("_opt_num_bounds_sig") != bounds_sig:
            ss["_opt_num_bounds_sig"] = bounds_sig
            ss["_opt_num_bounds_df"] = _num_bounds_factory()
            # Drop widget state so the factory bounds win after a checkbox toggle.
            ss.pop(bounds_ed_key, None)
        bdf = _session_df("_opt_num_bounds_df", _num_bounds_factory)
        b_ed = st.data_editor(bdf, num_rows="fixed", key=bounds_ed_key, hide_index=True,
                              width="stretch", disabled=["Fator"], column_config=labeled(bdf))
        ss["_opt_num_bounds_df"] = b_ed
        if np.allclose(b_lo, np.maximum(lo_c, -1)) and np.allclose(b_hi, np.minimum(hi_c, 1)) and use_full:
            st.caption(("In this design the observed region already lies in −1…+1; the checkbox does not widen the search domain."))
        st.caption(("To hold a factor fixed, type the same value as minimum and maximum."))
    cat_levels = {}
    if cat:
        cc = st.columns(min(len(cat), 4))
        for n, i in enumerate(cat):
            f = factors[i]
            sel = cc[n % len(cc)].multiselect((f"Allowed levels: {f.name}"),
                                              f.levels, default=f.levels, key=f"opt_cat_{i}")
            cat_levels[i] = [f.levels.index(s) for s in sel] or list(range(len(f.levels)))

    estimand = "median"
    if any(f.transform != "Nenhuma" for f in fits.values()):
        labels = {"median": ("Median (direct back-transform, default)"),
                  "smearing": ("Mean (Duan smearing)"),
                  "normal": ("Mean (normal errors on the transformed scale)")}
        estimand = st.radio(("Transformed responses: goals refer to "
                              "the"), list(labels), format_func=labels.get, horizontal=True, key="opt_estimand")
        st.caption(("Directly back-transforming a model in ln(y), log10(y), sqrt(y) or 1/y estimates the conditional "
                     "median, not the mean. Smearing: mean without a distributional assumption (homoscedastic "
                     "errors). Normal: assumes normal errors on the transformed scale (undefined for 1/y)."))

    if st.button(("Optimize"), type="primary"):
        goals = {r["Resposta"]: opt.Goal(opt.GOALS[r["Objetivo"]], float(r["Limite inferior"]),
                                         float(r["Limite superior"]), float(r["Alvo"]), float(r["Peso"]),
                                         float(r["Importância"])) for _, r in g_ed.iterrows()}
        lower = np.zeros(k)
        upper = np.zeros(k)
        for ed, idx in ((m_ed, mix), (b_ed, numeric)):
            for n, i in enumerate(idx if ed is not None else []):
                lower[i] = factors[i].to_coded(float(ed["Mínimo"].iloc[n]))
                upper[i] = factors[i].to_coded(float(ed["Máximo"].iloc[n]))
        bad = [g for g, v in goals.items() if v.kind != "none" and v.high <= v.low]
        if bad:
            st.error(("The upper limit must be greater than the lower one: ") + ", ".join(bad))
        elif np.any(upper < lower):
            st.error(("For each factor, the maximum must be greater than or equal to the minimum."))
        else:
            try:
                with st.spinner(("Optimizing (up to 100 solutions)...")):
                    res, coded, report = opt.optimize_desirability_report(
                        fits, goals, lower, upper,
                        n_solutions=opt.DEFAULT_N_SOLUTIONS,
                        cat_levels=cat_levels, estimand=estimand)
                ss.opt_result = (res, coded, goals, lower, upper, report)
                ss.opt_settings = {
                    "estimand": estimand, "use_full_region": bool(use_full),
                    "goals": goals, "lower": lower, "upper": upper, "cat_levels": cat_levels,
                    "goals_table": g_ed.copy(),
                }
                mark_dirty()
            except ValueError as exc:
                st.error(str(exc))

    if ss.opt_result is None or len(ss.opt_result) != 6:
        return
    res, coded, goals, lower, upper, report = ss.opt_result
    if len(coded[0]) != k:
        return
    st.subheader(("Solutions found"))
    n_ret = int(report.parameters.get("n_returned", len(res)))
    n_ask = int(report.parameters.get("n_solutions", opt.DEFAULT_N_SOLUTIONS))
    st.caption((f"{n_ret} solution(s) ranked by overall desirability D "
        f"(importance-weighted geometric mean; requested: up to {n_ask}). "
        "Solution 1 = best trade-off."))
    # Diagnose accidental D changes: last search box vs current checkbox domain.
    cur_lo, cur_hi = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=bool(use_full))
    last_lo = np.asarray(lower, float)
    last_hi = np.asarray(upper, float)
    # Categorical factors are searched by allowed level, not by this numeric box.
    # Their stored lower/upper stay 0, while the coded range is the level index (0..1 for two levels).
    box_idx = list(numeric) + list(mix)
    if box_idx:
        domain_same_as_checkbox = (np.allclose(last_lo[box_idx], cur_lo[box_idx])
                                   and np.allclose(last_hi[box_idx], cur_hi[box_idx]))
    else:
        domain_same_as_checkbox = True
    st.caption((f"Last search: use_full_region={bool((ss.get('opt_settings') or {}).get('use_full_region'))}; "
        f"D = {float(res['Desejabilidade'].iloc[0]):.6g}. "
        + ("The current checkbox matches the coded domain of this solution."
           if domain_same_as_checkbox else
           "Current checkbox/limits differ from this solution's domain — click Optimize again "
           "(or restore the bounds table).")))
    if not report.feasible or res["Desejabilidade"].iloc[0] <= 0:
        st.error(("No setting satisfies all criteria at the same time (D = 0). The rows below are only the closest "
                   "approximations to the limits, not solutions. ") + report.message)
    elif not report.global_categorical_guarantee:
        st.warning(report.message)
    show_table(res)
    st.caption((f"Search: seed {report.seed}; categorical combinations {report.n_combinations} "
                 f"({report.categorical_search}, {report.n_combinations_optimized} optimized); "
                 f"{report.n_candidates} valid candidates, {report.n_rejected} rejected by constraints."))
    explain("solutions")
    best = coded[0]
    st.markdown(("**Predictions at the best solution** (with 95% intervals)"))
    rows = [{"Resposta": name, **f.prediction_table(best[None, :]).iloc[0].to_dict()} for name, f in fits.items()]
    show_table(pd.DataFrame(rows))
    if any(f.transform != "Nenhuma" for f in fits.values()):
        st.caption(PRED_ESTIMAND_NOTE())

    if mixture and len(mix) >= 3:
        comps = vertex_selectors(factors, mix, "opt")
        show(pl.desirability_ternary(fits, goals, comps, best, best), "opt_dtern")
        rsel = st.selectbox(("Response on the contour"), list(fits), key="opt_resp_mix")
        show(pl.mark_point(pl.ternary_contour(fits[rsel], comps, best, show_points=False), fits[rsel], best, comps),
             f"opt_tern_{rsel}")
        st.caption(("Charts with the other components")
                   + ((" and the process factors") if numeric or cat else "")
                   + (" held at the best solution."))
    if len(numeric) >= 2:
        sc = st.columns(2)
        i = sc[0].selectbox(("X axis"), numeric, format_func=lambda v: factors[v].name, key="opt_x")
        j = sc[1].selectbox(("Y axis"), [v for v in numeric if v != i],
                            format_func=lambda v: factors[v].name, key="opt_y")
        lo_plot = np.where(upper - lower > 1e-12, lower, fit0.coded_range[0])
        hi_plot = np.where(upper - lower > 1e-12, upper, fit0.coded_range[1])
        g1, g2 = st.columns(2)
        with g1:
            show(pl.desirability_contour(fits, goals, i, j, best, lo_plot, hi_plot, best), "opt_dcont")
        with g2:
            rsel = st.selectbox(("Response on the contour"), list(fits), key="opt_resp_proc")
            show(pl.mark_point(pl.contour_plot(fits[rsel], i, j, best, show_points=False), fits[rsel], best, (i, j)),
                 f"opt_cont_{rsel}")
        st.caption(("Charts with the other factors")
                   + ((" and the blend") if mixture else "")
                   + (" held at the best solution."))
    st.download_button(("Download optimization results (Excel)"),
                       to_excel({"Otimização": res}), ("optimization.xlsx"))
    _render_manual_candidate_evaluation(
        fits=fits, factors=factors, goals=goals, coded_solutions=coded, opt_table=res)


def _render_manual_candidate_evaluation(
    *,
    fits: dict,
    factors,
    goals: dict,
    coded_solutions: np.ndarray,
    opt_table: pd.DataFrame,
) -> None:
    """Evaluate a user-defined factor setting with the same models/goals as the last optimization."""
    st.divider()
    st.subheader(("Manual Candidate Evaluation"))
    st.markdown(("Enter practical settings (rounded or convenient values) and compute predictions and desirability "
        "**with the same models and goals as the optimization**. This does **not** run a new search."))

    coded_solutions = np.atleast_2d(np.asarray(coded_solutions, float))
    n_sol = len(coded_solutions)
    labels = []
    for i in range(n_sol):
        d_i = float(opt_table["Desejabilidade"].iloc[i]) if "Desejabilidade" in opt_table.columns else float("nan")
        labels.append((f"Solution {i + 1} (D = {d_i:.4g})"))
    ref_idx = st.selectbox(
        ("Reference candidate (optimizer)"),
        list(range(n_sol)), format_func=lambda i: labels[i], key="manual_cand_ref_idx",
        help=("Inputs below are seeded from this solution; the comparison uses the same reference."))
    ref_x = np.asarray(coded_solutions[int(ref_idx)], float)
    seed_sig = f"{ref_idx}|{'|'.join(f'{v:.8g}' for v in ref_x)}|{len(factors)}"
    force_inputs = bool(ss.pop("_manual_cand_force_inputs", False))
    restored_inputs = ss.pop("_manual_cand_restored_inputs", None) if force_inputs else None
    if force_inputs:
        # Reopen from .doestudio: keep saved candidate values, do not reseed from optimizer.
        for i, f in enumerate(factors):
            key = f"manual_cand_val_{i}"
            if isinstance(restored_inputs, dict) and f.name in restored_inputs:
                ss[key] = restored_inputs[f.name]
            elif key not in ss:
                if f.is_categorical:
                    lv = int(round(ref_x[i]))
                    ss[key] = f.levels[lv] if 0 <= lv < len(f.levels) else f.levels[0]
                else:
                    ss[key] = float(f.to_real(ref_x[i]))
        ss["_manual_cand_seed_sig"] = seed_sig
    elif ss.get("_manual_cand_seed_sig") != seed_sig:
        ss["_manual_cand_seed_sig"] = seed_sig
        for i, f in enumerate(factors):
            key = f"manual_cand_val_{i}"
            if f.is_categorical:
                lv = int(round(ref_x[i]))
                ss[key] = f.levels[lv] if 0 <= lv < len(f.levels) else f.levels[0]
            else:
                ss[key] = float(f.to_real(ref_x[i]))
        # Drop previous evaluation when the reference solution changes.
        ss.pop("manual_candidate_eval", None)

    st.markdown("**" + ("Candidate settings") + "**")
    ncols = min(3, max(1, len(factors)))
    cols = st.columns(ncols)
    actual: dict = {}
    range_msgs: list[str] = []
    for i, f in enumerate(factors):
        col = cols[i % ncols]
        key = f"manual_cand_val_{i}"
        unit = f" ({f.unit})" if f.unit else ""
        if f.is_categorical:
            _ensure_widget(key, f.levels[0])
            if ss[key] not in f.levels:
                ss[key] = f.levels[0]
            actual[f.name] = col.selectbox(f"{f.name}{unit}", f.levels, key=key)
        else:
            lo, hi = float(f.low), float(f.high)
            default = float(np.clip(float(f.to_real(ref_x[i])), lo, hi))
            _ensure_widget(key, default)
            try:
                float(ss[key])
            except (TypeError, ValueError):
                ss[key] = default
            # Session-state only (no value= with key= — Streamlit warns and fights restores).
            val = col.number_input(
                f"{f.name}{unit}",
                key=key,
                format="%.10g",
                help=(f"Factor bounds: [{lo:g}, {hi:g}]{unit}."),
            )
            actual[f.name] = float(val)
            if float(val) < lo - 1e-12 or float(val) > hi + 1e-12:
                range_msgs.append((f"{f.name}: {float(val):g} outside [{lo:g}, {hi:g}]."))
            # Gradient / coded-scale hint
            if "gradiente" in f.name.lower() or "gradient" in f.name.lower():
                info = opt.gradient_setting_display(
                    f, float(f.to_coded(float(val))),
                    profile_map=ss.get("gradient_profiles"))
                if info.get("profile"):
                    col.caption(("ACN profile: ") + str(info["profile"]))
                else:
                    col.caption((f"Factor-scale value (natural={info['natural']:.4g}; "
                        f"coded={info['coded']:.4g}). No %ACN×time profile in the project."))

    if range_msgs:
        st.warning(("Values outside factor bounds:\n- ") + "\n- ".join(range_msgs))

    estimand = str((ss.get("opt_settings") or {}).get("estimand") or "median")
    criteria = None
    rs = ss.get("robust_settings") or {}
    if rs.get("criteria"):
        criteria = list(rs["criteria"])

    if st.button(("Evaluate candidate"), key="manual_cand_go",
                 type="primary"):
        result = opt.evaluate_manual_candidate(
            fits, goals, factors, actual,
            reference_coded=ref_x,
            estimand=estimand,
            criteria=criteria,
            profile_map=ss.get("gradient_profiles"),
        )
        # Explicitly do not touch opt_result / fits / opt_settings / data.
        ss["manual_candidate_eval"] = {
            "result": result,
            "actual_input": dict(actual),
            "ref_idx": int(ref_idx),
            "ref_coded": ref_x.copy(),
            "estimand": estimand,
        }
        mark_dirty()
        if not result.ok:
            st.error(result.message)

    payload = ss.get("manual_candidate_eval")
    if not payload:
        return
    # After reopen, ref_idx may match; show cached result even if the user has not re-clicked Avaliar.
    if payload.get("ref_idx") is not None and int(payload.get("ref_idx")) != int(ref_idx):
        return
    result = payload.get("result")
    if not isinstance(result, opt.ManualCandidateResult) or not result.ok:
        if isinstance(result, opt.ManualCandidateResult) and not result.ok:
            st.error(result.message)
        return

    st.markdown("**" + ("Candidate settings") + "**")
    show_table(pd.DataFrame([result.actual]))

    c1, c2, c3 = st.columns(3)
    c1.metric("D", f"{result.D:.6g}")
    c2.metric(("Feasibility (D > 0)"),
              ("Feasible") if result.feasible else ("Infeasible"))
    if result.acceptance_ok is None:
        acc_label = ("N/A")
    else:
        acc_label = ("Pass") if result.acceptance_ok else ("Fail")
    c3.metric(("Acceptance criteria"), acc_label)
    st.caption(result.message)
    if result.D <= 0 and result.zero_d_responses:
        st.warning(("Responses with d = 0 (drive overall desirability to zero): ")
            + ", ".join(result.zero_d_responses))
    for note in result.gradient_notes:
        st.caption(note)

    st.markdown("**" + ("Predicted responses") + "**")
    rows = []
    for name in fits:
        rel = result.reliability.get(name, "")
        rows.append({
            "Resposta": name,
            "Previsto": result.predictions.get(name, np.nan),
            "d individual": result.individual_d.get(name, np.nan),
            "Aceitação": result.acceptance.get(name, ("N/A")),
            "Confiabilidade": rel,
        })
    show_table(pd.DataFrame(rows))

    bad_rel = [n for n, r in result.reliability.items()
               if r in (rob.MARGINAL, rob.UNRELIABLE, rob.EXACT_FIT)]
    if bad_rel:
        st.warning(("Model reliability — treat as exploratory when not 'reliable': ")
            + ", ".join(f"{n} ({result.reliability[n]})" for n in bad_rel))
        for n in bad_rel:
            reasons = result.reliability_notes.get(n) or []
            if reasons:
                st.caption(f"{n}: " + "; ".join(reasons))

    # Reference predictions via the same evaluator at the exact coded optimum (no round-trip).
    ref_eval = opt.evaluate_manual_candidate(
        fits, goals, factors, coded=ref_x, estimand=estimand, criteria=criteria,
        profile_map=ss.get("gradient_profiles"))
    cmp = opt.compare_manual_to_reference(
        result,
        ref_coded=ref_x,
        ref_D=float(ref_eval.D) if ref_eval.ok else float(opt_table["Desejabilidade"].iloc[int(ref_idx)]),
        ref_predictions=ref_eval.predictions if ref_eval.ok else {},
        ref_individual_d=ref_eval.individual_d if ref_eval.ok else {},
        factors=factors,
        ref_feasible=ref_eval.feasible if ref_eval.ok else None,
    )

    st.markdown("**" + ("Comparison with optimizer") + "**")
    d_abs = cmp.get("delta_D", float("nan"))
    d_rel = cmp.get("delta_D_rel", float("nan"))
    st.caption((f"ΔD = {d_abs:+.6g} (relative {d_rel:+.2%} vs optimizer D {cmp.get('ref_D', float('nan')):.6g})."))
    fac_rows = []
    for f in factors:
        fac_rows.append({
            "Fator": f.name,
            ("Optimizer"): cmp["ref_actual"].get(f.name),
            ("Manual"): cmp["manual_actual"].get(f.name),
        })
    show_table(pd.DataFrame(fac_rows))
    resp_rows = []
    for name in fits:
        resp_rows.append({
            "Resposta": name,
            ("Pred. optimizer"): cmp["ref_predictions"].get(name, np.nan),
            ("Pred. manual"): cmp["manual_predictions"].get(name, np.nan),
            "d opt": cmp["ref_individual_d"].get(name, np.nan),
            "d manual": cmp["manual_individual_d"].get(name, np.nan),
        })
    show_table(pd.DataFrame(resp_rows))
    st.caption((f"Feasibility — optimizer: "
        f"{'feasible' if cmp.get('ref_feasible') else 'infeasible'}; "
        f"manual: {'feasible' if cmp.get('manual_feasible') else 'infeasible'}. "
        "The experimental-region checkbox does not affect this point evaluation."))


with tab_opt:
    # Theme + section helper only; optimization controls/layout unchanged.
    _plan_section(
        ("Optimization"),
        ("Set goals, weights and the search region; the solution uses overall desirability D."))
    render_optimization()


# --------------------------------------------------------------------------- #
# 5. Robustness & Design Space
# --------------------------------------------------------------------------- #
def _robust_design_Xc():
    if ss.data is None or not ss.factors:
        return np.zeros((0, 0))
    return an.coded_data(ss.data, ss.factors)


def _robust_opt_best_coded():
    if ss.get("opt_result") is None:
        return None
    try:
        _res, coded, *_rest = ss.opt_result
        if coded is None or len(coded) == 0:
            return None
        return np.asarray(coded[0], float)
    except Exception:  # noqa: BLE001
        return None


def _robust_criteria_editor(fits: dict) -> list[rob.AcceptanceCriterion]:
    names = list(ss.responses) if ss.responses else list(fits)
    sig = "|".join(names)
    saved = (ss.get("robust_settings") or {}).get("criteria_table")
    presets = rob.default_criteria_for_responses(names)

    def _factory():
        if saved is not None and set(saved.get("Resposta", [])) >= set(names):
            # Keep saved rows for current responses; append any new ones.
            base = saved.copy()
            have = set(base["Resposta"].astype(str))
            extra = rob.criteria_to_frame([c for c in presets if c.response not in have])
            return pd.concat([base[base["Resposta"].isin(names)], extra], ignore_index=True) if len(extra) \
                else base[base["Resposta"].isin(names)].reset_index(drop=True)
        if ss.get("robust_settings") and ss.robust_settings.get("criteria"):
            return rob.criteria_to_frame(
                [c for c in ss.robust_settings["criteria"] if c.response in names]
                or presets)
        return rob.criteria_to_frame(presets)

    if ss.get("_robust_crit_sig") != sig:
        ss["_robust_crit_sig"] = sig
        if "_robust_crit_df" in ss:
            del ss["_robust_crit_df"]
    cdf = _session_df("_robust_crit_df", _factory)
    # Ensure all current responses appear.
    if set(cdf["Resposta"].astype(str)) != set(names):
        cdf = _factory()
        ss["_robust_crit_df"] = cdf

    mode_opts = list(rob.MODES)
    mode_fmt = {m: rob.MODE_LABELS[m] for m in mode_opts}
    ed_key = f"robust_crit_ed_{sig}"
    _drop_preassigned_readonly(ed_key)
    ed = st.data_editor(
        cdf, num_rows="fixed", key=ed_key, hide_index=True, width="stretch",
        disabled=["Resposta"],
        column_config=labeled(cdf, {
            "Modo": st.column_config.SelectboxColumn(options=mode_opts,
                                                     format_func=lambda m: mode_fmt.get(m, m)),
            "Limite inferior": st.column_config.NumberColumn(format="%.6g"),
            "Limite superior": st.column_config.NumberColumn(format="%.6g"),
            "Alvo": st.column_config.NumberColumn(format="%.6g"),
            "Importância": st.column_config.NumberColumn(min_value=0.1, max_value=10.0, step=0.1),
            "Ativo": st.column_config.CheckboxColumn(label=tr("Ativo")),
        }),
    )
    ss["_robust_crit_df"] = ed
    criteria = rob.criteria_from_frame(ed)
    st.caption(("Importance is for ranking/visualization only — it does not enter overall desirability or replace "
        "acceptance. Incomplete criteria (blank limits) stay out of the analysis until filled in."))
    return criteria


def _robust_region_controls(factors, design_Xc):
    design_lo, design_hi = rob.experimental_bounds_coded(factors, design_Xc)
    k = len(factors)
    saved = ss.get("robust_settings") or {}
    c1, c2, c3 = st.columns(3)
    _ensure_widget("robust_n_levels", int(saved.get("n_levels", 11)))
    try:
        ss["robust_n_levels"] = int(min(max(3, int(ss["robust_n_levels"])), 50))
    except (TypeError, ValueError):
        ss["robust_n_levels"] = 11
    n_levels = int(c1.number_input(
        ("Levels per continuous factor"),
        min_value=3, max_value=50, key="robust_n_levels",
        help=("The grid is capped automatically (~40k points) to keep computation tractable.")))
    mode_labels = {
        rob.MEAN_MODE: ("Predicted mean"),
        rob.CONSERVATIVE_MODE: ("Conservative (95% PI)"),
    }
    _ensure_widget("robust_mode", saved.get("mode", rob.MEAN_MODE))
    if ss["robust_mode"] not in mode_labels:
        ss["robust_mode"] = rob.MEAN_MODE
    mode = c2.selectbox(("Acceptance mode"), list(mode_labels),
                        format_func=mode_labels.get, key="robust_mode",
                        help=(rob.MEAN_JOINT_NOTE + " " + rob.MARGINAL_PI_NOTE + " CI ≠ PI."))
    _ensure_widget("robust_bound_units", "real")
    units = c3.radio(("Show bounds in"),
                     ["real", "coded"], format_func=lambda u: ("Actual units")
                     if u == "real" else ("Coded (−1…+1)"),
                     horizontal=True, key="robust_bound_units")

    lower = np.array(saved["lower"], float) if saved.get("lower") is not None and len(saved["lower"]) == k \
        else design_lo.copy()
    upper = np.array(saved["upper"], float) if saved.get("upper") is not None and len(saved["upper"]) == k \
        else design_hi.copy()
    st.markdown("**" + ("Investigated region (no silent extrapolation beyond the experiment)") + "**")
    cols = st.columns(min(4, max(1, k)))
    for i, f in enumerate(factors):
        col = cols[i % len(cols)]
        if f.is_categorical:
            col.caption(f"{f.name}: " + ("categorical levels (discrete)"))
            continue
        lo_key, hi_key = f"robust_lo_{units}_{i}", f"robust_hi_{units}_{i}"
        lo_r, hi_r = float(f.to_real(design_lo[i])), float(f.to_real(design_hi[i]))
        if units == "real":
            _ensure_widget(lo_key, float(np.clip(f.to_real(lower[i]), lo_r, hi_r)))
            _ensure_widget(hi_key, float(np.clip(f.to_real(upper[i]), lo_r, hi_r)))
            _clamp_session_number(lo_key, lo_r, hi_r, lo_r)
            _clamp_session_number(hi_key, lo_r, hi_r, hi_r)
            a = col.number_input(f"{f.name} min", min_value=lo_r, max_value=hi_r, key=lo_key, format="%.6g")
            b = col.number_input(f"{f.name} max", min_value=lo_r, max_value=hi_r, key=hi_key, format="%.6g")
            lower[i], upper[i] = float(f.to_coded(a)), float(f.to_coded(b))
        else:
            _ensure_widget(lo_key, float(np.clip(lower[i], design_lo[i], design_hi[i])))
            _ensure_widget(hi_key, float(np.clip(upper[i], design_lo[i], design_hi[i])))
            _clamp_session_number(lo_key, float(design_lo[i]), float(design_hi[i]), float(design_lo[i]))
            _clamp_session_number(hi_key, float(design_lo[i]), float(design_hi[i]), float(design_hi[i]))
            a = col.number_input(f"{f.name} min (cod.)", min_value=float(design_lo[i]),
                                 max_value=float(design_hi[i]), key=lo_key, format="%.4f")
            b = col.number_input(f"{f.name} max (cod.)", min_value=float(design_lo[i]),
                                 max_value=float(design_hi[i]), key=hi_key, format="%.4f")
            lower[i], upper[i] = float(a), float(b)
    lower, upper, notices = rob.clamp_coded_bounds(factors, lower, upper, design_lo, design_hi)
    for n in notices:
        st.warning(n)
    return lower, upper, n_levels, mode, design_lo, design_hi


def _robust_ref_point(factors, lower, upper, *, key_prefix: str = "robust_ref"):
    """Reference / fixed-factor point. key_prefix must be unique per Streamlit tab call site."""
    k = len(factors)
    center = np.zeros(k)
    for i, f in enumerate(factors):
        if f.is_categorical:
            center[i] = 0.0
        else:
            center[i] = 0.5 * (lower[i] + upper[i])
    opt_best = _robust_opt_best_coded()
    opts = {
        "center": ("Center of investigated region"),
        "opt": ("Desirability optimum (reference)"),
        "custom": ("Custom values"),
    }
    if opt_best is None or len(opt_best) != k:
        opts.pop("opt", None)
    mode_key = f"{key_prefix}_mode"
    _ensure_widget(mode_key, "center")
    if ss[mode_key] not in opts:
        ss[mode_key] = "center"
    mode = st.radio(("Reference point / fixed factors"),
                    list(opts), format_func=opts.get, horizontal=True, key=mode_key)
    if mode == "opt" and opt_best is not None:
        ref = np.asarray(opt_best, float).copy()
    elif mode == "custom":
        ref = center.copy()
        cols = st.columns(min(4, max(1, k)))
        for i, f in enumerate(factors):
            col = cols[i % len(cols)]
            wk = f"{key_prefix}_{i}"
            if f.is_categorical:
                labels = f.levels
                _ensure_widget(wk, labels[0] if labels else "")
                if ss[wk] not in labels and labels:
                    ss[wk] = labels[0]
                lab = col.selectbox(f.name, labels, key=wk)
                ref[i] = float(labels.index(lab)) if lab in labels else 0.0
            else:
                lo_r, hi_r = float(f.to_real(lower[i])), float(f.to_real(upper[i]))
                _ensure_widget(wk, float(f.to_real(center[i])))
                _clamp_session_number(wk, lo_r, hi_r, float(f.to_real(center[i])))
                val = col.number_input(f.name, min_value=lo_r, max_value=hi_r, key=wk, format="%.6g")
                ref[i] = float(f.to_coded(val))
    else:
        ref = center
    for i, f in enumerate(factors):
        if not f.is_categorical:
            ref[i] = float(np.clip(ref[i], lower[i], upper[i]))
    return ref


def _run_design_space(fits, criteria, factors, lower, upper, n_levels, mode):
    design_Xc = _robust_design_Xc()
    kind = getattr(ss.design_info, "kind", None) if ss.design_info else None
    n_use = rob.auto_levels(sum(1 for f in factors if not f.is_categorical), n_levels)
    Xc = rob.build_prediction_grid(factors, lower, upper, n_levels=n_levels)
    if len(Xc) == 0:
        st.error(("Empty prediction grid."))
        return None
    with st.spinner((f"Evaluating {len(Xc)} points…")):
        result = rob.evaluate_design_space(
            fits, criteria, Xc, design_Xc, factors, mode=mode,
            design_kind=kind, n_levels_used=n_use)
    ss.robust_result = result
    ss.robust_settings = {
        "mode": mode, "n_levels": n_levels, "level": 0.95,
        "lower": lower, "upper": upper,
        "criteria": criteria,
        "criteria_table": rob.criteria_to_frame(criteria),
    }
    mark_dirty()
    return result


def render_robustness() -> None:
    fits, auto_fitted = current_fits()
    if not fits:
        st.info(("Fill in results and fit models in tab **3. Analysis** (or use the suggested model)."))
        return
    if auto_fitted:
        st.info(("Using suggested model for: ") + ", ".join(auto_fitted)
                + (". Analysis models take priority."))

    st.markdown(("This module evaluates **joint criterion acceptance** from the fitted surfaces. "
        "In predicted-mean mode, a condition passes when every active criterion is met by its predicted mean. "
        "In conservative mode, each response is judged by its own marginal prediction interval, and the "
        "condition passes only when every interval meets its criterion. That conservative intersection is "
        "not a simultaneous 95% prediction region and does not guarantee 95% joint coverage across responses. "
        "Mean-mode acceptance is not a probability of joint coverage. "
        "The module is independent of overall desirability (tab 4): high D does **not** imply robustness."))
    st.caption(("Predictions are block-averaged (block as a nuisance effect). Points outside the supported "
        "experimental region (e.g. corners not covered by Box–Behnken) are not classified as "
        "confidently robust. The % of acceptable points describes the grid — not a probability."))

    factors = ss.factors
    design_Xc = _robust_design_Xc()
    t_crit, t_space, t_viz, t_bound, t_conf, t_rep = st.tabs([
        ("Acceptance Criteria"),
        ("Design Space Analysis"),
        ("Robustness Visualization"),
        ("Boundary Conditions"),
        ("Confirmation Runs"),
        ("Export Report"),
    ])

    with t_crit:
        _plan_section(
            ("Acceptance criteria per response"),
            ("Set mode and limits. No domain example is preloaded; "
              "undefined limits stay blank and the criterion starts inactive."))
        criteria = _robust_criteria_editor(fits)
        avail = rob.classify_models(fits, criteria)
        not_definitive = [a for a in avail.values() if not a.design_space_ok]
        if not_definitive:
            st.warning(("Active criteria without a **reliable** model (marginal, exact fit, or unreliable): ")
                + ", ".join(f"{a.response} [{a.reliability}]" for a in not_definitive))
            st.caption(("A **definitive** Design Space robustness claim requires every mandatory criterion "
                "to have a reliable model. Marginal and exact-fit models are exploratory only; unreliable models "
                "are excluded from prediction-based acceptance. IP ok requires a reliable model."))
        st.markdown("**" + ("Model diagnostic status") + "**")
        show_table(rob.model_status_table(fits, criteria))
        for a in avail.values():
            label = {"reliable": ("reliable"),
                     "marginal": ("marginal"),
                     "unreliable": ("unreliable"),
                     "exact_fit": ("exact fit")}.get(a.reliability, a.reliability)
            st.caption(f"• {a.response}: **{label}**"
                       + (f" — {'; '.join(a.reliability_reasons)}" if a.reliability_reasons else ""))
            for w in a.warnings:
                if w not in a.reliability_reasons:
                    st.caption(f"  ⚠️ {w}")
        _drop_preassigned_readonly("robust_save_crit")
        if st.button(("Save criteria to project"), key="robust_save_crit"):
            ss.robust_settings = {
                **(ss.robust_settings or {}),
                "criteria": criteria,
                "criteria_table": rob.criteria_to_frame(criteria),
            }
            mark_dirty()
            st.success(("Criteria saved."))

    # Shared criteria from editor buffer or settings.
    if "_robust_crit_df" in ss and isinstance(ss["_robust_crit_df"], pd.DataFrame):
        criteria = rob.criteria_from_frame(ss["_robust_crit_df"])
    elif ss.get("robust_settings") and ss.robust_settings.get("criteria"):
        criteria = ss.robust_settings["criteria"]
    else:
        criteria = rob.default_criteria_for_responses(ss.responses or list(fits))

    with t_space:
        _plan_section(
            ("Prediction grid and joint criterion acceptance"),
            ("A point passes only when every complete active criterion passes. "
             "Mean mode applies those criteria to the predicted means. "
             "Conservative mode applies them to each response's marginal prediction interval."))
        lower, upper, n_levels, mode, design_lo, design_hi = _robust_region_controls(factors, design_Xc)
        if mode == rob.CONSERVATIVE_MODE:
            st.caption(rob.MARGINAL_PI_NOTE)
        else:
            st.caption(rob.MEAN_JOINT_NOTE)
        _drop_preassigned_readonly("robust_go_space")
        if st.button(("Compute design space"), key="robust_go_space"):
            _run_design_space(fits, criteria, factors, lower, upper, n_levels, mode)

        result = ss.get("robust_result")
        if result is not None:
            for note in result.notes:
                st.caption("• " + note)
            n = result.n_points
            frac = result.acceptance_fraction(confident_only=True)
            if not result.evaluable:
                st.error(("No **definitive** robust classification: mandatory criteria use a marginal "
                    "or unreliable model. No point is classified as definitively robust "
                    "(exploratory maps for marginal models may still appear)."))
            c = st.columns(4)
            c[0].metric(("Grid points"), n)
            c[1].metric(("% acceptable (supported or edge)"),
                        f"{100 * frac:.1f}%" if np.isfinite(frac) else "—")
            c[2].metric(("% acceptable (criteria only)"),
                        f"{100 * float(np.mean(result.overall)):.1f}%" if n and result.evaluable else "—")
            c[3].metric(("Active responses"),
                        len(rob.active_complete_criteria(criteria)))
            st.warning(("The percentage above describes the evaluated numerical grid. Do not interpret it as "
                "a probability that the method is robust in practice."))
            st.caption(("“Criteria only” counts points whose predictions meet the response limits. "
                        "It does not confirm experimental support."))
            fail_df = rob.failure_attribution(result, criteria)
            if len(fail_df):
                st.markdown("**" + ("Failures per response (predicted-mean mode)") + "**")
                show_table(fail_df)
                top = fail_df.iloc[0]
                st.info((f"Most limiting response: **{top['Resposta']}** "
                          f"({top['% falhas']:.1f}% of points)."))
            if result.unavailable:
                st.markdown("**" + ("Excluded / unreliable models") + "**")
                for u in result.unavailable:
                    st.write(f"- {u.response} [{u.reliability}]: "
                             + (u.reason or ("PI unavailable in conservative mode")))
            if result.model_report:
                st.markdown("**" + ("Model used per response") + "**")
                show_table(rob.model_status_table(fits, criteria))

            st.subheader(("Summary at reference point"))
            ref = _robust_ref_point(factors, lower, upper, key_prefix="robust_ref_space")
            summ = rob.summary_at_point(fits, criteria, ref, design_Xc, factors, mode=mode,
                                        design_kind=getattr(ss.design_info, "kind", None) if ss.design_info else None)
            ss.robust_settings = {**(ss.robust_settings or {}), "ref_coded": ref,
                                  "lower": lower, "upper": upper, "mode": mode, "n_levels": n_levels,
                                  "criteria": criteria, "criteria_table": rob.criteria_to_frame(criteria)}
            m1, m2, m3, m4 = st.columns(4)
            m1.metric(("Evaluable"),
                      ("Yes") if summ.get("evaluable", True) else ("No"))
            m2.metric(("Joint criterion acceptance"),
                      ("Yes") if summ["overall"] else ("No"))
            m3.metric(("Confidently robust"),
                      ("Yes") if summ["confident"] else ("No"))
            m4.metric(("Experimental support"), summ["support"])
            if summ["limiting"]:
                st.caption((f"Limiting response at this point: {summ['limiting']}"))
            show_table(summ["table"])
            st.caption(("Condition (actual units): ")
                       + ", ".join(f"{k}={v}" for k, v in summ["real"].items()))

            # Compare with desirability optimum if present.
            opt_x = _robust_opt_best_coded()
            if opt_x is not None and len(opt_x) == len(factors):
                st.markdown("**" + ("Comparison with the desirability optimum") + "**")
                st.caption(("Reference only — the D optimum does not define the robust region."))
                osum = rob.summary_at_point(fits, criteria, opt_x, design_Xc, factors, mode=mode,
                                            design_kind=getattr(ss.design_info, "kind", None) if ss.design_info else None)
                show_table(osum["table"])

    with t_viz:
        _plan_section(
            ("Contour maps (two factors; others held fixed)"),
            ("A 2D contour does not represent the entire experimental space."))
        result = ss.get("robust_result")
        if result is None:
            st.info(("Compute the design space in the previous tab."))
        else:
            rs = ss.robust_settings or {}
            lower = np.asarray(rs.get("lower", result.Xc.min(axis=0)), float)
            upper = np.asarray(rs.get("upper", result.Xc.max(axis=0)), float)
            mode = rs.get("mode", result.mode_used)
            ref = _robust_ref_point(factors, lower, upper, key_prefix="robust_ref_viz")
            num_idx = [i for i, f in enumerate(factors) if not f.is_categorical]
            if len(num_idx) < 2:
                st.warning(("At least two continuous factors are required for the contour."))
            else:
                c1, c2 = st.columns(2)
                lab = {i: factors[i].name for i in num_idx}
                _ensure_widget("robust_viz_x", num_idx[0])
                _ensure_widget("robust_viz_y", num_idx[1] if len(num_idx) > 1 else num_idx[0])
                if ss["robust_viz_x"] not in num_idx:
                    ss["robust_viz_x"] = num_idx[0]
                if ss["robust_viz_y"] not in num_idx or ss["robust_viz_y"] == ss["robust_viz_x"]:
                    ss["robust_viz_y"] = next(i for i in num_idx if i != ss["robust_viz_x"])
                ix = c1.selectbox(("X factor"), num_idx, format_func=lab.get, key="robust_viz_x")
                iy = c2.selectbox(("Y factor"), [i for i in num_idx if i != ix],
                                  format_func=lab.get, key="robust_viz_y")
                viz_modes = {
                    "overall": ("Joint criterion acceptance"),
                    "response": ("Single-response acceptance"),
                    "pred": ("Predicted value"),
                    "pi_width": ("Uncertainty (PI width)"),
                    "support": ("Experimental support"),
                }
                vm = st.selectbox(("Map"), list(viz_modes), format_func=viz_modes.get,
                                  key="robust_viz_kind")
                active_names = [c.response for c in rob.active_complete_criteria(criteria)
                                if c.response in fits]
                rsel = active_names[0] if active_names else list(fits)[0]
                if vm in ("response", "pred", "pi_width"):
                    rsel = st.selectbox(("Response"), active_names or list(fits),
                                        key="robust_viz_resp")

                fixed_txt = ", ".join(
                    f"{factors[k].name}={factors[k].to_real(ref[k]) if not factors[k].is_categorical else factors[k].levels[int(round(ref[k]))]}"
                    for k in range(len(factors)) if k not in (ix, iy)
                )
                st.info((f"Fixed factors: {fixed_txt or '(none)'}"))

                def _slice_accept(X):
                    # Evaluate acceptance on the fly for the 2D slice (matches full logic).
                    sub = rob.evaluate_design_space(
                        fits, criteria, X, design_Xc, factors, mode=mode,
                        design_kind=getattr(ss.design_info, "kind", None) if ss.design_info else None)
                    return sub.confidently_robust.astype(float)

                if vm == "overall":
                    fig = pl.acceptance_contour(
                        factors, ix, iy, ref, lower, upper, _slice_accept,
                        ("Joint criterion acceptance (supported or edge)"),
                        mark=_robust_opt_best_coded(),
                        mark_name=("D optimum (ref.)"))
                    show(fig, "robust_map_overall")
                elif vm == "response":
                    crit = next((c for c in criteria if c.response == rsel), None)

                    def zf(X):
                        y = fits[rsel].predict(X)
                        return rob.evaluate_array(y, crit).astype(float) if crit else np.zeros(len(X))

                    fig = pl.acceptance_contour(
                        factors, ix, iy, ref, lower, upper, zf,
                        (f"Acceptance — {rsel}"))
                    show(fig, f"robust_map_resp_{rsel}")
                elif vm == "pred":
                    fig = pl.acceptance_contour(
                        factors, ix, iy, ref, lower, upper, fits[rsel].predict,
                        (f"Predicted — {rsel}"),
                        binary=False, ztitle=rsel)
                    show(fig, f"robust_map_pred_{rsel}")
                elif vm == "pi_width":
                    def zf(X):
                        tab = fits[rsel].intervals(X)
                        a = tab.get("IP 95% inf")
                        b = tab.get("IP 95% sup")
                        if a is None:
                            return np.full(len(X), np.nan)
                        return (b.to_numpy(float) - a.to_numpy(float))

                    fig = pl.acceptance_contour(
                        factors, ix, iy, ref, lower, upper, zf,
                        (f"95% PI width — {rsel}"),
                        binary=False, ztitle="IP")
                    show(fig, f"robust_map_pi_{rsel}")
                else:
                    lev_fit = rob.leverage_reference_fit(fits, criteria)
                    if lev_fit is None:
                        st.caption(("No eligible exploratory model is available for prediction leverage. "
                                    "This map uses the convex hull and nearest-neighbor distance only."))
                    else:
                        st.caption((f"Prediction leverage on this map uses the model for {lev_fit.response}, "
                                    "the first eligible exploratory response in criterion order. "
                                    "The design-space percentage uses that same model."))

                    def zf(X, _fit=lev_fit):
                        sup = rob.assess_design_support(
                            factors, design_Xc, X, _fit,
                            design_kind=getattr(ss.design_info, "kind", None) if ss.design_info else None)
                        out = np.full(len(X), pl.SUPPORT_Z_EXTRAP)
                        out[sup.flag == rob.SUPPORT_INDETERMINATE] = pl.SUPPORT_Z_INDETERMINATE
                        out[sup.flag == rob.SUPPORT_EDGE] = pl.SUPPORT_Z_EDGE
                        out[sup.flag == rob.SUPPORT_OK] = pl.SUPPORT_Z_OK
                        return out

                    fig = pl.support_contour(
                        factors, ix, iy, ref, lower, upper, zf,
                        ("Experimental design support"))
                    show(fig, "robust_map_support")

    with t_bound:
        _plan_section(
            ("Method robustness (OFAT at nominal point)"),
            ("Idea: fix the method (e.g. optimum), predict the responses, and **one factor at a time** "
              "find how far that factor can move before predictions leave the acceptance criteria. "
              "If the nominal point itself fails, the table reports the nearest acceptable interval "
              "and does not describe it as a tolerance around that point. "
              "Not the Cartesian product of the intervals (guaranteed 5D region)."))
        rs = ss.get("robust_settings") or {}
        # Bounds: prefer saved robustness region; else coded experimental box.
        if rs.get("lower") is None or rs.get("upper") is None:
            design_lo, design_hi = rob.experimental_bounds_coded(factors, design_Xc)
            lower, upper = design_lo, design_hi
        else:
            lower = np.asarray(rs["lower"], float)
            upper = np.asarray(rs["upper"], float)
        mode = rs.get("mode", rob.MEAN_MODE)
        if mode == rob.CONSERVATIVE_MODE:
            st.caption(rob.MARGINAL_PI_NOTE)
        else:
            st.caption(rob.MEAN_JOINT_NOTE)
        ref = _robust_ref_point(factors, lower, upper, key_prefix="robust_ref_bound")
        # Show predicted responses at the nominal method (what OFAT starts from).
        _drop_preassigned_readonly("robust_go_bound")
        if st.button(("Compute OFAT robustness at point"),
                     key="robust_go_bound"):
            with st.spinner(("Predicting at the point and sweeping each factor…")):
                point = rob.summary_at_point(
                    fits, criteria, ref, design_Xc, factors, mode=mode,
                    design_kind=getattr(ss.design_info, "kind", None) if ss.design_info else None)
                bdf = rob.boundary_table(
                    fits, criteria, ref, factors, lower, upper, mode=mode, strict=False,
                    design_Xc=design_Xc,
                    design_kind=getattr(ss.design_info, "kind", None) if ss.design_info else None)
            ss["_robust_bound_df"] = bdf
            ss["_robust_bound_point"] = point
            ss.robust_settings = {**(ss.get("robust_settings") or {}), "ref_coded": ref.copy(),
                                  "lower": lower, "upper": upper, "mode": mode, "criteria": criteria}
            mark_dirty()
        if ss.get("_robust_bound_point") is not None:
            pt = ss["_robust_bound_point"]
            st.markdown("**" + ("Predicted responses at the nominal point") + "**")
            show_table(pt["table"])
            if not pt.get("evaluable"):
                st.caption(("Some criteria use an unreliable/marginal model — the OFAT below uses only "
                    "responses with a usable prediction (reliable/marginal)."))
        if ss.get("_robust_bound_df") is not None:
            bound_df = ss["_robust_bound_df"]
            st.markdown("**" + ("One-factor acceptance interval (other factors fixed at the nominal point)") + "**")
            show_table(bound_df)
            if "Contém nominal" in bound_df.columns and (~bound_df["Contém nominal"].astype(bool)).any():
                st.warning(("At least one factor's nominal value fails the acceptance criteria. "
                    "For that factor the minimum and maximum are not a tolerance around the nominal point, "
                    "and Δ− / Δ+ are blank."))
            st.caption(("When “Contains nominal point” is true, Δ− / Δ+ are how far that factor can "
                "decrease or increase from the nominal point while the predicted criteria still pass. "
                "When the nominal point fails, those columns are blank. The minimum and maximum are then "
                "either an acceptable interval that does not contain the nominal point, or there is no "
                "acceptable node. This default checks response criteria and does not confirm "
                "experimental support. Criteria with an unreliable model are left out of the AND."))

    with t_conf:
        _plan_section(
            ("Experimental confirmation plan"),
            ("Entering observations does not automatically refit the model."))
        rs = ss.get("robust_settings") or {}
        result = ss.get("robust_result")
        candidates = {}
        opt_x = _robust_opt_best_coded()
        if opt_x is not None and len(opt_x) == len(factors):
            candidates[("Desirability optimum")] = opt_x
        if result is not None:
            cen = rob.acceptance_center(result)
            if cen is not None:
                candidates[("Center of acceptable region")] = cen
            near = rob.near_boundary_points(result, n=3)
            for i, pt in enumerate(near):
                candidates[(f"Near boundary #{i + 1}")] = pt
        if rs.get("ref_coded") is not None:
            candidates[("Current reference point")] = np.asarray(rs["ref_coded"], float)

        pick = st.multiselect(("Candidate conditions"),
                              list(candidates), default=list(candidates)[:2], key="robust_conf_pick")
        st.markdown("**" + ("Or enter a condition (actual units)") + "**")
        manual = np.zeros(len(factors))
        mc = st.columns(min(4, max(1, len(factors))))
        use_manual = st.checkbox(("Include manual condition"),
                                 key="robust_conf_manual")
        if use_manual:
            for i, f in enumerate(factors):
                col = mc[i % len(mc)]
                if f.is_categorical:
                    lab = col.selectbox(f.name, f.levels, key=f"robust_conf_m_{i}")
                    manual[i] = float(f.levels.index(lab))
                else:
                    manual[i] = float(f.to_coded(col.number_input(
                        f.name, value=float(f.center), key=f"robust_conf_m_{i}", format="%.6g")))

        if st.button(("Build confirmation table"), key="robust_conf_go"):
            rows_x = [candidates[p] for p in pick if p in candidates]
            if use_manual:
                rows_x.append(manual)
            if not rows_x:
                st.warning(("Select at least one condition."))
            else:
                Xc = np.vstack(rows_x)
                mode = (ss.get("robust_settings") or {}).get("mode", rob.MEAN_MODE)
                conf = rob.confirmation_predictions(fits, criteria, Xc, factors, mode=mode)
                ss.robust_confirm = conf
        conf = ss.get("robust_confirm")
        if conf is not None and len(conf):
            show_table(conf)
            st.download_button(
                ("Download plan (CSV)"),
                conf.to_csv(index=False).encode("utf-8-sig"),
                ("robustness_confirmation.csv"),
                "text/csv", key="robust_conf_csv")
            st.download_button(
                ("Download plan (Excel)"),
                to_excel({"Confirmação": conf}),
                ("robustness_confirmation.xlsx"),
                key="robust_conf_xlsx")

            st.markdown("**" + ("Enter observed values (optional)") + "**")
            obs_df = conf[["Corrida", "Resposta"]].drop_duplicates().copy()
            obs_df["Observado"] = np.nan
            oed = st.data_editor(obs_df, num_rows="fixed", key="robust_obs_ed", hide_index=True)
            if st.button(("Compare predicted vs observed"),
                         key="robust_obs_go"):
                observed = {}
                for _, r in oed.iterrows():
                    if pd.notna(r["Observado"]):
                        observed[(int(r["Corrida"]), str(r["Resposta"]))] = float(r["Observado"])
                cmp = rob.compare_observed(conf, observed)
                ss["_robust_obs_cmp"] = cmp
            if ss.get("_robust_obs_cmp") is not None:
                show_table(ss["_robust_obs_cmp"])
                st.caption(("Comparison only. To fold data into the model, use Augment design on the Data tab — "
                    "there is no automatic refit here."))

    with t_rep:
        _plan_section(
            ("Robustness / design-space report"),
            ("Distinguishes model-based prediction from experimentally confirmed robustness."))
        result = ss.get("robust_result")
        rs = ss.get("robust_settings") or {}
        if result is None:
            st.info(("Compute the design space to enable the report."))
            return
        from datetime import datetime, timezone
        lines = []
        lines.append("# " + ("Report — Robustness & design space"))
        lines.append("")
        lines.append((f"Date: {datetime.now(timezone.utc).isoformat()}"))
        lines.append((f"DoE Studio version: {__version__}"))
        if ss.design_info:
            lines.append((f"Design: {ss.design_info.name} ({ss.design_info.kind}), "
                           f"{ss.design_info.n_runs} runs"))
        lines.append("")
        lines.append("## " + ("1. Factors and region"))
        for f in factors:
            lines.append(f"- {f.name}: {f.low} … {f.high} {f.unit}".rstrip())
        lines.append("")
        lines.append("## " + ("2. Fitted models"))
        for name, fit in fits.items():
            lines.append(f"- **{name}**: {fit.transform}; "
                         + (f"residual df={fit.df_resid}; R²={fit.stats.get('R²', float('nan')):.4g}"))
            for w in fit.warnings or []:
                lines.append(f"  - ⚠️ {w}")
        lines.append("")
        lines.append("## " + ("3. Active criteria"))
        for c in rob.active_complete_criteria(criteria):
            lines.append(f"- {c.response}: mode={c.mode}, L={c.low}, U={c.high}, target={c.target}")
        lines.append("")
        lines.append("## " + ("4. Methodology"))
        lines.append((f"Mode: {result.mode_used}; levels/factor≈{result.n_levels_used}; points={result.n_points}. "
            + (rob.MARGINAL_PI_NOTE if result.mode_used == rob.CONSERVATIVE_MODE else rob.MEAN_JOINT_NOTE)
            + " "
            "Support via convex hull / distance / leverage. "
            "Indeterminate support is a separate status from extrapolation. "
            "The criteria-only percentage evaluates response criteria and does not confirm experimental support. "
            "Block-averaged predictions. "
            "Acceptable fraction is NOT a robustness probability. "
            "Overall desirability was NOT used as a surrogate."))
        for note in result.notes:
            lines.append(f"- {note}")
        lines.append("")
        lines.append("## " + ("5. Grid result"))
        frac = result.acceptance_fraction(confident_only=True)
        lines.append((f"% acceptable (supported or edge): {100 * frac:.2f}%"))
        fail_df = rob.failure_attribution(result, criteria)
        if len(fail_df):
            lines.append(fail_df.to_string(index=False))
        lines.append("")
        lines.append("## " + ("6. Limitations"))
        lines.append(("This report is based on response-surface model predictions. It does not by itself constitute "
            "method validation or experimental proof of robustness. Confirm critical conditions in the lab."))
        report_md = "\n".join(lines)
        st.markdown(report_md)
        st.download_button(
            ("Download report (Markdown)"),
            report_md.encode("utf-8"),
            ("robustness_report.md"),
            key="robust_rep_md")
        sheets = {
            ("Failures"): fail_df,
            ("Criteria"): rob.criteria_to_frame(criteria),
        }
        if ss.get("_robust_bound_df") is not None:
            sheets[("OFAT boundaries")] = ss["_robust_bound_df"]
        if ss.get("robust_confirm") is not None:
            sheets[("Confirmation")] = ss.robust_confirm
        st.download_button(
            ("Download annexes (Excel)"),
            to_excel(sheets),
            ("robustness_annexes.xlsx"),
            key="robust_rep_xlsx")


with tab_rob:
    _plan_section(
        ("Robustness & Design Space"),
        ("Joint criterion acceptance of the active criteria, "
          "with model uncertainty and design support."))
    render_robustness()

with tab_help:
    _plan_section(
        ("User guide"),
        ("Quick reference for the workflow and concepts used in the tabs."))
    st.markdown(gd.guide())

with tab_about:
    _plan_section(
        ("About DoE Studio"),
        ("Version, methodological foundations and verified references."))
    st.markdown(ab.about_markdown())

# --------------------------------------------------------------------------- #
# Project file commands (sidebar)
# --------------------------------------------------------------------------- #
def render_project_panel() -> None:
    st.header(("Project"))
    # Values live only in session_state keys (set by apply_state / user edits) — do not pass
    # a default value alongside key= (Streamlit warns and can fight restores).
    ss.setdefault("proj_name_input", ss.project_name or "")
    ss.setdefault("proj_desc_input", ss.project_meta.get("description") or "")
    name = st.text_input(("Project name"), key="proj_name_input")
    if name != (ss.project_name or ""):
        ss.project_name = name
        ss.project_meta["name"] = name
        mark_dirty()
    desc = st.text_area(("Description (optional)"),
                        key="proj_desc_input", height=68)
    if desc != (ss.project_meta.get("description") or ""):
        ss.project_meta["description"] = desc
        mark_dirty()

    status = ("Unsaved changes") if ss.dirty else ("Saved / no changes")
    path_lab = Path(ss.project_path).name if ss.project_path else ("(no file yet)")
    st.caption(f"{status} · {path_lab} · v{__version__}")
    if ss.get("open_flash"):
        st.success(ss.open_flash)
        ss.open_flash = None
    for n in ss.project_notices or []:
        st.warning(n)

    c1, c2 = st.columns(2)
    if c1.button(("New"), width="stretch",
                 help=("Discards the current project and starts a blank design.")):
        if ss.dirty and not ss.get("confirm_new"):
            ss.confirm_new = True
            st.rerun()
        else:
            clear_project_to_new()
            ss.confirm_new = False
            st.rerun()
    if ss.get("confirm_new"):
        st.warning(("There are unsaved changes. Click **New** again to discard them, "
                     "or save the project first."))

    up = st.file_uploader(("Open project (.doestudio)"),
                          type=["doestudio"], key="proj_uploader",
                          help=("Native DoE Studio file. Double-click (after Associate_Doestudio.bat) "
                                 "or the command line also open the project."))
    if up is not None:
        token = (up.name, up.size)
        if ss.get("upload_project_id") != token:
            if ss.dirty and ss.get("upload_project_id") != ("pending", token):
                ss.upload_project_id = ("pending", token)
                st.warning(("There are unsaved changes. Upload the file again to open it anyway."))
            else:
                # Defer apply_state to the next run so widget keys (lang, sty_*, exp_type, …)
                # can be written before their widgets are instantiated.
                schedule_open_project(
                    up.getvalue(), name=Path(up.name).stem,
                    success=(f"Opened project: {up.name}"))
                ss.upload_project_id = token
                st.rerun()

    def _mark_saved() -> None:
        ss.dirty = False
        clear_recovery_snapshot()

    # Always write a real file on Salvar. Browser download_button alone is unreliable
    # (serves the previous run's bytes when edits + click race). Disk write after tabs
    # have flushed editors is the source of truth; download is only a spare copy.
    save_err = None
    save_path_msg = None
    if c2.button(("Save"), width="stretch", key="proj_save_disk", type="primary",
                 help=("Writes the .doestudio to disk with current goals, manual candidate, models and data.")):
        try:
            payload, dl_name = prepare_project_export()
            if ss.project_path:
                out = write_project_file(payload, Path(ss.project_path))
            else:
                out = write_project_file(payload, default_downloads_dir() / dl_name)
            ss.project_path = str(out)
            _mark_saved()
            save_path_msg = str(out)
        except OSError as exc:
            save_err = (f"Could not write to disk: {exc}")
        except Exception as exc:  # noqa: BLE001
            save_err = (f"Could not build the file: {exc}")

    if st.button(("Save as…"), width="stretch", key="proj_saveas_disk",
                 help=("Writes a new copy to Downloads (checksum in the name) and switches to that file.")):
        try:
            payload, dl_name = prepare_project_export()
            out = write_project_file(payload, default_downloads_dir() / dl_name)
            ss.project_path = str(out)
            _mark_saved()
            save_path_msg = str(out)
        except OSError as exc:
            save_err = (f"Could not write to disk: {exc}")
        except Exception as exc:  # noqa: BLE001
            save_err = (f"Could not build the file: {exc}")

    if save_path_msg:
        st.success((f"Saved to:\n`{save_path_msg}`\nOpen **this** file to see your changes."))
        if ss.project_path:
            st.caption(("Later Save clicks overwrite the same path."))

    ready = bool(ss.get("_prepared_export_ready")) and isinstance(ss.get("_prepared_export"), (bytes, bytearray))
    if ready:
        payload = bytes(ss["_prepared_export"])
        dl_name = str(ss.get("_prepared_export_name") or project_download_name(payload))
        crc = zlib.crc32(payload) & 0xFFFFFFFF
        st.download_button(
            ("Download copy (.doestudio)"),
            data=payload,
            file_name=dl_name,
            width="stretch",
            key=f"proj_prepared_download_{crc:08x}",
            mime="application/vnd.doestudio+zip",
            on_click="ignore",
            help=("Optional browser copy. Save already wrote the file to disk."),
        )
    if save_err:
        st.error(save_err)
    if ss.project_path:
        st.caption((f"Current file: `{ss.project_path}`"))
    st.caption((".doestudio stores the full project (data, models, goals, optimization, manual candidate, robustness). "
        "**Save** writes to disk — then open that file."))


def render_examples_panel() -> None:
    with st.expander(("📚 Examples"), expanded=False):
        st.caption(("Loads a complete experiment so you can explore the workflow."))
        if st.button(("Example: process (Box-Behnken + catalyst)"),
                     width="stretch"):
            example_process()
            st.rerun()
        if st.button(("Example: mixture (yarn elongation)"),
                     width="stretch"):
            example_mixture()
            st.rerun()
        if st.button(("Example: mixture + process (formulation x cure)"),
                     width="stretch"):
            example_combined()
            st.rerun()


with st.sidebar:
    render_project_panel()
    if ss.base_data is not None:
        st.success((f"{len(ss.data)} runs | {len(ss.factors)} factors | {len(ss.responses)} responses"))
        st.download_button(("Save data (Excel)"),
                           workbook(ss.data, ss.factors, ss.responses, ss.design_info, ss.block_col),
                           ("doe_data.xlsx"), width="stretch")
    st.caption(("Data stay in session memory until you save a .doestudio or Excel file. "
        "A local draft is kept if the session drops; still save important treatment work."))
    render_examples_panel()
    style_panel()
    st.caption(("Workflow: Design → Data → Analysis → Optimization. Details in the **Guide** tab "
                 "(and **ℹ️ What does this mean?** next to results)."))

# Periodic recovery while dirty (covers edits that did not call mark_dirty again this minute).
maybe_autosave_recovery()
