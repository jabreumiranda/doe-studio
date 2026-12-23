"""Manual candidate evaluation: same prediction/D path as the optimizer."""
from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pandas as pd

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import optimize as opt  # noqa: E402


def _toy_problem():
    """Small 2-factor quadratic with known goals — fast unit fixture."""
    factors = [
        ds.Factor("A", 0.0, 10.0, unit="u"),
        ds.Factor("B", 0.0, 10.0, unit="u"),
        ds.Factor("Gradiente", -1.0, 1.0, unit=""),
    ]
    rng = np.random.default_rng(0)
    Xc = rng.uniform(-1, 1, size=(24, 3))
    # y1 increases with A-ish coded x0; y2 prefers mid B
    y1 = 5 + 3 * Xc[:, 0] - 0.5 * Xc[:, 0] ** 2 + 0.2 * Xc[:, 2] + rng.normal(0, 0.05, 24)
    y2 = 8 - 2 * Xc[:, 1] ** 2 + 0.1 * Xc[:, 2] + rng.normal(0, 0.05, 24)
    terms = [(), (0,), (1,), (2,), (0, 0), (1, 1)]
    f1 = an.fit_model(Xc, y1, terms, factors, "Y1")
    f2 = an.fit_model(Xc, y2, terms, factors, "Y2")
    fits = {"Y1": f1, "Y2": f2}
    goals = {
        "Y1": opt.Goal("max", float(y1.min()), float(y1.max()), None, 1.0, 3.0),
        "Y2": opt.Goal("max", float(y2.min()), float(y2.max()), None, 1.0, 3.0),
    }
    lo = np.array([-1.0, -1.0, -1.0])
    hi = np.array([1.0, 1.0, 1.0])
    return factors, fits, goals, lo, hi


def _actual_from_coded(factors, coded):
    coded = np.asarray(coded, float).ravel()
    out = {}
    for i, f in enumerate(factors):
        if f.is_categorical:
            out[f.name] = f.levels[int(round(coded[i]))]
        else:
            out[f.name] = float(f.to_real(coded[i]))
    return out


def test_manual_at_optimizer_solution_matches_D_and_predictions():
    factors, fits, goals, lo, hi = _toy_problem()
    tab, coded, _ = opt.optimize_desirability_report(fits, goals, lo, hi, n_solutions=1, seed=0)
    x = coded[0]
    actual = _actual_from_coded(factors, x)
    fits_before = {n: copy.copy(f.beta) for n, f in fits.items()}
    goals_before = {n: (g.kind, g.low, g.high, g.weight, g.importance) for n, g in goals.items()}

    man = opt.evaluate_manual_candidate(fits, goals, factors, actual)
    assert man.ok
    assert np.allclose(man.coded, x, atol=1e-10)
    assert abs(man.D - float(tab["Desejabilidade"].iloc[0])) < 1e-10
    for name in fits:
        assert abs(man.predictions[name] - float(tab[name].iloc[0])) < 1e-10
        assert abs(man.individual_d[name] - float(tab[f"d({name})"].iloc[0])) < 1e-10

    # No mutation of models / goals
    for n, f in fits.items():
        assert np.allclose(f.beta, fits_before[n])
    for n, g in goals.items():
        assert (g.kind, g.low, g.high, g.weight, g.importance) == goals_before[n]


def test_rounded_candidate_recalculates_D():
    factors, fits, goals, lo, hi = _toy_problem()
    tab, coded, _ = opt.optimize_desirability_report(fits, goals, lo, hi, n_solutions=1, seed=0)
    x = coded[0]
    actual = _actual_from_coded(factors, x)
    # Round A to a convenient value still inside bounds
    actual["A"] = round(actual["A"], 0)  # integer
    man = opt.evaluate_manual_candidate(fits, goals, factors, actual)
    assert man.ok
    # Expect a recalculated (generally different) D unless the round was a no-op
    if abs(actual["A"] - float(factors[0].to_real(x[0]))) > 1e-12:
        assert abs(man.D - float(tab["Desejabilidade"].iloc[0])) > 1e-12 or not np.allclose(
            man.coded, x)
    # Predictions must match direct predict at the coded point
    D2, parts = opt.overall_desirability(fits, goals, man.coded[None, :])
    assert abs(man.D - float(D2[0])) < 1e-12
    for name in fits:
        assert abs(man.predictions[name] - float(fits[name].predict(man.coded[None, :])[0])) < 1e-12


def test_display_rounding_snaps_to_reference_coded():
    """Table/UI sig-fig rounding must not falsely drive D→0 on a bound-sitting optimum."""
    factors, fits, goals, lo, hi = _toy_problem()
    # Add a hard range goal that sits on the boundary at the optimum (like Flu tR).
    tab, coded, _ = opt.optimize_desirability_report(fits, goals, lo, hi, n_solutions=1, seed=0)
    x = coded[0]
    y1 = float(fits["Y1"].predict(x[None, :])[0])
    goals_bound = dict(goals)
    goals_bound["Y1"] = opt.Goal("range", y1 - 1.0, y1, None, 1.0, 3.0)  # upper = exact pred
    D_exact, _ = opt.overall_desirability(fits, goals_bound, x[None, :])
    assert float(D_exact[0]) > 0

    # Simulate Streamlit/table rounding of natural units
    actual = {f.name: float(f"{float(f.to_real(x[i])):.6g}") for i, f in enumerate(factors)}
    man_snap = opt.evaluate_manual_candidate(
        fits, goals_bound, factors, actual, reference_coded=x)
    assert man_snap.ok and man_snap.snapped_to_reference
    assert abs(man_snap.D - float(D_exact[0])) < 1e-12
    assert np.allclose(man_snap.coded, x)


def test_changing_one_factor_updates_predictions_and_D():
    factors, fits, goals, lo, hi = _toy_problem()
    _, coded, _ = opt.optimize_desirability_report(fits, goals, lo, hi, n_solutions=1, seed=1)
    base = _actual_from_coded(factors, coded[0])
    m0 = opt.evaluate_manual_candidate(fits, goals, factors, base)
    alt = dict(base)
    # Step inward if the candidate already sits on the upper bound. A clipped
    # +1.5 there is the same point, down to a few units in the last place.
    span = float(factors[1].high - factors[1].low)
    step = 0.15 * span
    target = base["B"] + step
    if target > factors[1].high - 1e-8:
        target = base["B"] - step
    alt["B"] = float(np.clip(target, factors[1].low, factors[1].high))
    assert abs(alt["B"] - base["B"]) > 1e-6
    m1 = opt.evaluate_manual_candidate(fits, goals, factors, alt)
    assert m0.ok and m1.ok
    assert abs(m0.predictions["Y2"] - m1.predictions["Y2"]) > 1e-8
    assert abs(m0.D - m1.D) > 1e-10


def test_out_of_range_rejected():
    factors, fits, goals, lo, hi = _toy_problem()
    actual = {"A": 0.0, "B": 0.0, "Gradiente": 0.0}
    bad = dict(actual)
    bad["A"] = 99.0  # outside [0, 10]
    man = opt.evaluate_manual_candidate(fits, goals, factors, bad)
    assert not man.ok
    assert "A" in man.message
    # Valid still works
    assert opt.evaluate_manual_candidate(fits, goals, factors, actual).ok


def test_manual_eval_does_not_modify_fits_or_opt_settings_snapshot():
    factors, fits, goals, lo, hi = _toy_problem()
    tab, coded, report = opt.optimize_desirability_report(fits, goals, lo, hi, n_solutions=2, seed=0)
    opt_settings = {
        "goals": goals,
        "lower": lo.copy(),
        "upper": hi.copy(),
        "use_full_region": False,
        "result_D": float(tab["Desejabilidade"].iloc[0]),
    }
    settings_snap = copy.deepcopy({
        "lower": opt_settings["lower"].tolist(),
        "upper": opt_settings["upper"].tolist(),
        "use_full_region": opt_settings["use_full_region"],
        "result_D": opt_settings["result_D"],
        "goal_kinds": {n: g.kind for n, g in goals.items()},
    })
    beta_snap = {n: f.beta.copy() for n, f in fits.items()}
    actual = _actual_from_coded(factors, coded[0])
    actual["A"] = float(np.clip(round(actual["A"] * 2) / 2, 0, 10))
    man = opt.evaluate_manual_candidate(fits, goals, factors, actual)
    assert man.ok
    for n, f in fits.items():
        assert np.allclose(f.beta, beta_snap[n])
    assert opt_settings["lower"].tolist() == settings_snap["lower"]
    assert opt_settings["upper"].tolist() == settings_snap["upper"]
    assert opt_settings["use_full_region"] == settings_snap["use_full_region"]
    assert opt_settings["result_D"] == settings_snap["result_D"]
    assert {n: g.kind for n, g in goals.items()} == settings_snap["goal_kinds"]
    # Optimizer snapshot table unchanged
    assert float(tab["Desejabilidade"].iloc[0]) == settings_snap["result_D"]
    assert report.feasible == (settings_snap["result_D"] > 0)


def test_search_domain_checkbox_does_not_change_manual_eval():
    factors, fits, goals, lo_c, hi_c = _toy_problem()
    lo_off, hi_off = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=False)
    lo_on, hi_on = opt.experimental_search_bounds(lo_c, hi_c, use_full_region=True)
    # Point inside both domains
    x = np.array([0.25, -0.4, 0.1])
    actual = _actual_from_coded(factors, x)
    m_off = opt.evaluate_manual_candidate(fits, goals, factors, actual)
    m_on = opt.evaluate_manual_candidate(fits, goals, factors, actual)
    assert m_off.ok and m_on.ok
    assert abs(m_off.D - m_on.D) < 1e-14
    for name in fits:
        assert abs(m_off.predictions[name] - m_on.predictions[name]) < 1e-14
    # Sanity: bounds helpers still return arrays (checkbox only affects search, not this API)
    assert lo_off.shape == lo_on.shape == (3,)


def test_gradient_coded_to_natural_from_factor_config():
    # A coded factor whose natural scale is the coded interval itself.
    g = ds.Factor("Gradient", -1.0, 1.0)
    info = opt.gradient_setting_display(g, -0.5)
    assert abs(info["coded"] - (-0.5)) < 1e-12
    assert abs(info["natural"] - (-0.5)) < 1e-12
    assert info["profile"] is None
    assert info["limitation"]

    # Natural bounds on the same factor: coded −1/+1/0 map to the declared low/high/midpoint.
    g_nat = ds.Factor("Solvent fraction", 5.0, 95.0, unit="%")
    info2 = opt.gradient_setting_display(g_nat, -1.0)
    assert abs(info2["natural"] - 5.0) < 1e-12
    info3 = opt.gradient_setting_display(g_nat, 1.0)
    assert abs(info3["natural"] - 95.0) < 1e-12
    info4 = opt.gradient_setting_display(g_nat, 0.0)
    assert abs(info4["natural"] - 50.0) < 1e-12

    profiles = {-1.0: "slow ramp", 1.0: "fast ramp"}
    mapped = opt.gradient_setting_display(g, -1.0, profile_map=profiles)
    assert mapped["profile"] == profiles[-1.0]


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
        print("all manual-candidate tests passed")
    raise SystemExit(1 if failed else 0)
