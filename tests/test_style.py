"""Charts in both languages, global style and per-chart overrides; Box-Cox, interpretation and design evaluation.

Run with:  .venv\\Scripts\\python.exe tests\\test_style.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import evaluate as ev  # noqa: E402
from doe import interpret as ip  # noqa: E402
from doe import plots as pl  # noqa: E402
from doe import style as sty  # noqa: E402
from doe.i18n import set_lang, to_internal, tr, tr_df  # noqa: E402
from doe.model import candidate_terms  # noqa: E402
from doe.optimize import Goal  # noqa: E402


def _ccd_fit():
    a = np.sqrt(2)
    Xc = np.array([[-1, -1], [-1, 1], [1, -1], [1, 1], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0],
                   [a, 0], [-a, 0], [0, a], [0, -a]])
    y = np.array([76.5, 77.0, 78.0, 79.5, 79.9, 80.3, 80.0, 79.7, 79.8, 78.4, 75.6, 78.5, 77.0])
    factors = [ds.Factor("Tempo", 80, 90, "min"), ds.Factor("Temperatura", 170, 180, "F")]
    return an.fit_model(Xc, y, candidate_terms(factors, "quadratic"), factors, "Rendimento")


def _mixture_fit():
    pts = {(1, 0, 0): [11.0, 12.4], (0.5, 0.5, 0): [15.0, 14.8, 16.1], (0, 1, 0): [8.8, 10.0],
           (0, 0.5, 0.5): [10.0, 9.7, 11.8], (0, 0, 1): [16.8, 16.0], (0.5, 0, 0.5): [17.7, 16.4, 16.6]}
    Xc = np.array([p for p, ys in pts.items() for _ in ys], float)
    y = np.array([v for ys in pts.values() for v in ys])
    f = ds.mixture_factors(["PE", "PS", "PP"], [0, 0, 0], [1, 1, 1], 1.0)
    return an.fit_model(Xc, y, candidate_terms(f, "quadratic"), f, "Elongação")


def _all_figures():
    fit, mix = _ccd_fit(), _mixture_fit()
    ref, mref = np.zeros(2), np.full(3, 1 / 3)
    lo, hi = -np.ones(2), np.ones(2)
    goals = {"Rendimento": Goal("max", 76, 80.5)}
    mgoals = {"Elongação": Goal("max", 9, 18)}
    bc = an.box_cox(fit)
    e = ev.evaluate_design(fit.Xc, fit.factors, "quadratic")
    return {
        "pareto": pl.pareto_chart(fit), "half": pl.half_normal_plot(fit), "main": pl.main_effects_plot(fit),
        "inter": pl.interaction_plot(fit, 0, 1, ref), "pert": pl.perturbation_plot(fit, ref),
        "surf": pl.surface_3d(fit, 0, 1, ref), "cont": pl.contour_plot(fit, 0, 1, ref),
        "resid": pl.residual_plots(fit), "boxcox": pl.box_cox_plot(bc, "Rendimento"), "fds": pl.fds_plot(e["fds"]),
        "tern": pl.ternary_contour(mix, (0, 1, 2), mref), "ternsurf": pl.ternary_surface(mix, (0, 1, 2), mref),
        "binary": pl.binary_mixture_plot(mix, 0, 1, mref), "cox": pl.trace_plot(mix, mref),
        "dcont": pl.desirability_contour({"Rendimento": fit}, goals, 0, 1, ref, lo, hi, ref),
        "dtern": pl.desirability_ternary({"Elongação": mix}, mgoals, (0, 1, 2), mref, mref),
        "mark": pl.mark_point(pl.contour_plot(fit, 0, 1, ref, False), fit, ref, (0, 1)),
    }


def test_figures_are_english():
    set_lang("pt")
    sty.set_style({})
    ignored = {k: sty.apply_global(f).layout.title.text for k, f in _all_figures().items()}
    set_lang("en")
    sty.set_style({})
    titles = {k: sty.apply_global(f).layout.title.text for k, f in _all_figures().items()}
    assert titles == ignored
    assert "Pareto" in titles["pareto"]
    assert "Pareto" in titles["pareto"] and "efeitos" not in titles["pareto"].lower()


def test_global_style_and_overrides():
    set_lang("pt")
    sty.set_style({"colorscale": "Plasma", "reverse_scale": True, "font_family": "Georgia", "axis_color": "#ff0000",
                   "axis_title_color": "#00ff00", "axis_title_bold": True, "palette": "Set1"})
    for name, fig in _all_figures().items():
        sty.apply_global(fig)
        assert fig.layout.font.family == "Georgia", name
        texts, colors = sty.text_slots(fig), sty.color_slots(fig)
        assert texts[0][0] == "title"
        ov = {slot: f"Novo {k}" for k, (slot, _, _) in enumerate(texts)}
        ov.update({slot: "#123456" for slot, _, _ in colors})
        if sty.has_colorscale(fig):
            ov.update({"cs": "Cividis", "csr": True})
        ov["h"] = 640
        fig = sty.apply_overrides(fig, ov)
        fig.to_json()
        assert fig.layout.title.text == "Novo 0", name
        assert fig.layout.height == 640
        for slot, _, _ in texts[1:]:
            kind, *rest = slot.split(":")
            if kind == "ax":
                assert fig.layout[rest[0]].title.text.startswith("Novo"), (name, slot)
        for slot, _, _ in colors:
            if slot.startswith("pc:"):
                i, j = map(int, slot.split(":")[1:])
                assert fig.data[i].marker.color[j] == "#123456", (name, slot)
    sty.set_style({})


def test_chart_width_and_font_overrides():
    sty.set_style({})
    fig = sty.apply_global(pl.pareto_chart(_ccd_fit()))
    assert fig.layout.width is None
    fig = sty.apply_overrides(fig, {"w": 0})
    assert fig.layout.width is None
    fig = sty.apply_overrides(fig, {
        "w": 880, "fs_title": 22, "fs_axis": 16, "fs_tick": 11, "fs_text": 15,
    })
    assert fig.layout.width == 880
    assert fig.layout.title.font.size == 22
    assert fig.layout.xaxis.title.font.size == 16
    assert fig.layout.yaxis.title.font.size == 16
    assert fig.layout.xaxis.tickfont.size == 11
    assert fig.layout.font.size == 15
    fig = sty.apply_global(pl.pareto_chart(_ccd_fit()))
    fig = sty.apply_overrides(fig, {"w": 10, "h": 5})
    assert fig.layout.width == 320
    assert fig.layout.height == 200


def test_acceptance_colorbar_names_both_classes():
    sty.set_style({})
    factors = [ds.Factor("A", 0, 1), ds.Factor("B", 0, 1)]
    ref = np.zeros(2)
    lo, hi = -np.ones(2), np.ones(2)

    def zfunc(X):
        return (X[:, 0] + X[:, 1] > 0).astype(float)

    fig = pl.acceptance_contour(factors, 0, 1, ref, lo, hi, zfunc, "Joint")
    bar = fig.data[0].colorbar
    assert list(bar.ticktext) == ["Does not meet criteria", "Meets criteria"]
    assert list(bar.tickvals) == [0.25, 0.75]
    assert fig.data[0].contours.size == 0.5


def test_pareto_has_one_color_per_bar():
    sty.set_style({})
    fig = pl.pareto_chart(_ccd_fit())
    bars = [s for s in sty.color_slots(fig) if s[0].startswith("pc:")]
    assert len(bars) == 5
    fig = sty.apply_overrides(fig, {bars[2][0]: "#00aa00"})
    i = int(bars[2][0].split(":")[1])
    assert list(fig.data[i].marker.color).count("#00aa00") == 1


def test_box_cox_interpret_and_evaluation():
    for lang in ("pt", "en"):
        set_lang(lang)
        fit = _ccd_fit()
        bc = an.box_cox(fit)
        assert bc is not None and bc["low"] <= bc["best"] <= bc["high"]
        assert bc["low"] <= 1 <= bc["high"]  # well-behaved data: no transform needed
        msgs = ip.interpret(fit, bc)
        assert msgs and all(level in ("success", "info", "warning", "error") for level, _ in msgs)
        res = fit.residual_table()
        assert "Distância de Cook" in res.columns and (res["Distância de Cook"] >= 0).all()
        e = ev.evaluate_design(fit.Xc, fit.factors, "quadratic")
        assert e["n"] == 13 and e["p"] == 6 and e["df_pe"] == 4 and e["df_lof"] == 3
        assert (e["table"]["VIF"].dropna() >= 1 - 1e-9).all()
    set_lang("pt")


def test_3d_charts_have_fixed_proportions():
    # Ranges 4 %, 10 °C and ~14 response units: Plotly's default "auto" mode keeps the data proportions here and
    # the surface looks flattened, while another factor pair (ratio > 4) is shown as a cube.
    rng = np.random.default_rng(1)
    factors = [ds.Factor("A", 82, 86, "%"), ds.Factor("B", 25, 35, "°C")]
    Xc = np.array([[i, j] for i in (-1, 0, 1) for j in (-1, 0, 1)] * 2, float)
    y = 20 - 3 * Xc[:, 0] - 2 * Xc[:, 1] + 1.5 * Xc[:, 0] ** 2 + rng.normal(0, 0.3, len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "quadratic"), factors, "R1")
    sty.set_style({})
    for fig in (pl.surface_3d(fit, 0, 1, np.zeros(2)), pl.surface_3d(fit, 1, 0, np.zeros(2))):
        fig = sty.apply_overrides(sty.apply_global(fig), {"h": 700})
        assert fig.layout.scene.aspectmode == "cube"
    fig = sty.apply_overrides(sty.apply_global(pl.ternary_surface(_mixture_fit(), (0, 1, 2), np.full(3, 1 / 3))),
                              {"h": 700})
    sc = fig.layout.scene
    width, height = np.ptp(sc.xaxis.range), np.ptp(sc.yaxis.range)
    assert sc.aspectmode == "manual" and sc.aspectratio.z == sc.aspectratio.x
    assert np.isclose(sc.aspectratio.y / sc.aspectratio.x, height / width)  # triangle stays equilateral
    tri = [tr for tr in fig.data if tr.meta == "frame"][0]
    assert min(tri.x) >= sc.xaxis.range[0] and max(tri.x) <= sc.xaxis.range[1]
    assert min(tri.y) >= sc.yaxis.range[0] and max(tri.y) <= sc.yaxis.range[1]


def test_translation_round_trip():
    set_lang("en")
    fit = _ccd_fit()
    shown = tr_df(fit.anova)
    assert "Source" in shown.columns and "Model" in set(shown["Source"])
    back = to_internal(shown, ["Fonte", "SQ", "GL", "p-valor"], value_cols=("Fonte",))
    assert "Fonte" in back.columns and "Modelo" in set(back["Fonte"])
    assert tr("Ordem Padrão") == "Std Order"
    set_lang("pt")
    assert tr("Ordem Padrão") == "Std Order"


def test_surface_contour_change_with_response():
    """Selecting another response must rebuild Surface/Contour from that response's model."""
    rng = np.random.default_rng(0)
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    Xc = np.array([[i, j] for i in (-1.0, 0.0, 1.0) for j in (-1.0, 0.0, 1.0)] * 2)
    y1 = 10 + 4 * Xc[:, 0] - 2 * Xc[:, 1] + rng.normal(0, 0.05, len(Xc))
    y2 = 50 - 3 * Xc[:, 0] + 5 * Xc[:, 1] + rng.normal(0, 0.05, len(Xc))
    terms = candidate_terms(factors, "linear")
    fit1 = an.fit_model(Xc, y1, terms, factors, "Y1")
    fit2 = an.fit_model(Xc, y2, terms, factors, "Y2")
    ref = np.zeros(2)
    c1, c2 = pl.contour_plot(fit1, 0, 1, ref, False), pl.contour_plot(fit2, 0, 1, ref, False)
    s1, s2 = pl.surface_3d(fit1, 0, 1, ref, False), pl.surface_3d(fit2, 0, 1, ref, False)
    assert c1.layout.title.text != c2.layout.title.text
    assert "Y1" in c1.layout.title.text and "Y2" in c2.layout.title.text
    assert not np.allclose(c1.data[0].z, c2.data[0].z)
    assert not np.allclose(s1.data[0].z, s2.data[0].z)
    # Block-adjusted model still drives the surface (predictions use factor coefs only).
    blocks = np.array([1, 1, 1, 2, 2, 2, 1, 1, 2, 2, 1, 2, 1, 2, 1, 2, 1, 2])
    yb = y1 + np.where(blocks == 2, 3.0, -3.0)
    fit_b = an.fit_model(Xc, yb, terms, factors, "Y1b", blocks=blocks)
    assert any(str(t).startswith("Bloco ") for t in fit_b.coef_table["Termo"])
    zb = pl.contour_plot(fit_b, 0, 1, ref, False).data[0].z
    assert np.isfinite(zb).all()


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok", name)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    raise SystemExit(1 if failed else 0)
