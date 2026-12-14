"""Publication figures read DoE Studio results and do not refit models.

Run with:  .venv/bin/python tests/test_publication.py
"""
from __future__ import annotations

import inspect
import struct
import sys
from pathlib import Path

import numpy as np
import plotly.graph_objects as go

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import optimize as opt  # noqa: E402
from doe import plots as pl  # noqa: E402
from doe import publication as pub  # noqa: E402
from doe import robustness as rob  # noqa: E402
from doe.model import candidate_terms  # noqa: E402

STYLE = pub.PublicationStyle(width=4.2, height=3.2, font_size=8)


def _factors():
    return [
        ds.Factor("Oil", 10, 20, unit="% w/w"),
        ds.Factor("Surfactant", 1, 3, unit="% w/w"),
        ds.Factor("Speed", 8000, 14000, unit="rpm"),
    ]


def _ccd():
    factors = _factors()
    df, _info = ds.build_design(
        "ccd", factors, ["Size", "PDI"], center_points=4, randomize=False, ccd_type="CCF",
    )
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(1)
    df["Size"] = 150 - 8 * Xc[:, 0] - 6 * Xc[:, 1] + 4 * Xc[:, 0] ** 2 + rng.normal(0, 0.4, len(df))
    df["PDI"] = 0.2 - 0.02 * Xc[:, 1] + 0.01 * Xc[:, 2] ** 2 + rng.normal(0, 0.001, len(df))
    fits = {}
    for name in ("Size", "PDI"):
        fits[name] = an.fit_model(
            Xc, df[name].to_numpy(float), candidate_terms(factors, "quadratic"), factors, name,
            run_order=df["Ordem Execução"].to_numpy(),
        )
    return df, factors, fits, Xc


def _factorial():
    factors = _factors()
    df, _info = ds.build_design("full2", factors, ["Y"], center_points=3, randomize=False)
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(0)
    df["Y"] = 20 + 3 * Xc[:, 0] - 2 * Xc[:, 1] + 1.5 * Xc[:, 0] * Xc[:, 1] + 0.2 * Xc[:, 2]
    df["Y"] = df["Y"] + rng.normal(0, 0.3, len(df))
    fit = an.fit_model(
        Xc, df["Y"].to_numpy(float), candidate_terms(factors, "2fi"), factors, "Y",
        run_order=df["Ordem Execução"].to_numpy(),
    )
    return df, factors, {"Y": fit}


def _png_dpi(blob: bytes) -> float:
    marker = blob.find(b"pHYs")
    ppm = struct.unpack(">I", blob[marker + 4:marker + 8])[0]
    return ppm * 0.0254


def _close(fig):
    import matplotlib.pyplot as plt
    plt.close(fig)


def test_module_does_not_refit_or_reoptimize():
    source = inspect.getsource(pub)
    assert ".fit_model(" not in source
    assert "optimize_desirability" not in source
    assert "rob.boundary_table" not in source
    assert "rob.summary_at_point" not in source


def test_plotly_charts_remain():
    _df, _factors, fits = _factorial()
    fig = pl.pareto_chart(fits["Y"])
    assert isinstance(fig, go.Figure)


def test_factorial_cube_uses_the_design_matrix():
    df, factors, _fits = _factorial()
    fig = pub.design_cube(df, factors, scheme="screening", style=STYLE)
    coded = an.coded_data(df, factors)
    assert np.allclose(fig.pub["coded"], coded)
    assert set(fig.pub["types"]) == {"Fatorial", "Central"}
    assert sum(group["n"] for group in fig.pub["groups"]) == len(df)
    _close(fig)
    try:
        pub.design_cube(df.iloc[:, :2], factors[:2], style=STYLE)
    except pub.PublicationError:
        pass
    else:
        raise AssertionError("A two-factor design must not draw a cube.")


def test_ccd_distinguishes_point_types():
    df, factors, _fits, _Xc = _ccd()
    fig = pub.design_cube(df, factors, scheme="ccd", style=STYLE)
    assert {"Fatorial", "Axial", "Central"} <= set(fig.pub["types"])
    _close(fig)


def test_effects_match_model_t_statistics():
    _df, _factors, fits = _factorial()
    y2 = fits["Y"].y + 1.0
    factors = fits["Y"].factors
    fits["Z"] = an.fit_model(
        fits["Y"].Xc, y2, fits["Y"].terms, factors, "Z", run_order=fits["Y"].run_order,
    )
    fig = pub.standardized_effects(fits, ["Y", "Z"], style=STYLE)
    assert len(fig.pub["panels"]) == 2
    table = fits["Y"].coef_table
    expected = [abs(float(v)) for v in table["t"].to_numpy(float)[1:] if np.isfinite(v)]
    got = [row["abs_t"] for row in fig.pub["panels"][0]["effects"]]
    assert np.allclose(got, expected)
    assert np.isclose(fig.pub["panels"][0]["critical_abs_t"], fits["Y"].pareto_ref)
    _close(fig)
    try:
        pub.standardized_effects({}, style=STYLE)
    except pub.PublicationError:
        pass
    else:
        raise AssertionError("Missing fits must be reported.")


def test_observed_versus_fitted_uses_residual_table():
    df, factors, fits, _Xc = _ccd()
    fig = pub.observed_versus_fitted(fits, ["Size", "PDI"], design=df, style=STYLE)
    assert len(fig.pub["panels"]) == 2
    resid = fits["Size"].residual_table()
    panel = fig.pub["panels"][0]
    assert np.allclose(panel["observed"], resid["Observado"])
    assert np.allclose(panel["fitted"], resid["Previsto"])
    assert "Axial" in panel["types"]
    _close(fig)


def test_surface_matches_predict():
    _df, _factors, fits, _Xc = _ccd()
    ref = np.zeros(3)
    fig = pub.response_surfaces(fits, ["Size", "PDI"], ix=0, iy=1, ref=ref, grid_n=7, style=STYLE)
    panel = fig.pub["panels"][0]
    a, b, surface = pub.response_surface_grid(fits["Size"], 0, 1, ref, 7)
    assert np.allclose(panel["z"], surface)
    aa, bb = np.meshgrid(a, b)
    grid = np.column_stack([aa.ravel(), bb.ravel(), np.zeros(aa.size)])
    assert np.allclose(surface, fits["Size"].predict(grid).reshape(aa.shape))
    _close(fig)


def test_desirability_matches_optimizer_function():
    _df, factors, fits, _Xc = _ccd()
    goals = {
        "Size": opt.Goal("min", 100, 200, None, 1, 1),
        "PDI": opt.Goal("min", 0.1, 0.3, None, 1, 1),
    }
    point = np.array([0.2, -0.4, 0.1])
    fig = pub.desirability_contour(fits, goals, factors, point, ix=0, iy=1, grid_n=7, style=STYLE)
    a, b, overall, _parts = pub.desirability_grid(fits, goals, 0, 1, point, 7)
    assert np.allclose(fig.pub["D"], overall)
    direct, parts = opt.overall_desirability(fits, goals, point.reshape(1, -1))
    assert np.isclose(fig.pub["overall_desirability"], direct[0])
    assert np.isclose(fig.pub["predictions"]["Size"], fits["Size"].predict(point.reshape(1, -1))[0])
    assert np.isclose(fig.pub["individual_desirability"]["Size"], parts["Size"][0])
    _close(fig)


def test_acceptance_mask_matches_robustness_module():
    _df, factors, fits, Xc = _ccd()
    criteria = [
        rob.AcceptanceCriterion("Size", "range", 100, 220, active=True),
        rob.AcceptanceCriterion("PDI", "range", 0.05, 0.4, active=True),
    ]
    ref = np.zeros(3)
    fig = pub.acceptance_maps(
        fits, criteria, factors, Xc, ref, ix=0, iy=1, grid_n=7, design_kind="ccd", style=STYLE,
    )
    assert [plane["mode"] for plane in fig.pub["planes"]] == [rob.MEAN_MODE, rob.CONSERVATIVE_MODE]
    _a, _b, mask, result = pub.acceptance_plane(
        fits, criteria, factors, Xc, 0, 1, ref, rob.MEAN_MODE, grid_n=7, design_kind="ccd",
    )
    assert np.array_equal(fig.pub["planes"][0]["acceptable"], mask)
    assert np.array_equal(mask.ravel(), result.confidently_robust)
    _close(fig)


def test_ofat_and_operating_point_read_module_tables():
    _df, factors, fits, Xc = _ccd()
    criteria = [
        rob.AcceptanceCriterion("Size", "range", 100, 220, active=True),
        rob.AcceptanceCriterion("PDI", "range", 0.05, 0.4, active=True),
    ]
    ref = np.array([0.1, 0.2, -0.2])
    lower, upper = np.full(3, -1.0), np.full(3, 1.0)
    mean = rob.boundary_table(
        fits, criteria, ref, factors, lower, upper, mode=rob.MEAN_MODE, strict=False, design_Xc=Xc,
    )
    conservative = rob.boundary_table(
        fits, criteria, ref, factors, lower, upper, mode=rob.CONSERVATIVE_MODE, strict=True, design_Xc=Xc,
    )
    fig = pub.ofat_intervals(
        {"mean": mean, "conservative": conservative}, factors, ref, primary="mean", style=STYLE,
    )
    assert [row["factor"] for row in fig.pub["intervals"]] == list(mean["Fator"])
    assert np.allclose(
        [row["low"] for row in fig.pub["intervals"]], mean["Mín. aceitável"].to_numpy(float),
    )
    assert np.allclose(
        [row["high"] for row in fig.pub["intervals"]], mean["Máx. aceitável"].to_numpy(float),
    )
    _close(fig)
    summary = rob.summary_at_point(fits, criteria, ref, Xc, factors, mode=rob.MEAN_MODE, design_kind="ccd")
    fig2 = pub.operating_point_assessment(summary["table"], style=STYLE)
    row = fig2.pub["rows"][0]
    source = summary["table"].iloc[0]
    assert row["response"] == source["Resposta"]
    assert np.isclose(row["predicted"], source["Previsto"])
    assert np.isclose(row["ci"][0], source["IC 95% inf"])
    assert np.isclose(row["pi"][1], source["IP 95% sup"])
    assert row["reliability"] == source["Confiabilidade"]
    _close(fig2)
    try:
        pub.ofat_intervals({}, factors, ref, style=STYLE)
    except pub.PublicationError:
        pass
    else:
        raise AssertionError("An empty OFAT table must be reported.")
    try:
        pub.operating_point_assessment(summary["table"][["Resposta"]], style=STYLE)
    except pub.PublicationError:
        pass
    else:
        raise AssertionError("An incomplete summary must be reported.")


def test_exports_png_pdf_and_svg():
    df, factors, _fits = _factorial()
    fig = pub.design_cube(df, factors, scheme="screening", style=STYLE)
    png300 = pub.figure_bytes(fig, "png", 300)
    png600 = pub.figure_bytes(fig, "png", 600)
    pdf = pub.figure_bytes(fig, "pdf")
    svg = pub.figure_bytes(fig, "svg")
    assert png300.startswith(b"\x89PNG") and png600.startswith(b"\x89PNG")
    assert abs(_png_dpi(png300) - 300) < 1
    assert abs(_png_dpi(png600) - 600) < 1
    assert png600 != png300
    assert pdf.startswith(b"%PDF")
    text = svg.decode("utf-8")
    assert text.lstrip().startswith("<?xml") or text.lstrip().startswith("<svg")
    assert "<image" not in text
    try:
        pub.figure_bytes(fig, "png", 72)
    except pub.PublicationError:
        pass
    else:
        raise AssertionError("PNG dpi other than 300 or 600 must be refused.")
    _close(fig)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
