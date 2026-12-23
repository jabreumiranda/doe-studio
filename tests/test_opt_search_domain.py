"""Regression: 'Allow whole experimental region' must only change the search domain."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import optimize as opt  # noqa: E402
from doe.model import candidate_terms  # noqa: E402


def _plane_fit():
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, info = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3])
    Xc = an.coded_data(df, factors)
    y = 10 + 2 * Xc[:, 0] - Xc[:, 1] + 0.05 * np.random.default_rng(0).normal(size=len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    goals = {"Y": opt.Goal("max", 8.0, 14.0, importance=1.0)}
    return factors, Xc, fit, goals, info


def test_search_bounds_bbd_like_identical_with_or_without_full_region():
    lo = np.array([-1.0, -1.0, -1.0])
    hi = np.array([1.0, 1.0, 1.0])
    a = opt.experimental_search_bounds(lo, hi, use_full_region=True)
    b = opt.experimental_search_bounds(lo, hi, use_full_region=False)
    assert np.allclose(a[0], b[0]) and np.allclose(a[1], b[1])


def test_search_bounds_ccd_axial_expands_only_when_full_region():
    lo = np.array([-1.4, -1.4])
    hi = np.array([1.4, 1.4])
    full = opt.experimental_search_bounds(lo, hi, use_full_region=True)
    clip = opt.experimental_search_bounds(lo, hi, use_full_region=False)
    assert np.allclose(full[0], lo) and np.allclose(full[1], hi)
    assert np.allclose(clip[0], -1.0) and np.allclose(clip[1], 1.0)


def test_desirability_at_fixed_point_independent_of_search_domain_flag():
    """Checkbox must not change predictions or D at an identical coded point."""
    factors, Xc, fit, goals, _ = _plane_fit()
    fits = {"Y": fit}
    x = np.array([[0.25, -0.4]])
    pred = float(fit.predict(x)[0])
    D0, parts0 = opt.overall_desirability(fits, goals, x)

    # Simulate both domain constructions — they are unused for evaluation at x.
    lo_c, hi_c = Xc.min(axis=0), Xc.max(axis=0)
    _ = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=True)
    _ = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=False)

    D1, parts1 = opt.overall_desirability(fits, goals, x)
    assert abs(pred - float(fit.predict(x)[0])) < 1e-15
    assert abs(float(D0[0]) - float(D1[0])) < 1e-15
    assert abs(float(parts0["Y"][0]) - float(parts1["Y"][0])) < 1e-15


def test_bbd_style_optima_match_when_domains_identical():
    factors, Xc, fit, goals, _ = _plane_fit()
    fits = {"Y": fit}
    lo_c, hi_c = Xc.min(axis=0), Xc.max(axis=0)
    lo_f, hi_f = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=True)
    lo_c2, hi_c2 = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=False)
    assert np.allclose(lo_f, lo_c2) and np.allclose(hi_f, hi_c2)

    tab_a, coded_a, _ = opt.optimize_desirability_report(fits, goals, lo_f, hi_f, n_solutions=3, seed=0)
    tab_b, coded_b, _ = opt.optimize_desirability_report(fits, goals, lo_c2, hi_c2, n_solutions=3, seed=0)
    assert abs(float(tab_a.iloc[0]["Desejabilidade"]) - float(tab_b.iloc[0]["Desejabilidade"])) < 1e-12
    assert np.allclose(coded_a, coded_b)


def test_ccd_style_wider_domain_can_raise_D():
    """When observed coded range exceeds ±1, enabling full region may improve D (expected)."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    # Synthetic points including axial-like coded ±1.4
    rng = np.random.default_rng(0)
    grid = np.array([[x, y] for x in (-1.0, 0.0, 1.0) for y in (-1.0, 0.0, 1.0)], float)
    axial = np.array([[1.4, 0.0], [-1.4, 0.0], [0.0, 1.4], [0.0, -1.4]], float)
    Xc = np.vstack([grid, axial])
    y = 5 + 3 * Xc[:, 0] - 2 * Xc[:, 1] + 0.02 * rng.normal(size=len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    fits = {"Y": fit}
    goals = {"Y": opt.Goal("max", 0.0, 12.0, importance=1.0)}
    lo_c, hi_c = Xc.min(axis=0), Xc.max(axis=0)
    lo_f, hi_f = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=True)
    lo_n, hi_n = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=False)
    assert hi_f.max() > 1.0 + 1e-9
    assert np.allclose(hi_n, 1.0)

    tab_f, coded_f, _ = opt.optimize_desirability_report(fits, goals, lo_f, hi_f, n_solutions=1, seed=0)
    tab_n, coded_n, _ = opt.optimize_desirability_report(fits, goals, lo_n, hi_n, n_solutions=1, seed=0)
    # Wider domain should not be worse; typically strictly better for a monotone plane in A.
    assert float(tab_f.iloc[0]["Desejabilidade"]) + 1e-12 >= float(tab_n.iloc[0]["Desejabilidade"])
    assert abs(coded_f[0, 0]) >= abs(coded_n[0, 0]) - 1e-9


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted((n, v) for n, v in globals().items() if n.startswith("test_") and callable(v)):
        try:
            fn()
            print("ok", name)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    if not failed:
        print("all search-domain tests passed")
    raise SystemExit(1 if failed else 0)
