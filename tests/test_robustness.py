"""Tests for Robustness & Design Space (acceptance criteria — not desirability)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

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
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, info = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3], randomize=False, seed=0)
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(0)
    y = 10 + 2 * Xc[:, 0] - Xc[:, 1] + rng.normal(0, 0.05, len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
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
    df, info = ds.build_design("bbd", factors, ["Y"], center_points=3, randomize=False, seed=0)
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(0)
    y = 10 + Xc[:, 0] + rng.normal(0, 0.02, len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    assert rob.assess_fit_reliability(fit)[0] == rob.RELIABLE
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
    df, info = ds.build_design("fullgen", factors, ["Good", "Bad"], levels=[3, 3], randomize=False, seed=0)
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
    """A reliable fit with residual noise can support a definitive Design Space claim."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, _ = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3], randomize=False, seed=0)
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(0)
    y = 10 + 2 * Xc[:, 0] - Xc[:, 1] + rng.normal(0, 0.05, len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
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


def _ofat_table_row(factors, Xc, fit, criteria, ref, factor_name, n=41):
    lower = np.full(len(factors), -1.0)
    upper = np.full(len(factors), 1.0)
    table = rob.boundary_table(
        {"Y": fit}, criteria, ref, factors, lower, upper, n=n, design_Xc=Xc)
    return table[table["Fator"] == factor_name].iloc[0]


def test_ofat_reference_pass_keeps_interval_and_deltas():
    """A passing reference keeps the previous window and the two-sided deltas."""
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    criteria = [rob.AcceptanceCriterion("Y", "min", low=10.0, active=True)]
    ref = np.array([0.5, 0.0])
    b = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref, factors, 0, lo=-1.0, hi=1.0, n=41, design_Xc=Xc)
    assert b.reference_acceptable and b.contains_reference
    assert b.interval_status == rob.OFAT_CONTAINS_NOMINAL
    assert np.isclose(b.low_coded, 0.0)
    assert np.isclose(b.high_coded, 1.0)
    assert "one factor at a time" in b.note.lower()
    assert "this interval contains it" in b.note
    assert rob.MARGINAL_PI_NOTE not in b.note
    # A is 0…10, so coded 0, 0.5, and 1 are real 5, 7.5, and 10.
    row = _ofat_table_row(factors, Xc, fit, criteria, ref, "A")
    assert np.isclose(row["Mín. aceitável"], 5.0)
    assert np.isclose(row["Máx. aceitável"], 10.0)
    assert np.isclose(row["Δ− (vs nominal)"], -2.5)
    assert np.isclose(row["Δ+ (vs nominal)"], 2.5)
    assert bool(row["Nominal aceitável"]) and bool(row["Contém nominal"])
    assert row["Status do intervalo"] == rob._OFAT_STATUS_LABEL[rob.OFAT_CONTAINS_NOMINAL]
    assert rob.ofat_acceptance_interval.__defaults__ is None
    assert rob.ofat_acceptance_interval.__kwdefaults__["n"] == 81
    assert rob.ofat_acceptance_interval.__kwdefaults__["level"] == 0.95


def test_ofat_reference_fail_reports_displaced_interval_without_deltas():
    """A failing reference keeps the nearest acceptable nodes and blanks the deltas."""
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    criteria = [rob.AcceptanceCriterion("Y", "min", low=10.0, active=True)]
    ref = np.array([-0.5, 0.0])  # Y = 9 at B = 0, so the reference node fails.
    b = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref, factors, 0, lo=-1.0, hi=1.0, n=41, design_Xc=Xc)
    assert not b.reference_acceptable
    assert not b.contains_reference
    assert b.interval_status == rob.OFAT_DISPLACED
    assert np.isclose(b.low_coded, 0.0)
    assert np.isclose(b.high_coded, 1.0)
    assert ref[0] < b.low_coded
    assert "does not contain the nominal point" in b.note
    assert "not a two-sided tolerance" in b.note
    row = _ofat_table_row(factors, Xc, fit, criteria, ref, "A")
    assert np.isclose(row["Mín. (codificado)"], 0.0)
    assert np.isclose(row["Máx. (codificado)"], 1.0)
    assert np.isnan(row["Δ− (vs nominal)"])
    assert np.isnan(row["Δ+ (vs nominal)"])
    assert not bool(row["Nominal aceitável"])
    assert not bool(row["Contém nominal"])
    assert "does not contain" in row["Status do intervalo"]


def test_ofat_no_acceptable_node_collapses_without_a_zero_tolerance():
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    criteria = [rob.AcceptanceCriterion("Y", "min", low=100.0, active=True)]
    ref = np.array([0.25, 0.0])
    b = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref, factors, 0, lo=-1.0, hi=1.0, n=41, design_Xc=Xc)
    assert not b.reference_acceptable
    assert not b.contains_reference
    assert b.interval_status == rob.OFAT_NO_ACCEPTABLE_NODE
    assert np.isclose(b.low_coded, ref[0]) and np.isclose(b.high_coded, ref[0])
    assert "no acceptable" in b.note.lower()
    row = _ofat_table_row(factors, Xc, fit, criteria, ref, "A")
    assert np.isclose(row["Mín. (codificado)"], ref[0])
    assert np.isclose(row["Máx. (codificado)"], ref[0])
    assert np.isnan(row["Δ− (vs nominal)"])
    assert np.isnan(row["Δ+ (vs nominal)"])
    assert row["Status do intervalo"] == rob._OFAT_STATUS_LABEL[rob.OFAT_NO_ACCEPTABLE_NODE]


def test_conservative_acceptance_note_is_a_marginal_intersection():
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    criteria = [rob.AcceptanceCriterion("Y", "min", low=0.0, active=True)]
    cons = rob.evaluate_design_space(
        {"Y": fit}, criteria, Xc[:1], Xc, factors, mode=rob.CONSERVATIVE_MODE)
    mean = rob.evaluate_design_space(
        {"Y": fit}, criteria, Xc[:1], Xc, factors, mode=rob.MEAN_MODE)
    assert rob.MARGINAL_PI_NOTE in " ".join(cons.notes)
    assert "marginal prediction interval" in rob.MARGINAL_PI_NOTE
    assert "not a simultaneous 95% prediction region" in rob.MARGINAL_PI_NOTE
    assert "95% joint coverage" in rob.MARGINAL_PI_NOTE
    assert rob.MARGINAL_PI_NOTE not in " ".join(mean.notes)
    ref = np.array([0.0, 0.0])
    b = rob.ofat_acceptance_interval(
        {"Y": fit}, criteria, ref, factors, 0, lo=-1.0, hi=1.0,
        mode=rob.CONSERVATIVE_MODE, n=11, design_Xc=Xc)
    assert rob.MARGINAL_PI_NOTE in b.note


def test_support_map_and_design_space_share_the_leverage_model():
    """Criterion order selects the leverage model, not the order of the fits dict.

    Linear and quadratic fits of the same runs have different prediction leverage.
    The design-space result and the support-map call must both use the first
    eligible exploratory model.
    """
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    y = 10 + 2 * Xc[:, 0] - Xc[:, 1] + 0.35 * Xc[:, 0] ** 2
    fit_lin = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Linear")
    fit_quad = an.fit_model(Xc, y, candidate_terms(factors, "quadratic"), factors, "Quadratic")
    fits = {"Linear": fit_lin, "Quadratic": fit_quad}
    criteria = [
        rob.AcceptanceCriterion("Quadratic", "min", low=-1e6, active=True),
        rob.AcceptanceCriterion("Linear", "min", low=-1e6, active=True),
    ]
    ref = rob.leverage_reference_fit(fits, criteria)
    assert ref is fit_quad
    query = np.array([[0.75, -0.4], [1.2, 0.0]])
    space = rob.evaluate_design_space(fits, criteria, query, Xc, factors)
    mapped = rob.assess_design_support(factors, Xc, query, ref)
    assert np.allclose(mapped.leverage, space.support.leverage)
    assert list(mapped.flag) == list(space.support.flag)
    assert "Prediction leverage uses the model for Quadratic" in " ".join(space.notes)
    assert "Prediction leverage uses the model for Quadratic" in " ".join(mapped.method_notes)
    other = rob.assess_design_support(factors, Xc, query, fit_lin)
    assert not np.allclose(other.leverage, space.support.leverage)


def test_leverage_note_names_the_response_model_used():
    factors, df, Xc, fit, info = _fit_quadratic_plane()
    sup = rob.assess_design_support(factors, Xc, Xc[:1], fit)
    assert "Prediction leverage uses the model for Y" in " ".join(sup.method_notes)
    y2 = 3.0 + Xc[:, 0]
    fit2 = an.fit_model(Xc, y2, candidate_terms(factors, "linear"), factors, "Second")
    criteria = [
        rob.AcceptanceCriterion("Second", "min", low=0.0, active=True),
        rob.AcceptanceCriterion("Y", "min", low=0.0, active=True),
    ]
    res = rob.evaluate_design_space(
        {"Y": fit, "Second": fit2}, criteria, Xc[:1], Xc, factors)
    joined = " ".join(res.notes)
    assert "Prediction leverage uses the model for Second" in joined
    assert "Prediction leverage uses the model for Y" not in joined
    assert rob.assess_design_support.__kwdefaults__["edge_nn_factor"] == 1.25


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


def _support_flag(train, query):
    train = np.atleast_2d(np.asarray(train, float))
    query = np.atleast_2d(np.asarray(query, float))
    k = train.shape[1]
    factors = [ds.Factor(f"X{i}", -100.0, 100.0) for i in range(k)]
    sup = rob.assess_design_support(factors, train, query, fit=None)
    return str(sup.flag[0]), bool(sup.in_hull[0]), " ".join(sup.method_notes)


def test_nn_reference_excludes_self_above_80_points():
    """Spacing-3 line: a gap midpoint is 1.5 from the design. The true cut is 3.75.
    The old >80 branch used a reference of 1 and a cut of 1.25, so the midpoint was an edge.
    """
    for n in (40, 80, 81, 100):
        train = np.arange(n, dtype=float) * 3.0
        flag, inside, _notes = _support_flag(train.reshape(-1, 1), [[1.5]])
        assert inside, n
        assert flag == rob.SUPPORT_OK, (n, flag)

    # Irregular 2D, n=100, spacing 0.2. Distance 0.6 is an edge under the true cut 0.25
    # and was supported when the reference collapsed to 1.
    c1 = np.array([(i * 0.2, j * 0.2) for i in range(7) for j in range(10)], float)
    c2 = np.array([(10 + i * 0.2, 10 + j * 0.2) for i in range(5) for j in range(6)], float)
    train = np.vstack([c1, c2])
    a = np.array([1.2, 1.8])
    direction = np.array([10.0, 10.0]) - a
    query = a + 0.6 * direction / np.linalg.norm(direction)
    flag, inside, _notes = _support_flag(train, query)
    assert inside and flag == rob.SUPPORT_EDGE

    # Coarse lattice, n=100, spacing 2. A cell center is 1.414 away: inside the true cut 2.5,
    # and an edge under the collapsed cut 1.25. n=80 uses the unchanged matrix path.
    grid100 = np.array([(2 * i, 2 * j) for i in range(10) for j in range(10)], float)
    grid80 = np.array([(2 * i, 2 * j) for i in range(8) for j in range(10)], float)
    for train in (grid100, grid80):
        flag, inside, _notes = _support_flag(train, [[1.0, 1.0]])
        assert inside and flag == rob.SUPPORT_OK, (len(train), flag)
    # The large-design helper matches the self-excluded median, including a non-unit spacing.
    med = rob._median_nn_excluding_self(grid100)
    assert abs(med - 2.0) < 1e-12


def test_hull_failure_is_indeterminate_not_a_bounding_box():
    import scipy.spatial as spatial

    factors = [ds.Factor(n, 0, 10) for n in "ABC"]
    df, _info = ds.build_design("bbd", factors, ["Y"], center_points=3, randomize=False, seed=0)
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(1)
    y = 50 + 10 * Xc[:, 0] + rng.normal(0, 0.05, len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    assert rob.assess_fit_reliability(fit)[0] == rob.RELIABLE
    off = np.array([[0.8, 0.8, 0.8]])
    corner = np.array([[-1.0, -1.0, -1.0]])
    center = np.array([[0.0, 0.0, 0.0]])
    normal = rob.assess_design_support(factors, Xc, np.vstack([center, off, corner]), fit, design_kind="bbd")
    assert normal.flag[0] == rob.SUPPORT_OK
    assert normal.flag[1] == rob.SUPPORT_EXTRAP and not bool(normal.in_hull[1])
    assert normal.flag[2] == rob.SUPPORT_EXTRAP
    assert "bounding box" not in " ".join(normal.method_notes)
    assert "Delaunay" in normal.method_notes[0]

    class BoomHull:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("forced hull failure")

    real = spatial.ConvexHull
    spatial.ConvexHull = BoomHull
    try:
        failed = rob.assess_design_support(factors, Xc, off, fit, design_kind="bbd")
        res = rob.evaluate_design_space(
            {"Y": fit}, [rob.AcceptanceCriterion("Y", "min", low=-1000, active=True)],
            off, Xc, factors, mode=rob.MEAN_MODE, design_kind="bbd")
    finally:
        spatial.ConvexHull = real
    assert failed.flag[0] == rob.SUPPORT_INDETERMINATE
    assert "indeterminate" in failed.method_notes[0]
    assert "bounding box" not in " ".join(failed.method_notes)
    assert bool(res.overall[0])
    assert not bool(res.confidently_robust[0])

    # 2-factor CCD: a point inside the square and outside the octagon stays extrapolation
    # when the hull exists, and does not become confidently robust if the hull fails.
    f2 = [ds.Factor("A", -1, 1), ds.Factor("B", -1, 1)]
    df2, _info2 = ds.build_design("ccd", f2, ["Y"], center_points=1, ccd_type="CCC", randomize=False, seed=0)
    X2 = an.coded_data(df2, f2)
    alpha = float(np.max(np.abs(X2)))
    fit2 = an.fit_model(
        X2, 20 + 3 * X2[:, 0] - 2 * X2[:, 1] + rng.normal(0, 0.05, len(X2)),
        candidate_terms(f2, "linear"), f2, "Y")
    assert rob.assess_fit_reliability(fit2)[0] == rob.RELIABLE
    p1 = np.array([alpha, 0.0])
    p2 = np.array([1.0, 1.0])
    mid = 0.5 * (p1 + p2)
    outward = np.array([alpha, alpha]) - mid
    outward = outward / np.linalg.norm(outward)
    q = (mid + 0.08 * outward).reshape(1, 2)
    ccd = rob.assess_design_support(f2, X2, q, fit2, design_kind="ccd")
    assert ccd.flag[0] == rob.SUPPORT_EXTRAP and not bool(ccd.in_hull[0])
    assert "Delaunay" in ccd.method_notes[0]
    spatial.ConvexHull = BoomHull
    try:
        ccd_fail = rob.evaluate_design_space(
            {"Y": fit2}, [rob.AcceptanceCriterion("Y", "min", low=-1000, active=True)],
            q, X2, f2, mode=rob.MEAN_MODE, design_kind="ccd")
    finally:
        spatial.ConvexHull = real
    assert ccd_fail.support.flag[0] == rob.SUPPORT_INDETERMINATE
    assert bool(ccd_fail.overall[0]) and not bool(ccd_fail.confidently_robust[0])


def test_mixture_hull_is_not_a_bounding_box():
    from doe.mixture import candidates_for, extreme_vertices

    factors = ds.mixture_factors(["A", "B", "C"], [0, 0, 0], [1, 1, 1], 1.0)
    # Three vertices of {A+B+C=1, A<=B}. Too few for a 3D hull; the old box marked an infeasible blend as inside.
    verts = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [0.5, 0.5, 0.0]])
    queries = np.array([
        [0.2, 0.5, 0.3],   # on the simplex, inside the triangle
        [0.4, 0.2, 0.4],   # on the simplex, A>B, outside the triangle, inside the box
        [0.5, 0.5, 0.5],   # off the simplex, inside the box
        [0.0, 1.0, 0.0],   # a vertex
    ])
    sup = rob.assess_design_support(factors, verts, queries, fit=None)
    assert "bounding box" not in " ".join(sup.method_notes)
    assert list(sup.in_hull.astype(bool)) == [True, False, False, True]
    assert sup.flag[1] == rob.SUPPORT_EXTRAP
    assert sup.flag[2] == rob.SUPPORT_EXTRAP

    uv = extreme_vertices(np.zeros(3), np.array([0.6, 0.6, 0.6]))
    q = np.array([[1 / 3, 1 / 3, 1 / 3], [0.5, 0.5, 0.5], [0.8, 0.1, 0.1], [0.6, 0.4, 0.0]])
    sup_u = rob.assess_design_support(factors, uv, q, fit=None)
    assert "bounding box" not in " ".join(sup_u.method_notes)
    assert bool(sup_u.in_hull[0])          # centroid of the constrained region
    assert not bool(sup_u.in_hull[1])      # off the simplex, formerly inside the box
    assert not bool(sup_u.in_hull[2])      # violates an upper bound
    assert bool(sup_u.in_hull[3])          # a vertex

    C, _types = candidates_for(factors, ["A <= B"])
    self_sup = rob.assess_design_support(factors, C, C, fit=None)
    assert "bounding box" not in " ".join(self_sup.method_notes)
    assert bool(np.all(self_sup.in_hull))
    bad = np.array([[0.4, 0.2, 0.4]])
    bad_sup = rob.assess_design_support(factors, C, bad, fit=None)
    assert not bool(bad_sup.in_hull[0]) and bad_sup.flag[0] == rob.SUPPORT_EXTRAP


def test_blocked_leverage_threshold_matches_prediction_estimand():
    factors = [ds.Factor("A", -1, 1), ds.Factor("B", -1, 1)]
    terms = candidate_terms(factors, "linear")
    coded_a = np.array([-1, 1, -1, 1, -1, 1, -1, 1], float)
    coded_b = np.array([-1, -1, 1, 1, -1, -1, 1, 1], float)
    blocks = np.array([1, 1, 1, 1, 2, 2, 2, 2])
    Xc = np.column_stack([coded_a, coded_b])
    blk = np.where(blocks == 2, 1.0, -1.0)
    err = np.array([0.20, -0.10, 0.05, -0.15, 0.10, -0.20, 0.12, -0.02])
    y = 10 + 3 * coded_a - 2 * coded_b + 1.5 * blk + err
    fit = an.fit_model(Xc, y, terms, factors, "Y", blocks=blocks)
    query = np.array([[1.5, 0.5]])
    z = np.array([1.0, 1.5, 0.5])
    block_average = float(z @ fit.beta[:3])
    assert abs(float(fit.predict(query)[0]) - block_average) < 1e-10
    sup = rob.assess_design_support(factors, Xc, query, fit)
    train_h = rob.prediction_leverage(fit, Xc)
    assert abs(sup.max_train_leverage - float(np.max(train_h))) < 1e-12
    assert abs(sup.max_train_leverage - 0.375) < 1e-12
    assert abs(float(np.max(fit.leverage)) - 0.5) < 1e-12
    # Outside the factorial square, so the support flag is still extrapolation.
    assert sup.flag[0] == rob.SUPPORT_EXTRAP and not bool(sup.in_hull[0])

    rows = np.array([
        [-1, -1], [-1, 1], [1, -1], [1, 1], [0, 0],
        [1, 0.2], [0.7, 1], [1, 1],
    ], float)
    blocks_u = np.array([1, 1, 1, 1, 1, 2, 2, 2])
    err_u = np.array([0.3, -0.2, 0.1, -0.05, 0.15, 0.25, -0.18, 0.08])
    blk_u = np.where(blocks_u == 2, 1.0, -1.0)
    y_u = 8 + 2 * rows[:, 0] - rows[:, 1] + 1.2 * blk_u + err_u
    fit_u = an.fit_model(rows, y_u, terms, factors, "Y", blocks=blocks_u)
    sup_u = rob.assess_design_support(factors, rows, rows, fit_u)
    # These two design points were extrapolation when prediction leverage was compared
    # with the full-model hat diagonal. They lie in the hull.
    assert sup_u.flag[0] == rob.SUPPORT_OK and bool(sup_u.in_hull[0])
    assert sup_u.flag[1] == rob.SUPPORT_OK and bool(sup_u.in_hull[1])
    assert float(np.max(fit_u.leverage)) + 0.2 < sup_u.max_train_leverage


def _transformed_fit(kind, x, y):
    factors = [ds.Factor("A", -2, 3)]
    names = {"id": "Nenhuma", "ln": "ln(y)", "log10": "log10(y)", "sqrt": "raiz(y)", "recip": "1/y"}
    return an.fit_model(np.asarray(x, float).reshape(-1, 1), np.asarray(y, float),
                        candidate_terms(factors, "linear"), factors, "Y", transform=names[kind])


def test_transformed_intervals_reject_nonmonotone_inverses():
    x = np.linspace(-1, 1, 8)
    e = np.array([0.05, -0.02, 0.03, -0.04, 0.02, -0.03, 0.01, -0.02])
    cases = {
        "id": (x, 10 + 2 * x + e, [0.0, 1.2]),
        "ln": (x, np.exp(1.5 + 0.4 * x + e), [0.0, 0.5]),
        "log10": (x, 10 ** (1.2 + 0.25 * x + 0.5 * e), [0.0, 0.5]),
        "sqrt": (x, (3 + 0.4 * x + 0.2 * e) ** 2, [0.0, 0.5]),
    }
    inv = {"id": lambda z: z, "ln": np.exp, "log10": lambda z: 10.0 ** z, "sqrt": np.square}
    for kind, (xx, yy, xnew) in cases.items():
        fit = _transformed_fit(kind, xx, yy)
        tab = fit.intervals(np.asarray(xnew, float).reshape(-1, 1), 0.95)
        assert np.isfinite(tab["Previsto"]).all()
        assert np.isfinite(tab["IP 95% inf"]).all() and np.isfinite(tab["IP 95% sup"]).all()
        # Independent inversion of the estimation-scale prediction interval.
        fwd = {"id": lambda v: v, "ln": np.log, "log10": np.log10, "sqrt": np.sqrt}[kind]
        yt = fwd(np.asarray(yy, float))
        X = np.column_stack([np.ones(len(xx)), xx])
        xtx = np.linalg.inv(X.T @ X)
        beta = xtx @ X.T @ yt
        mse = float((yt - X @ beta) @ (yt - X @ beta)) / (len(xx) - 2)
        tc = float(stats.t.ppf(0.975, len(xx) - 2))
        for i, xn in enumerate(xnew):
            z = np.array([1.0, xn])
            mu = float(z @ beta)
            se = np.sqrt((float(z @ xtx @ z) + 1.0) * mse)
            lo, hi = inv[kind](mu - tc * se), inv[kind](mu + tc * se)
            assert abs(float(tab["Previsto"].iloc[i]) - inv[kind](mu)) < 1e-8
            assert abs(float(tab["IP 95% inf"].iloc[i]) - min(lo, hi)) < 1e-8
            assert abs(float(tab["IP 95% sup"].iloc[i]) - max(lo, hi)) < 1e-8

    # Square-root intervals whose estimation-scale lower bound is negative are withheld.
    # The four positions of that bound are checked in test_sqrt_intervals_by_estimation_lower_bound.
    x2 = np.linspace(0, 1, 8)
    noise = np.array([0.02, -0.015, 0.01, -0.02, 0.018, -0.012, 0.008, -0.009])
    latent = 0.40 - 0.28 * x2 + noise
    fit_s = _transformed_fit("sqrt", x2, latent ** 2)
    cross = fit_s.intervals(np.array([[1.35]]), 0.95)
    assert np.isfinite(cross["Previsto"].iloc[0])
    assert np.isnan(cross["IP 95% inf"].iloc[0]) and np.isnan(cross["IC 95% inf"].iloc[0])
    below = fit_s.intervals(np.array([[1.8]]), 0.95)
    assert np.isfinite(below["Previsto"].iloc[0])
    assert np.isnan(below["IP 95% inf"].iloc[0]) and np.isnan(below["IP 95% sup"].iloc[0])

    # Reciprocal interval that contains zero is not a finite interval. One that stays negative is.
    xr = np.array([-1, -0.75, -0.5, -0.25, 0.25, 0.5, 0.75, 1.0])
    er = np.array([0.02, -0.015, 0.01, -0.008, 0.012, -0.01, 0.018, -0.016])
    zt = 0.35 * xr + er
    fit_r = _transformed_fit("recip", xr, 1.0 / zt)
    at0 = fit_r.intervals(np.array([[0.0]]), 0.95)
    pred0 = float(at0["Previsto"].iloc[0])
    assert np.isfinite(pred0) and abs(pred0 - 727.272727) < 1e-4
    assert np.isnan(at0["IP 95% inf"].iloc[0]) and np.isnan(at0["IP 95% sup"].iloc[0])
    away = fit_r.intervals(np.array([[-0.8]]), 0.95)
    assert np.isfinite(away["IP 95% inf"]).all()
    assert float(away["IP 95% inf"].iloc[0]) <= float(away["Previsto"].iloc[0]) <= float(away["IP 95% sup"].iloc[0])


def test_check_status_does_not_call_a_missing_statistic_passed():
    """Missing model p, predicted R², lack of fit, and variance stay not_assessed."""
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, _ = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3], randomize=False, seed=0)
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(0)
    y = 10 + 2 * Xc[:, 0] - Xc[:, 1] + rng.normal(0, 0.05, len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    from dataclasses import replace
    stripped = replace(fit, stats={
        **fit.stats,
        "R² predito": np.nan,
        "R² ajustado": np.nan,
        "Breusch-Pagan (p)": np.nan,
    }, anova=fit.anova.iloc[0:0].copy())
    status = rob.assess_check_status(stripped)
    assert status[rob.CHECK_MODEL_P] == rob.ASSESS_NOT_ASSESSED
    assert status[rob.CHECK_PREDICTED_R2] == rob.ASSESS_NOT_ASSESSED
    assert status[rob.CHECK_LACK_OF_FIT] == rob.ASSESS_NOT_ASSESSED
    assert status[rob.CHECK_VARIANCE] == rob.ASSESS_NOT_ASSESSED
    assert rob.ASSESS_PASSED not in status.values()
    # A missing predicted R² does not by itself change a reliable label.
    assert rob.assess_fit_reliability(fit)[0] == rob.RELIABLE
    assert rob.assess_fit_reliability(stripped)[0] == rob.RELIABLE


def test_exact_fit_is_exploratory_and_not_definitive():
    state = np.random.get_state()
    try:
        factors, _df, Xc, fit, _info = _fit_quadratic_plane()
    finally:
        np.random.set_state(state)
    assert fit.exact_fit
    rel, _reasons = rob.assess_fit_reliability(fit)
    assert rel == rob.EXACT_FIT
    criteria = [rob.AcceptanceCriterion("Y", "min", low=9.0, active=True)]
    avail = rob.classify_models({"Y": fit}, criteria)["Y"]
    assert avail.exploratory_ok and not avail.design_space_ok
    ip_ok, _ = rob.assess_prediction_interval_eligibility(fit, rel)
    assert not ip_ok and not avail.intervals_ok
    assert np.isfinite(fit.predict(np.array([[0.0, 0.0]]))[0])
    grid = rob.build_prediction_grid(factors, *rob.experimental_bounds_coded(factors, Xc), n_levels=3)
    res = rob.evaluate_design_space({"Y": fit}, criteria, grid, Xc, factors, mode=rob.MEAN_MODE)
    assert not res.evaluable
    assert not np.any(res.confidently_robust)
    assert "Y" in res.predictions
    cons = rob.confirmation_predictions(
        {"Y": fit}, criteria, np.array([[0.0, 0.0]]), factors, mode=rob.CONSERVATIVE_MODE)
    assert np.isfinite(cons.iloc[0]["Previsto"])
    assert not bool(cons.iloc[0]["Passa previsto"])


def test_zero_pure_error_lack_of_fit():
    """Positive lack-of-fit SS with zero pure error fails. Both sums at zero are not a pass."""
    from doe.interpret import interpret
    factor = [ds.Factor("A", 0, 2)]
    # Identical replicates at 0, and a small departure from a straight line.
    x_bad = np.array([[0.0], [0.0], [1.0], [2.0]])
    y_bad = np.array([0.0, 0.0, 10.0, 20.5])
    fit_bad = an.fit_model(x_bad, y_bad, candidate_terms(factor, "linear"), factor, "Y")
    assert not fit_bad.exact_fit
    p_lof = rob._anova_p(fit_bad, "  Falta de ajuste")
    assert p_lof == 0.0
    assert rob.assess_check_status(fit_bad)[rob.CHECK_LACK_OF_FIT] == rob.ASSESS_FAILED
    assert rob.assess_fit_reliability(fit_bad)[0] == rob.MARGINAL

    # Points lie on a straight line, including a replicate, with lack-of-fit df left over.
    x_ok = np.array([[0.0], [0.0], [1.0], [2.0]])
    y_ok = np.array([1.0, 1.0, 2.0, 3.0])
    fit_ok = an.fit_model(x_ok, y_ok, candidate_terms(factor, "linear"), factor, "Y")
    assert fit_ok.exact_fit
    assert not np.isfinite(rob._anova_p(fit_ok, "  Falta de ajuste"))
    assert rob.assess_check_status(fit_ok)[rob.CHECK_LACK_OF_FIT] == rob.ASSESS_NOT_ASSESSED
    messages = [msg for _level, msg in interpret(fit_ok)]
    assert any("not assessed" in msg for msg in messages)
    assert not any("not significant" in msg.lower() for msg in messages)


def test_analysis_r2_gap_warning_uses_the_reliability_conjunction():
    phrase = "Predicted R² is more than 0.20 below adjusted R² and predicted R² is below 0.50."
    factors = [ds.Factor("A", 0, 10)]
    x = np.linspace(-1, 1, 8).reshape(-1, 1)
    y = 3 + 0.4 * x[:, 0] + np.array([0.05, -0.02, 0.03, -0.04, 0.02, -0.03, 0.01, -0.02])
    quiet = an.fit_model(x, y, candidate_terms(factors, "linear"), factors, "Y")
    assert phrase not in quiet.warnings
    factors2 = [ds.Factor("A", -1, 1), ds.Factor("B", -1, 1)]
    X = np.array([[-1, -1], [-1, 1], [1, -1], [1, 1], [0, 0], [-1, 0], [1, 0], [0, -1], [0, 1],
                  [-0.5, -0.5], [0.5, 0.5], [0.5, -0.5]], float)
    y2 = 2 + X[:, 0] - 0.5 * X[:, 1] + 0.2 * X[:, 0] * X[:, 1]
    y2 = y2.copy()
    y2[-1] = 40
    flagged = an.fit_model(X, y2, candidate_terms(factors2, "quadratic"), factors2, "Y")
    gap = flagged.stats["R² ajustado"] - flagged.stats["R² predito"]
    assert gap > 0.20 and flagged.stats["R² predito"] < 0.50
    assert phrase in flagged.warnings


def _estimation_pi_ends(fit, x):
    """Estimation-scale 95% prediction-interval ends, computed independently of intervals()."""
    X = fit.design_matrix(np.array([[float(x)]]))
    mean = float((X @ fit.beta[: fit.n_pred])[0])
    V = fit.xtx_inv[: fit.n_pred, : fit.n_pred]
    var = float(np.einsum("ij,jk,ik->i", X, V, X)[0] * fit.mse)
    se = float(np.sqrt(var + fit.mse))
    tc = float(stats.t.ppf(0.975, fit.df_resid))
    return mean - tc * se, mean + tc * se


def test_sqrt_intervals_by_estimation_lower_bound():
    """Square-root IC and IP follow the estimation-scale lower bound.

    Below zero, crossing zero, and an interval that ends at zero from below are withheld.
    A lower bound of exactly zero, and an interval entirely above zero, stay finite.
    The point prediction is unchanged in every case.
    """
    x2 = np.linspace(0, 1, 8)
    noise = np.array([0.02, -0.015, 0.01, -0.02, 0.018, -0.012, 0.008, -0.009])
    fit = _transformed_fit("sqrt", x2, (0.40 - 0.28 * x2 + noise) ** 2)

    # x=1.0 is entirely above zero, x=1.35 crosses zero, x=1.8 is entirely below zero.
    for x, kind in ((1.0, "above"), (1.35, "cross"), (1.8, "below")):
        lo, hi = _estimation_pi_ends(fit, x)
        tab = fit.intervals(np.array([[x]]), 0.95)
        pred = float(fit.predict(np.array([[x]]))[0])
        assert abs(float(tab["Previsto"].iloc[0]) - pred) < 1e-12
        if kind == "above":
            assert lo > 0.0
            assert np.isfinite(tab["IP 95% inf"].iloc[0]) and np.isfinite(tab["IP 95% sup"].iloc[0])
            assert np.isfinite(tab["IC 95% inf"].iloc[0]) and np.isfinite(tab["IC 95% sup"].iloc[0])
            assert float(tab["IP 95% inf"].iloc[0]) <= pred <= float(tab["IP 95% sup"].iloc[0])
        else:
            assert lo < 0.0
            assert (hi < 0.0) if kind == "below" else (hi > 0.0)
            for lab in ("IP", "IC"):
                assert np.isnan(tab[f"{lab} 95% inf"].iloc[0])
                assert np.isnan(tab[f"{lab} 95% sup"].iloc[0])

    # Lower bound exactly zero: shift only the intercept so the prediction interval starts at 0.
    from dataclasses import replace
    X = fit.design_matrix(np.array([[0.0]]))
    V = fit.xtx_inv[: fit.n_pred, : fit.n_pred]
    var = float(np.einsum("ij,jk,ik->i", X, V, X)[0] * fit.mse)
    se = float(np.sqrt(var + fit.mse))
    tc = float(stats.t.ppf(0.975, fit.df_resid))
    beta = np.zeros(fit.beta.shape, dtype=float)
    beta[0] = tc * se
    touched = replace(fit, beta=beta)
    lo, hi = _estimation_pi_ends(touched, 0.0)
    assert lo == 0.0 and hi > 0.0
    tab = touched.intervals(np.array([[0.0]]), 0.95)
    pred = float(touched.predict(np.array([[0.0]]))[0])
    assert abs(float(tab["Previsto"].iloc[0]) - pred) < 1e-12
    assert np.isfinite(pred)
    assert np.isfinite(tab["IP 95% inf"].iloc[0]) and np.isfinite(tab["IP 95% sup"].iloc[0])
    assert np.isfinite(tab["IC 95% inf"].iloc[0]) and np.isfinite(tab["IC 95% sup"].iloc[0])
    assert float(tab["IP 95% inf"].iloc[0]) <= pred <= float(tab["IP 95% sup"].iloc[0])

    # A lower bound a hair below zero is withheld, including an interval that only touches zero from below.
    rule = an._inverse_interval_ok
    assert not bool(rule("raiz(y)", np.array([-2.0]), np.array([-0.2]))[0])
    assert not bool(rule("raiz(y)", np.array([-1.0]), np.array([1.0]))[0])
    assert not bool(rule("raiz(y)", np.array([-1.0]), np.array([0.0]))[0])
    assert bool(rule("raiz(y)", np.array([0.0]), np.array([1.0]))[0])
    assert bool(rule("raiz(y)", np.array([0.2]), np.array([1.4]))[0])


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
        print("all robustness tests passed")
    raise SystemExit(1 if failed else 0)
