"""Tests for Robustness & Design Space (acceptance criteria — not desirability)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import optimize as opt  # noqa: E402
from doe import robustness as rob  # noqa: E402
from doe.model import candidate_terms  # noqa: E402


def _fit_quadratic_plane():
    """Synthetic 2-factor design with known plane Y = 10 + 2*A - B (coded)."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, info = ds.build_design("bbd", factors, ["Y"], center_points=3)
    # BBD for 2 factors may not exist — use full factorial 3-level.
    df, info = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3])
    Xc = an.coded_data(df, factors)
    y = 10 + 2 * Xc[:, 0] - Xc[:, 1]
    df["Y"] = y
    terms = candidate_terms(factors, "linear")
    fit = an.fit_model(Xc, y, terms, factors, "Y")
    return factors, df, Xc, fit, info


def test_acceptance_modes_min_max_range_target():
    assert rob.evaluate_value(1.6, rob.AcceptanceCriterion("R", "min", low=1.5))
    assert not rob.evaluate_value(1.4, rob.AcceptanceCriterion("R", "min", low=1.5))
    assert rob.evaluate_value(0.9, rob.AcceptanceCriterion("R", "max", high=1.0))
    assert not rob.evaluate_value(1.1, rob.AcceptanceCriterion("R", "max", high=1.0))
    assert rob.evaluate_value(1.0, rob.AcceptanceCriterion("R", "range", low=0.8, high=1.2))
    assert not rob.evaluate_value(1.3, rob.AcceptanceCriterion("R", "range", low=0.8, high=1.2))
    c = rob.AcceptanceCriterion("R", "target", low=0.1, high=0.1, target=5.0).normalized()
    # from_dict path with half-width via low only
    c2 = rob.AcceptanceCriterion("R", "target", low=0.5, target=5.0).normalized()
    assert c2.low == 4.5 and c2.high == 5.5
    assert rob.evaluate_value(5.0, c2)
    assert not rob.evaluate_value(6.0, c2)


def test_simultaneous_acceptance_all_must_pass():
    y1 = np.array([2.0, 1.0, 2.0])
    y2 = np.array([1.0, 1.0, 0.5])
    c1 = rob.AcceptanceCriterion("R1", "min", low=1.5)
    c2 = rob.AcceptanceCriterion("R2", "min", low=0.8)
    p1 = rob.evaluate_array(y1, c1)
    p2 = rob.evaluate_array(y2, c2)
    overall = p1 & p2
    assert list(overall) == [True, False, False]


def test_conservative_interval_rules():
    cmin = rob.AcceptanceCriterion("R", "min", low=1.5)
    assert list(rob.evaluate_interval(np.array([1.6, 1.4]), np.array([2.0, 1.8]), cmin)) == [True, False]
    cmax = rob.AcceptanceCriterion("R", "max", high=2.0)
    assert list(rob.evaluate_interval(np.array([0.5, 0.5]), np.array([1.9, 2.1]), cmax)) == [True, False]
    cr = rob.AcceptanceCriterion("R", "range", low=0.8, high=1.2)
    assert list(rob.evaluate_interval(np.array([0.85, 0.7]), np.array([1.1, 1.1]), cr)) == [True, False]


def test_incomplete_criteria_not_active():
    c = rob.AcceptanceCriterion("Plates", "min", low=None, active=True)
    assert not c.is_complete()
    assert rob.active_complete_criteria([c]) == []


def test_default_criteria_do_not_invent_limits():
    names = ["Yield", "Purity"]
    crit = rob.default_criteria_for_responses(names)
    assert [c.response for c in crit] == names
    assert all(c.low is None and c.high is None and c.target is None for c in crit)
    assert all(c.active is False for c in crit)
    assert rob.active_complete_criteria(crit) == []


def test_coded_actual_roundtrip_and_predictions():
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    # Center coded (0,0) -> predict ~10
    y0 = float(fit.predict(np.array([[0.0, 0.0]]))[0])
    assert abs(y0 - 10.0) < 1e-8
    # Actual 10,0 -> coded +1,-1 -> 10+2-(-1)=13? B low=0 high=10, center=5, half=5
    # coded B=-1 -> real 0; A coded +1 -> real 10
    real = ds.coded_to_frame(np.array([[1.0, -1.0]]), factors)
    Xc2 = ds.frame_to_coded(real, factors)
    assert np.allclose(Xc2, [[1.0, -1.0]])
    assert abs(float(fit.predict(Xc2)[0]) - 13.0) < 1e-8


def test_intervals_ci_vs_pi():
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    # Add noise so residual df > 0 with richer model still OK — plane is exact so exact_fit may trigger.
    rng = np.random.default_rng(0)
    y = 10 + 2 * Xc[:, 0] - Xc[:, 1] + rng.normal(0, 0.05, len(Xc))
    terms = candidate_terms(factors, "linear")
    fit = an.fit_model(Xc, y, terms, factors, "Y")
    tab = fit.intervals(np.array([[0.0, 0.0]]), level=0.95)
    assert "IC 95% inf" in tab.columns and "IP 95% inf" in tab.columns
    # PI must be at least as wide as CI
    ci_w = float(tab["IC 95% sup"].iloc[0] - tab["IC 95% inf"].iloc[0])
    pi_w = float(tab["IP 95% sup"].iloc[0] - tab["IP 95% inf"].iloc[0])
    assert pi_w + 1e-12 >= ci_w


def test_design_space_mean_mode_and_fraction_not_probability_metadata():
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    fits = {"Y": fit}
    criteria = [rob.AcceptanceCriterion("Y", "min", low=9.0, active=True)]
    lo, hi = rob.experimental_bounds_coded(factors, Xc)
    grid = rob.build_prediction_grid(factors, lo, hi, n_levels=5)
    res = rob.evaluate_design_space(fits, criteria, grid, Xc, factors, mode=rob.MEAN_MODE,
                                    design_kind=info.kind, n_levels_used=5)
    assert res.n_points == len(grid)
    assert 0.0 <= res.acceptance_fraction() <= 1.0
    assert any("não é uma probabilidade" in n.lower() or "not a robustness probability" in n.lower()
               for n in res.notes)


def test_bbd_corner_flagged_as_extrapolation():
    factors = [ds.Factor(n, 0, 10) for n in "ABC"]
    df, info = ds.build_design("bbd", factors, ["Y"], center_points=3)
    Xc = an.coded_data(df, factors)
    # Classic BBD corner (±1,±1,±1) is not an experimental point.
    corner = np.array([[1.0, 1.0, 1.0]])
    center = np.array([[0.0, 0.0, 0.0]])
    y = Xc.sum(axis=1)
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    sup_c = rob.assess_design_support(factors, Xc, corner, fit, design_kind="bbd")
    sup_0 = rob.assess_design_support(factors, Xc, center, fit, design_kind="bbd")
    assert sup_c.flag[0] == rob.SUPPORT_EXTRAP
    assert not bool(sup_c.in_hull[0])
    assert bool(sup_0.in_hull[0])


def test_extrapolation_not_confidently_robust():
    factors = [ds.Factor(n, 0, 10) for n in "ABC"]
    df, info = ds.build_design("bbd", factors, ["Y"], center_points=3)
    Xc = an.coded_data(df, factors)
    y = 10 + Xc[:, 0]
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    criteria = [rob.AcceptanceCriterion("Y", "min", low=0.0, active=True)]
    corner = np.array([[1.0, 1.0, 1.0]])
    res = rob.evaluate_design_space({"Y": fit}, criteria, corner, Xc, factors,
                                    mode=rob.MEAN_MODE, design_kind="bbd")
    # Prediction may pass the weak criterion, but must not be confidently robust.
    assert bool(res.overall[0])
    assert not bool(res.confidently_robust[0])


def test_missing_model_reported():
    criteria = [rob.AcceptanceCriterion("Missing", "min", low=1.0, active=True)]
    avail = rob.classify_models({}, criteria)
    assert not avail["Missing"].available
    assert not avail["Missing"].design_space_ok
    usable, report = rob.usable_fits({}, criteria)
    assert usable == {}
    assert any(not r.available for r in report)


def test_unreliable_model_blocks_design_space():
    """Negative R²pred / nonsignificant models must not silently define a robust region."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, info = ds.build_design("fullgen", factors, ["Good", "Bad"], levels=[3, 3])
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(1)
    y_good = 10 + 2 * Xc[:, 0] - Xc[:, 1] + rng.normal(0, 0.05, len(Xc))
    y_bad = rng.normal(0, 1.0, len(Xc))  # pure noise → nonsignificant / poor R²pred
    fit_good = an.fit_model(Xc, y_good, candidate_terms(factors, "linear"), factors, "Good")
    fit_bad = an.fit_model(Xc, y_bad, candidate_terms(factors, "quadratic"), factors, "Bad")
    assert rob.assess_fit_reliability(fit_bad)[0] == rob.UNRELIABLE

    criteria = [
        rob.AcceptanceCriterion("Good", "min", low=5.0, active=True),
        rob.AcceptanceCriterion("Bad", "min", low=-10.0, active=True),  # trivial limit if used
    ]
    grid = rob.build_prediction_grid(factors, *rob.experimental_bounds_coded(factors, Xc), n_levels=3)
    res = rob.evaluate_design_space(
        {"Good": fit_good, "Bad": fit_bad}, criteria, grid, Xc, factors, mode=rob.MEAN_MODE)
    assert not res.evaluable
    assert not np.any(res.overall)
    assert not np.any(res.confidently_robust)
    assert all(s == rob.STATUS_NOT_EVALUABLE for s in res.status["Bad"])
    assert any(u.response == "Bad" for u in res.unavailable)


def test_marginal_mandatory_blocks_definitive_robust_claim():
    """Marginal models may be explored but cannot yield a definitive robust Design Space."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    # Larger design so PE/LoF structure can make a strong but LoF-flagged surface.
    df, info = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3], center_points=6)
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(4)
    # Nearly linear mean + tiny pure-error at centers + mild curvature leftover → LoF risk.
    y = 10 + 2 * Xc[:, 0] - Xc[:, 1] + 0.15 * (Xc[:, 0] ** 2) + rng.normal(0, 0.02, len(Xc))
    # Fit under-specified linear model → often significant LoF / moderate diagnostics → MARGINAL.
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    rel, reasons = rob.assess_fit_reliability(fit)
    if rel != rob.MARGINAL:
        # Force a BP-heteroscedastic case known to classify as marginal.
        y2 = 10 + 3 * Xc[:, 0] + rng.normal(0, 0.05 + 0.9 * (Xc[:, 0] + 1), len(Xc))
        fit = an.fit_model(Xc, y2, candidate_terms(factors, "linear"), factors, "Y")
        rel, reasons = rob.assess_fit_reliability(fit)
    assert rel == rob.MARGINAL, (rel, reasons)
    criteria = [rob.AcceptanceCriterion("Y", "min", low=0.0, active=True)]
    avail = rob.classify_models({"Y": fit}, criteria)["Y"]
    assert avail.exploratory_ok and not avail.design_space_ok
    assert not avail.intervals_ok  # IP requires RELIABLE
    grid = rob.build_prediction_grid(factors, *rob.experimental_bounds_coded(factors, Xc), n_levels=3)
    res = rob.evaluate_design_space({"Y": fit}, criteria, grid, Xc, factors, mode=rob.MEAN_MODE)
    assert not res.evaluable
    assert not np.any(res.overall)
    assert not np.any(res.confidently_robust)
    # Exploratory predictions still present.
    assert "Y" in res.predictions
    assert set(np.unique(res.status["Y"])) <= {rob.STATUS_ACCEPTABLE, rob.STATUS_UNACCEPTABLE}


def test_reliable_only_criteria_still_evaluable():
    """Exact/near-plane reliable fit can support a definitive Design Space claim."""
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    # Exact plane is classified RELIABLE (exact_fit path).
    assert rob.assess_fit_reliability(fit)[0] == rob.RELIABLE
    criteria = [rob.AcceptanceCriterion("Y", "min", low=9.0, active=True)]
    grid = rob.build_prediction_grid(factors, *rob.experimental_bounds_coded(factors, Xc), n_levels=5)
    res = rob.evaluate_design_space({"Y": fit}, criteria, grid, Xc, factors, mode=rob.MEAN_MODE)
    assert res.evaluable
    assert res.acceptance_fraction() >= 0.0
    assert set(np.unique(res.status["Y"])) <= {rob.STATUS_ACCEPTABLE, rob.STATUS_UNACCEPTABLE}


def test_heteroscedasticity_blocks_definitive_and_pi():
    """BP-significant fits are marginal: exploratory OK, definitive robust + IP not eligible."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, info = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3])
    # One 3×3 has too few runs for Koenker's test to detect this variance pattern.
    # Repeating the same factorial keeps the design and gives the test enough rows.
    Xc = np.vstack([an.coded_data(df, factors)] * 12)
    rng = np.random.default_rng(2)
    mu = 10 + 3 * Xc[:, 0]
    y = mu + rng.normal(0, 0.05 + 0.8 * (Xc[:, 0] + 1), len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    bp = float(fit.stats["Breusch-Pagan (p)"])
    if not (np.isfinite(bp) and bp < fit.alpha):
        raise AssertionError(
            f"Breusch–Pagan did not flag this heteroscedastic series (p={bp}). "
            "The test must not pass by skipping."
        )
    criteria = [rob.AcceptanceCriterion("Y", "min", low=0.0, active=True)]
    avail = rob.classify_models({"Y": fit}, criteria)
    assert avail["Y"].reliability == rob.MARGINAL
    assert not avail["Y"].design_space_ok
    assert not avail["Y"].intervals_ok
    grid = np.array([[0.0, 0.0]])
    res_mean = rob.evaluate_design_space({"Y": fit}, criteria, grid, Xc, factors, mode=rob.MEAN_MODE)
    assert not res_mean.evaluable
    res_cons = rob.evaluate_design_space({"Y": fit}, criteria, grid, Xc, factors,
                                         mode=rob.CONSERVATIVE_MODE)
    assert not res_cons.evaluable


def test_lof_or_marginal_cannot_mark_ip_ok():
    """IP ok must not be True merely because intervals are numerically computable."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, _ = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3], center_points=4)
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(0)
    y = 8 + Xc[:, 0] + 0.4 * Xc[:, 0] ** 2 + rng.normal(0, 0.03, len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    rel, _ = rob.assess_fit_reliability(fit)
    ip_ok, reasons = rob.assess_prediction_interval_eligibility(fit, rel)
    if rel != rob.RELIABLE:
        assert not ip_ok
        assert reasons
    # Unreliable / marginal paths: classify_models must agree.
    crit = [rob.AcceptanceCriterion("Y", "min", low=0.0)]
    assert rob.classify_models({"Y": fit}, crit)["Y"].intervals_ok == ip_ok


def test_ofat_boundary_interval_known_plane():
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    # Y = 10 + 2A - B; require Y >= 10 at B=0 => 10+2A >= 10 => A >= 0
    criteria = [rob.AcceptanceCriterion("Y", "min", low=10.0, active=True)]
    ref = np.array([0.5, 0.0])
    b = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref, factors, 0, lo=-1.0, hi=1.0, mode=rob.MEAN_MODE,
        n=41, design_Xc=Xc)
    assert b.low_coded <= 0.06  # near 0 (grid resolution)
    assert b.high_coded >= 0.9
    assert "um fator por vez" in b.note.lower() or "one factor at a time" in b.note.lower()


def test_ofat_ordinary_interval_matches_acceptance_boundary():
    """Reference already on the linspace: the contiguous window is unchanged."""
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    criteria = [rob.AcceptanceCriterion("Y", "min", low=10.0, active=True)]
    ref = np.array([0.5, 0.0])
    nodes = np.linspace(-1.0, 1.0, 41)
    assert np.any(np.isclose(nodes, 0.5))
    b = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref, factors, 0, lo=-1.0, hi=1.0, n=41, design_Xc=Xc)
    # Y = 10 + 2A at B = 0, so A >= 0. Step 0.05 includes both endpoints.
    assert np.isclose(b.low_coded, 0.0)
    assert np.isclose(b.high_coded, 1.0)
    assert b.limiting_at_high is None


def test_ofat_reference_off_grid_uses_full_grid():
    """Inserting the reference must not stop the walk at the requested count n."""
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    criteria = [rob.AcceptanceCriterion("Y", "min", low=10.0, active=True)]
    nodes = np.linspace(-1.0, 1.0, 4)  # -1, -1/3, 1/3, 1
    ref_a = 0.1
    assert not np.any(np.isclose(nodes, ref_a))
    ref = np.array([ref_a, 0.0])
    b = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref, factors, 0, lo=-1.0, hi=1.0, n=4, design_Xc=Xc)
    # Acceptable for A >= 0. The anchor is the inserted 0.1; +1 is past index n-1.
    assert np.isclose(b.low_coded, ref_a)
    assert np.isclose(b.high_coded, 1.0)


def test_ofat_zero_width_interval():
    """lo == hi collapses the linspace under np.unique; the walk must stay in range."""
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    criteria = [rob.AcceptanceCriterion("Y", "min", low=10.0, active=True)]
    ref = np.array([0.25, 0.0])
    b = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref, factors, 0, lo=0.25, hi=0.25, n=21, design_Xc=Xc)
    assert np.isclose(b.low_coded, 0.25)
    assert np.isclose(b.high_coded, 0.25)

    # Reference is not the collapsed node, so the built grid has length 2, not n.
    ref_off = np.array([0.5, 0.0])
    b_off = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref_off, factors, 0, lo=0.0, hi=0.0, n=11, design_Xc=Xc)
    assert np.isclose(b_off.low_coded, 0.0)
    assert np.isclose(b_off.high_coded, 0.5)


def test_confirmation_and_observed_comparison():
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    criteria = [rob.AcceptanceCriterion("Y", "min", low=9.0, active=True)]
    pred = rob.confirmation_predictions({"Y": fit}, criteria, np.array([[0.0, 0.0]]), factors)
    assert len(pred) == 1
    assert pred.iloc[0]["Passa previsto"] in (True, False)
    cmp = rob.compare_observed(pred, {(1, "Y"): 10.2})
    assert abs(float(cmp.iloc[0]["Observado"]) - 10.2) < 1e-12
    assert np.isfinite(cmp.iloc[0]["Erro"])


def test_marginal_model_not_definitive_pass_in_conservative_confirmation():
    """A finite PI from a marginal model is exploratory, not a conservative pass."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, _ = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3])
    Xc = np.vstack([an.coded_data(df, factors)] * 12)
    rng = np.random.default_rng(2)
    mu = 10 + 3 * Xc[:, 0]
    y = mu + rng.normal(0, 0.05 + 0.8 * (Xc[:, 0] + 1), len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    rel, _ = rob.assess_fit_reliability(fit)
    assert rel == rob.MARGINAL
    ip_ok, _ = rob.assess_prediction_interval_eligibility(fit, rel)
    assert not ip_ok

    x = np.array([[0.0, 0.0]])
    tab = fit.prediction_table(x, level=0.95).iloc[0]
    pi_lo = float(tab["IP 95% inf"])
    pi_hi = float(tab["IP 95% sup"])
    assert np.isfinite(pi_lo) and np.isfinite(pi_hi)
    # Limits contain the numerical interval, so a finite-PI check would pass.
    criteria = [rob.AcceptanceCriterion("Y", "range", low=pi_lo - 1.0, high=pi_hi + 1.0, active=True)]
    assert bool(rob.evaluate_interval(np.array([pi_lo]), np.array([pi_hi]), criteria[0])[0])

    cons = rob.confirmation_predictions(
        {"Y": fit}, criteria, x, factors, mode=rob.CONSERVATIVE_MODE)
    row = cons.iloc[0]
    assert row["Confiabilidade"] == rob.MARGINAL
    assert np.isfinite(row["Previsto"])
    assert np.isfinite(row["IP 95% inf"]) and np.isfinite(row["IP 95% sup"])
    assert not bool(row["Passa previsto"])
    assert row["Status modelo"] != "OK"

    space = rob.evaluate_design_space(
        {"Y": fit}, criteria, x, Xc, factors, mode=rob.CONSERVATIVE_MODE)
    assert not space.evaluable
    assert not bool(space.overall[0])
    assert space.status["Y"][0] == rob.STATUS_NOT_EVALUABLE

    mean = rob.confirmation_predictions({"Y": fit}, criteria, x, factors, mode=rob.MEAN_MODE)
    assert np.isfinite(mean.iloc[0]["Previsto"])
    assert bool(mean.iloc[0]["Passa previsto"])


def test_optimization_behavior_unchanged_smoke():
    """Robustness import must not alter desirability optimization results."""
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    goals = {"Y": opt.Goal("max", 8.0, 14.0, importance=1.0)}
    lower, upper = -np.ones(2), np.ones(2)
    table, coded, report = opt.optimize_desirability_report({"Y": fit}, goals, lower, upper)
    assert table is not None and len(table) >= 1
    assert "Desejabilidade" in table.columns
    assert coded is not None and report is not None


def test_criteria_frame_roundtrip():
    crit = [
        rob.AcceptanceCriterion("Yield", "min", low=1.5, active=True),
        rob.AcceptanceCriterion("Purity", "range", low=0.8, high=1.2, active=True),
    ]
    df = rob.criteria_to_frame(crit)
    back = rob.criteria_from_frame(df)
    assert back[0].mode == "min" and back[0].low == 1.5
    assert back[1].mode == "range" and back[1].low == 0.8 and back[1].high == 1.2


def test_clamp_prevents_extrapolation_bounds():
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    dlo, dhi = np.array([-1.0, -1.0]), np.array([1.0, 1.0])
    lo, hi, notices = rob.clamp_coded_bounds(factors, np.array([-2.0, -1.0]), np.array([1.5, 1.0]), dlo, dhi)
    assert lo[0] == -1.0 and hi[0] == 1.0
    assert notices


def test_auto_levels_caps_grid():
    assert rob.auto_levels(5, 50, max_points=40_000) < 50
    assert rob.auto_levels(2, 20, max_points=40_000) == 20


if __name__ == "__main__":
    for name, fn in sorted((n, v) for n, v in globals().items() if n.startswith("test_") and callable(v)):
        fn()
        print("ok", name)
    print("all robustness tests passed")
