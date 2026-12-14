"""Publication Figures workspace. Plotly charts are not changed here."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from . import publication as pub
from . import robustness as rob
from .analysis import coded_data
from .designs import Factor

_FIGURES = (
    ("factorial_cube", "Factorial design cube"),
    ("effects", "Standardized effects"),
    ("observed_predicted", "Observed versus fitted"),
    ("ccd_cube", "Central composite design"),
    ("surfaces", "Response surfaces"),
    ("desirability", "Desirability contour"),
    ("acceptance", "Acceptance maps"),
    ("ofat", "OFAT acceptance intervals"),
    ("operating_point", "Operating-point uncertainty"),
)


def _style_from_widgets() -> pub.PublicationStyle:
    return pub.PublicationStyle(
        width=float(st.session_state.get("pub_width", 7.2)),
        height=float(st.session_state.get("pub_height", 4.6)),
        font_size=float(st.session_state.get("pub_font", 9.0)),
    )


def _numeric(factors: list[Factor]) -> list[int]:
    return [i for i, f in enumerate(factors) if not f.is_categorical and f.kind == "numeric"]


def _reference(factors, opt_result, choice: str) -> np.ndarray:
    k = len(factors)
    center = np.zeros(k)
    for i, factor in enumerate(factors):
        if factor.is_categorical:
            center[i] = 0.0
    if choice == "optimum" and opt_result is not None:
        coded = np.asarray(opt_result[1], float)
        if coded.ndim == 2 and len(coded) and coded.shape[1] == k:
            return coded[0].copy()
    return center


def _signature(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, default=str)


def _build(kind, data, factors, fits, opt_result, robust_settings, design_kind, style):
    responses = list(st.session_state.get("pub_responses") or list(fits))
    numeric = _numeric(factors)
    ix = int(st.session_state.get("pub_ix", numeric[0] if numeric else 0))
    iy = int(st.session_state.get("pub_iy", numeric[1] if len(numeric) > 1 else 0))
    ref_choice = st.session_state.get("pub_ref", "center")
    ref = _reference(factors, opt_result, ref_choice) if factors else np.zeros(0)
    if kind == "factorial_cube":
        return pub.design_cube(data, factors, scheme="screening", style=style)
    if kind == "ccd_cube":
        return pub.design_cube(data, factors, scheme="ccd", style=style)
    if kind == "effects":
        return pub.standardized_effects(fits, responses, style=style)
    if kind == "observed_predicted":
        return pub.observed_versus_fitted(fits, responses, design=data, style=style)
    if kind == "surfaces":
        return pub.response_surfaces(fits, responses, ix=ix, iy=iy, ref=ref, style=style)
    if kind == "desirability":
        if opt_result is None:
            raise pub.PublicationError("Run the optimization before drawing the desirability contour.")
        return pub.desirability_contour(
            fits, opt_result[2], factors, np.asarray(opt_result[1][0], float), ix=ix, iy=iy, style=style,
        )
    criteria = list((robust_settings or {}).get("criteria") or [])
    design_Xc = coded_data(data, factors) if data is not None and factors else np.zeros((0, 0))
    if kind == "acceptance":
        return pub.acceptance_maps(
            fits, criteria, factors, design_Xc, ref, ix=ix, iy=iy, design_kind=design_kind, style=style,
        )
    if kind == "ofat":
        lower = np.asarray((robust_settings or {}).get("lower", np.full(len(factors), -1.0)), float)
        upper = np.asarray((robust_settings or {}).get("upper", np.full(len(factors), 1.0)), float)
        if lower.shape != (len(factors),):
            lower, upper = rob.experimental_bounds_coded(factors, design_Xc)
        tables = {}
        for mode in (rob.MEAN_MODE, rob.CONSERVATIVE_MODE):
            for strict in (False, True):
                tables[f"{mode}, strict={strict}"] = rob.boundary_table(
                    fits, criteria, ref, factors, lower, upper, strict=strict, mode=mode,
                    design_Xc=design_Xc, design_kind=design_kind,
                )
        return pub.ofat_intervals(tables, factors, ref, primary="mean, strict=False", style=style)
    if kind == "operating_point":
        mode = (robust_settings or {}).get("mode", rob.MEAN_MODE)
        summary = rob.summary_at_point(
            fits, criteria, ref, design_Xc, factors, mode=mode, design_kind=design_kind,
        )
        return pub.operating_point_assessment(summary["table"], style=style)
    raise pub.PublicationError(f"Unknown figure type: {kind}")


def render(data, factors, fits, opt_result, robust_settings, design_kind) -> None:
    st.caption(
        "Matplotlib figures from the design, fits, optimization, and robustness results already in this "
        "session. The Plotly charts on the other tabs are unchanged."
    )
    labels = {key: label for key, label in _FIGURES}
    kind = st.selectbox(
        "Figure",
        [key for key, _label in _FIGURES],
        format_func=labels.get,
        key="pub_kind",
    )
    c1, c2, c3 = st.columns(3)
    c1.number_input("Width (in)", min_value=4.0, max_value=14.0, value=7.2, step=0.1, key="pub_width")
    c2.number_input("Height (in)", min_value=3.0, max_value=12.0, value=4.8, step=0.1, key="pub_height")
    c3.number_input("Font size", min_value=7.0, max_value=14.0, value=9.0, step=0.5, key="pub_font")

    if fits:
        st.multiselect("Responses", list(fits), default=list(fits), key="pub_responses")
    numeric = _numeric(factors or [])
    if kind in {"surfaces", "desirability", "acceptance"} and len(numeric) >= 2:
        names = {i: factors[i].name for i in numeric}
        a, b = st.columns(2)
        a.selectbox("Horizontal factor", numeric, format_func=names.get, key="pub_ix")
        b.selectbox("Vertical factor", numeric, format_func=names.get, key="pub_iy")
        if int(st.session_state.get("pub_ix", -1)) == int(st.session_state.get("pub_iy", -2)):
            st.warning("Choose two different factors.")
    if kind in {"surfaces", "acceptance", "ofat", "operating_point"}:
        options = ["center"]
        if opt_result is not None:
            options.append("optimum")
        st.radio(
            "Reference point",
            options,
            format_func=lambda v: "Coded center" if v == "center" else "Desirability optimum",
            horizontal=True,
            key="pub_ref",
        )
    if data is None or not factors:
        st.info("Create or open a design first.")
        return

    style = _style_from_widgets()
    sig = _signature({
        "kind": kind,
        "responses": list(st.session_state.get("pub_responses") or []),
        "ix": st.session_state.get("pub_ix"),
        "iy": st.session_state.get("pub_iy"),
        "ref": st.session_state.get("pub_ref"),
        "width": style.width,
        "height": style.height,
        "font": style.font_size,
        "n_runs": 0 if data is None else len(data),
        "n_fits": len(fits),
    })
    if st.button("Generate figure", key="pub_generate"):
        try:
            fig = _build(kind, data, factors, fits, opt_result, robust_settings, design_kind, style)
        except (pub.PublicationError, ValueError) as exc:
            st.error(str(exc))
            return
        st.pyplot(fig)
        ss = st.session_state
        ss["_pub_sig"] = sig
        ss["_pub_png300"] = pub.figure_bytes(fig, "png", 300)
        ss["_pub_png600"] = pub.figure_bytes(fig, "png", 600)
        ss["_pub_pdf"] = pub.figure_bytes(fig, "pdf")
        ss["_pub_svg"] = pub.figure_bytes(fig, "svg")
        ss["_pub_stem"] = kind
        plt.close(fig)
    elif st.session_state.get("_pub_sig") == sig and st.session_state.get("_pub_png300"):
        st.image(st.session_state["_pub_png300"])

    if st.session_state.get("_pub_sig") == sig and st.session_state.get("_pub_png600"):
        stem = st.session_state.get("_pub_stem", "figure")
        d1, d2, d3, d4 = st.columns(4)
        d1.download_button("PNG 300 dpi", st.session_state["_pub_png300"], f"{stem}_300dpi.png", "image/png")
        d2.download_button("PNG 600 dpi", st.session_state["_pub_png600"], f"{stem}_600dpi.png", "image/png")
        d3.download_button("PDF", st.session_state["_pub_pdf"], f"{stem}.pdf", "application/pdf")
        d4.download_button("SVG", st.session_state["_pub_svg"], f"{stem}.svg", "image/svg+xml")
        st.caption("PNG is raster at the selected resolution. PDF and SVG are vector drawings of the same figure.")
