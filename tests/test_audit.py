"""Regression tests for the scientific audit (desirability search, categorical search, back-transformation,
power of quadratic terms, numerical robustness).

Each test states the reference it is checked against (analytical solution, SciPy/statsmodels or simulation).
Run with:  .venv\\Scripts\\python.exe tests\\test_audit.py      (some tests need statsmodels)
"""
import itertools
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import optimize as opt  # noqa: E402
from doe.model import candidate_terms  # noqa: E402


# --------------------------------------------------------------------------- #
# Priority 1: "within range" goals
# --------------------------------------------------------------------------- #
def _linear_fit(scale_low=0.0, scale_high=10.0):
    """Exact linear response y = 50 + 10 A + 5 B - 3 C (coded units) on a 2^3 + 2 center points design."""
    Xc = np.vstack([ds.two_level_full(3), np.zeros((2, 3))])
    y = 50 + 10 * Xc[:, 0] + 5 * Xc[:, 1] - 3 * Xc[:, 2] + np.array([0] * 8 + [1e-3, -1e-3])
    factors = [ds.Factor(n, scale_low, scale_high) for n in ("X1", "X2", "X3")]
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    return fit


def test_range_goal_finds_narrow_feasible_band():
    # The band [63.000, 63.001] is reachable (y spans 32..68) but occupies a tiny fraction of the region.
    for scale in ((0.0, 10.0), (1e-6, 2e-6), (1e6, 3e6)):
        fit = _linear_fit(*scale)
        goals = {"Y": opt.Goal("range", 63.0, 63.001)}
        for seed in range(4):
            res, coded = opt.optimize_desirability({"Y": fit}, goals, -np.ones(3), np.ones(3), seed=seed)
            y = fit.predict(coded[:1])[0]
            assert 63.0 <= y <= 63.001, (scale, seed, y)
            assert res["Desejabilidade"].iloc[0] == 1.0, (scale, seed)


def test_range_goal_combined_with_maximize():
    # Y in [63, 63.001] and maximize Z = B: analytical optimum B = 1, 10A - 3C = 8 (feasible), Z = 1.
    fit = _linear_fit()
    Xc, factors = fit.Xc, fit.factors
    z = Xc[:, 1] + np.array([0] * 8 + [1e-3, -1e-3])
    fz = an.fit_model(Xc, z, candidate_terms(factors, "linear"), factors, "Z")
    goals = {"Y": opt.Goal("range", 63.0, 63.001), "Z": opt.Goal("max", -1.0, 1.0)}
    for seed in range(3):
        res, coded = opt.optimize_desirability({"Y": fit, "Z": fz}, goals, -np.ones(3), np.ones(3), seed=seed)
        assert 63.0 <= fit.predict(coded[:1])[0] <= 63.001, seed
        assert res["Desejabilidade"].iloc[0] > 0.999, (seed, res["Desejabilidade"].iloc[0])


def test_infeasible_range_is_reported_not_declared_success():
    fit = _linear_fit()
    goals = {"Y": opt.Goal("range", 100.0, 101.0)}  # y never exceeds 68
    res, coded, report = opt.optimize_desirability_report({"Y": fit}, goals, -np.ones(3), np.ones(3), seed=0)
    assert not report.feasible and report.message
    assert (res["Desejabilidade"] == 0).all()
    assert not res["Viável?"].any()
    # The closest point (maximum y = 68 at A = B = 1, C = -1) is returned as the best approximation.
    assert np.allclose(coded[0], [1, 1, -1], atol=1e-3)


# --------------------------------------------------------------------------- #
# Priority 2: categorical search space larger than 64 combinations
# --------------------------------------------------------------------------- #
C7 = np.array([1.0, -0.8, 0.6, -0.4, 0.3, -0.2, 0.1])


def _seven_binary_fit():
    """y = 10 + sum c_i [level_i = 1] + 2 A: additive, global optimum known (levels 1,0,1,0,1,0,1 and A = +1)."""
    combos = np.array(list(itertools.product([0, 1], repeat=7)), float)
    rows = np.array([np.r_[c, a] for c in combos for a in (-1.0, 1.0)])
    y = 10 + rows[:, :7] @ C7 + 2 * rows[:, 7]
    factors = [ds.Factor(f"K{i + 1}", kind=ds.CATEGORICAL, levels=["L0", "L1"]) for i in range(7)]
    factors.append(ds.Factor("A", 0, 1))
    y = y + np.tile([1e-4, -1e-4], len(y) // 2)
    return an.fit_model(rows, y, candidate_terms(factors, "linear"), factors, "Y")


def test_seven_binary_factors_find_global_optimum():
    fit = _seven_binary_fit()
    best = np.r_[(C7 > 0).astype(float), 1.0]
    goals = {"Y": opt.Goal("max", 4.0, float(fit.predict(best[None, :])[0]))}
    lower, upper = np.r_[np.zeros(7), -1.0], np.r_[np.zeros(7), 1.0]
    misses = []
    for seed in range(6):
        res, coded = opt.optimize_desirability({"Y": fit}, goals, lower, upper, seed=seed)
        if not np.allclose(coded[0], best, atol=1e-3):
            misses.append(seed)
    assert not misses, f"global optimum missed for seeds {misses}"


def _binary_fit(k, numeric=True, coefs=None):
    coefs = np.linspace(1.0, 0.1, k) * np.where(np.arange(k) % 2 == 0, 1, -1) if coefs is None else coefs
    combos = np.array(list(itertools.product([0, 1], repeat=k)), float)
    rows = np.array([np.r_[c, a] for c in combos for a in (-1.0, 1.0)]) if numeric else combos
    y = 10 + rows[:, :k] @ coefs + (2 * rows[:, k] if numeric else 0) + np.tile([1e-4, -1e-4], len(rows) // 2)
    factors = [ds.Factor(f"K{i + 1}", kind=ds.CATEGORICAL, levels=["L0", "L1"]) for i in range(k)]
    if numeric:
        factors.append(ds.Factor("A", 0, 1))
    fit = an.fit_model(rows, y, candidate_terms(factors, "linear"), factors, "Y")
    best = np.r_[(coefs > 0).astype(float), [1.0] if numeric else []]
    return fit, best


def test_categorical_only_large_space_is_enumerated_exactly():
    fit, best = _binary_fit(10, numeric=False)  # 1024 combinations, nothing continuous
    goals = {"Y": opt.Goal("max", 0.0, float(fit.predict(best[None, :])[0]))}
    res, coded, rep = opt.optimize_desirability_report({"Y": fit}, goals, np.zeros(10), np.zeros(10), seed=3)
    assert rep.categorical_search == "exhaustive" and rep.global_categorical_guarantee
    assert rep.n_combinations == rep.n_combinations_screened == 1024
    assert np.array_equal(coded[0], best)


def test_partial_categorical_search_is_declared_and_reproducible():
    fit, best = _binary_fit(9)  # 512 combinations > EXHAUSTIVE_LIMIT with a continuous factor
    goals = {"Y": opt.Goal("max", 0.0, float(fit.predict(best[None, :])[0]))}
    lo, hi = np.r_[np.zeros(9), -1.0], np.r_[np.zeros(9), 1.0]
    r1, c1, rep1 = opt.optimize_desirability_report({"Y": fit}, goals, lo, hi, seed=11)
    r2, c2, rep2 = opt.optimize_desirability_report({"Y": fit}, goals, lo, hi, seed=11)
    assert rep1.categorical_search == "screened" and not rep1.global_categorical_guarantee
    assert "garantido" in rep1.message or "guaranteed" in rep1.message
    assert rep1.seed == 11 and rep1.parameters["max_optimized"] == opt.MAX_OPTIMIZED
    assert np.array_equal(c1, c2) and r1.equals(r2)
    assert np.allclose(c1[0], best, atol=1e-3)  # additive model: screening ranks the true optimum first


def test_allowed_levels_and_bounds_are_respected_by_every_solution():
    fit, best = _binary_fit(3)
    goals = {"Y": opt.Goal("max", 0.0, 20.0)}
    lo, hi = np.r_[np.zeros(3), -0.5], np.r_[np.zeros(3), 0.25]
    res, coded, rep = opt.optimize_desirability_report({"Y": fit}, goals, lo, hi, seed=0, cat_levels={0: [1], 2: [0]})
    assert (coded[:, 0] == 1).all() and (coded[:, 2] == 0).all()
    assert (coded[:, 3] >= -0.5 - 1e-9).all() and (coded[:, 3] <= 0.25 + 1e-9).all()
    assert np.allclose(coded[0, 3], 0.25, atol=1e-6)


def test_reported_desirability_is_the_original_d():
    fit = _linear_fit()
    goals = {"Y": opt.Goal("range", 60.0, 61.0), "Y2": opt.Goal("max", 40.0, 70.0)}
    fits = {"Y": fit, "Y2": fit}
    res, coded, rep = opt.optimize_desirability_report(fits, goals, -np.ones(3), np.ones(3), seed=5)
    D, parts = opt.overall_desirability(fits, goals, coded)
    assert np.allclose(res["Desejabilidade"], D) and rep.feasible
    # Analytical optimum: Y as large as allowed by the range -> Y = 61, d(Y2) = 21/30.
    assert abs(res["Desejabilidade"].iloc[0] - np.sqrt(21 / 30)) < 1e-6


def test_mixture_range_goal():
    # Scheffe linear blend y = 10 x1 + 20 x2 + 30 x3; band [24.000, 24.001] with x3 <= 0.5.
    factors = [ds.Factor(n, 0, 1, kind=ds.MIXTURE) for n in ("x1", "x2", "x3")]
    X = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, 0], [.5, 0, .5], [0, .5, .5], [1 / 3] * 3], float)
    y = X @ [10, 20, 30] + np.array([0, 0, 0, 0, 0, 0, 1e-4])
    fit = an.fit_model(X, y, candidate_terms(factors, "linear"), factors, "Y")
    goals = {"Y": opt.Goal("range", 24.0, 24.001)}
    for seed in range(3):
        res, coded, rep = opt.optimize_desirability_report({"Y": fit}, goals, np.zeros(3), np.array([1, 1, .5]),
                                                           seed=seed)
        assert rep.feasible and 24.0 <= fit.predict(coded[:1])[0] <= 24.001
        assert abs(coded[0].sum() - 1) < 1e-6 and coded[0, 2] <= 0.5 + 1e-9


# --------------------------------------------------------------------------- #
# Priority 3: back-transformation (median vs mean)
# --------------------------------------------------------------------------- #
def _log_design():
    """2^2 + 4 center points, replicated 3 times (n = 24); lognormal truth ln y = 1 + 0.5 A - 0.3 B + e."""
    base = np.vstack([ds.two_level_full(2), np.zeros((4, 2))])
    Xc = np.vstack([base] * 3)
    factors = [ds.Factor("A", 0, 1), ds.Factor("B", 0, 1)]
    return Xc, factors, 1 + 0.5 * Xc[:, 0] - 0.3 * Xc[:, 1]


def test_back_transform_matches_statsmodels_on_log_scale():
    import statsmodels.api as sm
    Xc, factors, mu = _log_design()
    rng = np.random.default_rng(1)
    y = np.exp(mu + rng.normal(0, 0.4, len(mu)))
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y", transform="ln(y)")
    X = sm.add_constant(Xc)
    ref = sm.OLS(np.log(y), X).fit()
    x0 = np.array([[0.5, 0.5]])
    pr = ref.get_prediction(np.c_[1.0, x0]).summary_frame(alpha=0.05)
    tab = fit.prediction_table(x0)
    assert np.isclose(tab["Previsto"].iloc[0], np.exp(pr["mean"].iloc[0]), rtol=1e-10)
    assert np.isclose(tab["IC 95% inf"].iloc[0], np.exp(pr["mean_ci_lower"].iloc[0]), rtol=1e-10)
    assert np.isclose(tab["IP 95% sup"].iloc[0], np.exp(pr["obs_ci_upper"].iloc[0]), rtol=1e-10)
    m0 = pr["mean"].iloc[0]
    assert np.isclose(tab["Média (normal)"].iloc[0], np.exp(m0 + ref.scale / 2), rtol=1e-10)
    assert np.isclose(tab["Média (smearing)"].iloc[0], np.mean(np.exp(m0 + ref.resid)), rtol=1e-10)
    # log10: same model up to the factor ln 10
    f10 = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y", transform="log10(y)")
    assert np.isclose(f10.predict(x0)[0], tab["Previsto"].iloc[0], rtol=1e-10)
    assert np.isclose(f10.predict_mean(x0, "normal")[0], tab["Média (normal)"].iloc[0], rtol=1e-10)
    assert np.isclose(f10.predict_mean(x0, "smearing")[0], tab["Média (smearing)"].iloc[0], rtol=1e-10)
    # no transform: every estimate is the same
    f0 = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y")
    assert np.allclose(f0.predict_mean(x0, "smearing"), f0.predict(x0)) and "Média (normal)" not in f0.prediction_table(x0)
    # 1/y: the normal-theory mean does not exist -> NaN, not a substituted number
    finv = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y", transform="1/y")
    assert np.isnan(finv.predict_mean(x0, "normal")).all()


def test_lognormal_simulation_median_mean_and_coverage():
    Xc, factors, mu = _log_design()
    sigma, nsim = 0.4, 1500
    x0 = np.array([[0.5, 0.5]])
    mu0 = 1 + 0.5 * 0.5 - 0.3 * 0.5
    true_median, true_mean = np.exp(mu0), np.exp(mu0 + sigma ** 2 / 2)
    rng = np.random.default_rng(2024)
    terms = candidate_terms(factors, "linear")
    med, smear, norm, below, ci_hit, pi_hit = [], [], [], 0, 0, 0
    for _ in range(nsim):
        y = np.exp(mu + rng.normal(0, sigma, len(mu)))
        fit = an.fit_model(Xc, y, terms, factors, "Y", transform="ln(y)")
        tab = fit.prediction_table(x0).iloc[0]
        med.append(tab["Previsto"])
        smear.append(tab["Média (smearing)"])
        norm.append(tab["Média (normal)"])
        below += tab["Previsto"] < true_median
        ci_hit += tab["IC 95% inf"] <= true_median <= tab["IC 95% sup"]
        y_new = np.exp(mu0 + rng.normal(0, sigma))
        pi_hit += tab["IP 95% inf"] <= y_new <= tab["IP 95% sup"]
    se_p = np.sqrt(0.25 / nsim)
    X = np.c_[np.ones(len(Xc)), Xc]
    var_fit = sigma ** 2 * (np.r_[1, x0[0]] @ np.linalg.inv(X.T @ X) @ np.r_[1, x0[0]])
    print(f"     lognormal: true median {true_median:.4f}, true mean {true_mean:.4f}; mean of estimates: direct "
          f"{np.mean(med):.4f}, smearing {np.mean(smear):.4f}, normal {np.mean(norm):.4f}; "
          f"P(direct < median) {below / nsim:.3f}; CI coverage {ci_hit / nsim:.3f}; PI coverage {pi_hit / nsim:.3f}")
    # exp(x'b) is median-unbiased for the median; its mean is median * exp(var_fit / 2) (lognormal theory)
    assert abs(below / nsim - 0.5) < 3 * se_p, below / nsim
    assert abs(np.mean(med) / (true_median * np.exp(var_fit / 2)) - 1) < 0.01
    # the median estimate is NOT an estimate of the mean: ratio ~ exp(-sigma^2/2) = 0.923
    assert np.mean(med) / true_mean < 0.94
    # both mean estimators are close to the true mean (bias of order var_fit / 2 ~ 0.3 %)
    for est in (smear, norm):
        assert abs(np.mean(est) / true_mean - 1) < 0.015, np.mean(est) / true_mean
    # CI covers the median and PI covers a new observation at the nominal 95 %
    se95 = np.sqrt(0.95 * 0.05 / nsim)
    assert abs(ci_hit / nsim - 0.95) < 3.5 * se95, ci_hit / nsim
    assert abs(pi_hit / nsim - 0.95) < 3.5 * se95, pi_hit / nsim


def test_sqrt_transform_mean_simulation():
    # sqrt(y) = z ~ N(m, s^2) => E[y] = m^2 + s^2 exactly; median = m^2.
    Xc, factors, _ = _log_design()
    m = 5 + 0.8 * Xc[:, 0]
    s, nsim = 0.6, 800
    rng = np.random.default_rng(7)
    x0 = np.array([[1.0, 0.0]])
    est = {"Previsto": [], "Média (smearing)": [], "Média (normal)": []}
    for _ in range(nsim):
        y = (m + rng.normal(0, s, len(m))) ** 2
        tab = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y",
                           transform="raiz(y)").prediction_table(x0).iloc[0]
        for k in est:
            est[k].append(tab[k])
    true_mean, true_median = 5.8 ** 2 + s ** 2, 5.8 ** 2
    print(f"     sqrt: true median {true_median:.4f}, true mean {true_mean:.4f}; median of direct "
          f"{np.median(est['Previsto']):.4f}; mean of smearing {np.mean(est['Média (smearing)']):.4f}, normal "
          f"{np.mean(est['Média (normal)']):.4f}")
    assert abs(np.mean(est["Média (normal)"]) / true_mean - 1) < 0.01
    assert abs(np.mean(est["Média (smearing)"]) / true_mean - 1) < 0.01
    assert abs(np.median(est["Previsto"]) / true_median - 1) < 0.01


def test_optimization_estimand_option():
    # One factor, ln y = 1 + 0.5 A + e. Target T on the median vs on the mean (normal): analytical solutions.
    Xc = np.repeat(np.array([[-1.0], [0.0], [1.0]]), 4, axis=0)
    factors = [ds.Factor("A", 0, 1)]
    e = np.tile([0.3, -0.3, 0.1, -0.1], 3)
    y = np.exp(1 + 0.5 * Xc[:, 0] + e)
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y", transform="ln(y)")
    b0, b1 = fit.beta[:2]
    target = 3.0
    goals = {"Y": opt.Goal("target", 2.0, 4.0, target)}
    _, c_med, r_med = opt.optimize_desirability_report({"Y": fit}, goals, -np.ones(1), np.ones(1), seed=0)
    _, c_mean, r_mean = opt.optimize_desirability_report({"Y": fit}, goals, -np.ones(1), np.ones(1), seed=0,
                                                         estimand="normal")
    assert np.isclose(c_med[0, 0], (np.log(target) - b0) / b1, atol=1e-5)
    assert np.isclose(c_mean[0, 0], (np.log(target) - b0 - fit.mse / 2) / b1, atol=1e-5)
    assert r_mean.parameters["estimand"] == "normal" and r_med.parameters["estimand"] == "median"


# --------------------------------------------------------------------------- #
# Priority 4: power of quadratic terms and joint tests
# --------------------------------------------------------------------------- #
def _ccd(reps):
    fact, axial, _ = ds.central_composite(2, "CCC")
    one = np.vstack([fact, axial, np.zeros((3, 2))])
    return np.vstack([one] * reps)


def test_power_formulas_se_and_df_match_statsmodels():
    import statsmodels.api as sm
    from doe import evaluate as ev
    from doe.model import model_matrix
    factors = [ds.Factor("A", 0, 1), ds.Factor("B", 0, 1)]
    Xc = _ccd(1)
    X = model_matrix(Xc, candidate_terms(factors, "quadratic"), factors)[0]
    ref = sm.OLS(np.zeros(len(Xc)) + np.arange(len(Xc)), X).fit()
    e = ev.evaluate_design(Xc, factors, "quadratic", snr=2.0)
    assert e["df_res"] == ref.df_resid == len(Xc) - 6
    assert np.allclose(e["table"]["Erro padrão (σ)"], np.sqrt(np.diag(ref.normalized_cov_params))[1:])
    names = list(e["table"]["Termo"])
    beta = dict(zip(names, e["table"]["Coeficiente assumido (σ)"]))
    assert beta["A: A"] == 1.0 and beta["AB"] == 1.0 and beta["A²"] == 2.0  # range convention, snr = 2
    eh = ev.evaluate_design(Xc, factors, "quadratic", snr=2.0, convention="half")
    assert np.allclose(eh["table"]["Coeficiente assumido (σ)"], 1.0)
    # linear and interaction rows are unchanged by the convention; A^2 power increases
    pr, ph = e["table"]["Poder (%)"].to_numpy(), eh["table"]["Poder (%)"].to_numpy()
    assert np.allclose(pr[:3], ph[:3]) and (pr[3:] > ph[3:]).all()
    # 1-df F with lambda = delta^2 gives the same power as the two-sided noncentral t
    se = e["table"]["Erro padrão (σ)"].to_numpy()
    for b, s in zip([1.0, 2.0], se[[0, 3]]):
        assert np.isclose(ev.t_power(b, s, e["df_res"], 0.05), ev.f_power((b / s) ** 2, 1, e["df_res"], 0.05),
                          atol=1e-6)


def _simulate_rejections(X, col, beta_true, nsim, rng, extra=None):
    import statsmodels.api as sm
    hits = 0
    for _ in range(nsim):
        y = X[:, col] * beta_true + rng.normal(0, 1, len(X)) if extra is None else extra + rng.normal(0, 1, len(X))
        r = sm.OLS(y, X).fit()
        hits += r.pvalues[col] < 0.05
    return hits / nsim


def test_quadratic_power_matches_simulation_for_replicates():
    from doe import evaluate as ev
    from doe.model import model_matrix
    factors = [ds.Factor("A", 0, 1), ds.Factor("B", 0, 1)]
    rng = np.random.default_rng(99)
    nsim, snr = 2000, 1.5
    for reps in (1, 2):
        Xc = _ccd(reps)
        X = model_matrix(Xc, candidate_terms(factors, "quadratic"), factors)[0]
        col = 4  # columns: 1, A, B, AB, A^2, B^2
        for conv, beta_true in (("range", snr), ("half", snr / 2)):
            e = ev.evaluate_design(Xc, factors, "quadratic", snr=snr, convention=conv)
            p_calc = e["table"].set_index("Termo").loc["A²", "Poder (%)"] / 100
            p_sim = _simulate_rejections(X, col, beta_true, nsim, rng)
            se = np.sqrt(p_calc * (1 - p_calc) / nsim)
            print(f"     A² power, {reps} replicate(s), {conv}: calculated {p_calc:.3f}, simulated {p_sim:.3f}")
            assert abs(p_sim - p_calc) < 3.5 * se + 1e-3, (reps, conv, p_calc, p_sim)


def test_joint_categorical_power_matches_simulation():
    import statsmodels.api as sm
    from doe import evaluate as ev
    from doe.model import model_matrix
    factors = [ds.Factor("K", kind=ds.CATEGORICAL, levels=["a", "b", "c"]), ds.Factor("A", 0, 1)]
    Xc = np.array([[k, a] for k in range(3) for a in (-1.0, 1.0)] * 2 + [[0, -1.0], [0, 1.0]], float)  # unbalanced
    e = ev.evaluate_design(Xc, factors, "linear", snr=2.0)
    row = e["joint"].iloc[0]
    assert row["GL"] == 2
    X = model_matrix(Xc, candidate_terms(factors, "linear"), factors)[0]
    lv = Xc[:, 0].astype(int)
    rng = np.random.default_rng(5)
    # least favourable pair reported by the app; verify it is the minimum by simulating its configuration
    pair = [factors[0].levels.index(s.strip()) for s in row["Configuração"].split("=")[0].split("−")]
    tau = np.zeros(3)
    tau[pair[0]], tau[pair[1]] = 1.0, -1.0
    nsim, hits = 3000, 0
    R = np.zeros((2, X.shape[1]))
    R[0, 1], R[1, 2] = 1, 1
    for _ in range(nsim):
        y = tau[lv] + rng.normal(0, 1, len(lv))
        hits += float(sm.OLS(y, X).fit().f_test(R).pvalue) < 0.05
    p_calc = row["Poder F conjunto (%)"] / 100
    se = np.sqrt(p_calc * (1 - p_calc) / nsim)
    print(f"     joint F power (3 levels, unbalanced): calculated {p_calc:.3f}, simulated {hits / nsim:.3f}")
    assert abs(hits / nsim - p_calc) < 3.5 * se, (p_calc, hits / nsim)


# --------------------------------------------------------------------------- #
# Priority 5: numerical robustness
# --------------------------------------------------------------------------- #
F2 = [ds.Factor("A", 0, 1), ds.Factor("B", 0, 1)]
X9 = np.vstack([ds.two_level_full(2), np.zeros((5, 2))])


def _fit_strict(Xc, y, order="2fi", factors=F2, **kw):
    """Fits while turning RuntimeWarnings (silent inf/NaN from divisions) into errors."""
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        return an.fit_model(Xc, y, candidate_terms(factors, order), factors, "Y", **kw)


def test_constant_response_is_explicitly_undefined():
    fit = _fit_strict(X9, np.full(9, 5.0))
    assert any("constante" in w or "Constant" in w for w in fit.warnings)
    assert fit.anova["F"].isna().all() and fit.anova["p-valor"].isna().all()
    assert fit.coef_table["t"].isna().all() and fit.coef_table["p-valor"].isna().all()
    assert np.isnan(fit.stats["R²"])
    assert fit.intervals(np.zeros((1, 2)))[["IC 95% inf", "IP 95% sup"]].isna().all(axis=None)
    assert fit.residual_table()["Resíduo studentizado"].isna().all()
    assert np.isclose(fit.predict(np.zeros((1, 2)))[0], 5.0)


def test_exact_fit_does_not_report_infinite_t_or_zero_p():
    Fs = [ds.Factor("A", 1e-6, 2e-6), ds.Factor("B", 1e6, 3e6)]
    fit = _fit_strict(X9, 1 + X9[:, 0] + X9[:, 1], "linear", Fs)
    assert any("Ajuste exato" in w or "Exact fit" in w for w in fit.warnings)
    assert fit.coef_table["p-valor"].isna().all() and not np.isinf(fit.coef_table["t"]).any()
    assert np.allclose(fit.beta, [1, 1, 1])
    real = np.array([[1.75e-6, 2.5e6]])  # coded (0.5, 0.5) -> y = 2
    assert np.isclose(fit.predict(ds.real_to_coded(real, Fs))[0], 2.0)
    assert fit.stats["R²"] == 1.0


def test_missing_and_infinite_responses_are_reported_and_excluded():
    import statsmodels.api as sm
    rng = np.random.default_rng(3)
    y = 5 + 2 * X9[:, 0] - X9[:, 1] + rng.normal(0, 0.3, 9)
    y_bad = y.copy()
    y_bad[0], y_bad[4] = np.nan, np.inf
    fit = _fit_strict(X9, y_bad, "linear")
    assert fit.stats["Corridas usadas"] == 7
    assert any("sem resposta" in w or "without a response" in w for w in fit.warnings)
    assert any("infinita" in w or "infinite" in w for w in fit.warnings)
    keep = np.isfinite(y_bad)
    ref = sm.OLS(y[keep], sm.add_constant(X9[keep])).fit()
    assert np.allclose(fit.beta, ref.params) and np.allclose(fit.coef_table["p-valor"].iloc[1:], ref.pvalues[1:])
    try:
        an.fit_model(X9, np.full(9, np.nan), candidate_terms(F2, "linear"), F2, "Y")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "válid" in str(exc) or "valid" in str(exc)


def test_near_collinear_term_is_declared_not_estimable():
    Xnear = np.c_[X9[:, 0], X9[:, 0] + 1e-9 * np.arange(9)]
    fit = _fit_strict(Xnear, np.arange(9.0), "linear")
    assert [an.term_label(t) for t in fit.aliased] == ["B"]
    assert any("não estimáveis" in w or "cannot be estimated" in w for w in fit.warnings)
    # moderately correlated but identifiable factors are kept (rank criterion only removes numerical aliasing)
    Xmod = np.c_[X9[:, 0], 0.9 * X9[:, 0] + 0.1 * np.r_[1, -1, -1, 1, 0, 0, 0, 0, 0]]
    fit2 = _fit_strict(Xmod, np.arange(9.0) + np.r_[0, 1, 0, 1, 0, 1, 0, 1, 0], "linear")
    assert not fit2.aliased and fit2.coef_table["VIF"].iloc[1] > 10
    assert any("VIF" in w for w in fit2.warnings)


def test_saturated_and_too_few_runs_have_no_tests():
    fit = _fit_strict(X9[:3], np.arange(3.0))
    assert fit.df_resid == 0 and fit.anova["p-valor"].isna().all()
    assert any("saturado" in w or "Saturated" in w for w in fit.warnings)
    assert any("não estimáveis" in w or "cannot be estimated" in w for w in fit.warnings)


def test_breusch_pagan_matches_statsmodels_and_detects_heteroscedasticity():
    import statsmodels.api as sm
    from statsmodels.stats.diagnostic import het_breuschpagan
    Xh = np.vstack([ds.two_level_full(2)] * 6)
    rng = np.random.default_rng(0)
    yh = 10 + 3 * Xh[:, 0] + rng.normal(0, 1, len(Xh)) * (1 + 4 * (Xh[:, 0] > 0))
    fit = _fit_strict(Xh, yh, "linear")
    X = sm.add_constant(Xh)
    lm, lm_p, _, _ = het_breuschpagan(sm.OLS(yh, X).fit().resid, X, robust=True)
    assert np.isclose(fit.stats["Breusch-Pagan (p)"], lm_p, rtol=1e-8), (fit.stats["Breusch-Pagan (p)"], lm_p)
    terms = candidate_terms(F2, "linear")
    # detection rate when the SD is 5x larger at A = +1, and size under homoscedastic errors (nominal 5 %)
    det = rej = warned = 0
    for _ in range(400):
        f1 = an.fit_model(Xh, 10 + 3 * Xh[:, 0] + rng.normal(0, 1, len(Xh)) * (1 + 4 * (Xh[:, 0] > 0)), terms, F2,
                          "Y")
        det += f1.stats["Breusch-Pagan (p)"] < 0.05
        warned += (f1.stats["Breusch-Pagan (p)"] < 0.05) == any("Breusch-Pagan" in w for w in f1.warnings)
        f0 = an.fit_model(Xh, 10 + 3 * Xh[:, 0] + rng.normal(0, 1, len(Xh)), terms, F2, "Y")
        rej += f0.stats["Breusch-Pagan (p)"] < 0.05
    print(f"     Breusch-Pagan (n = 24): detection {det / 400:.3f}, size at 5 % {rej / 400:.3f}")
    assert warned == 400
    assert det / 400 > 0.5
    assert 0.01 <= rej / 400 <= 0.09


def test_infeasible_mixture_and_incompatible_constraints_raise_explicit_errors():
    from doe import optimal as od
    from doe.mixture import extreme_vertices
    assert len(extreme_vertices(np.array([0.5, 0.5, 0.5]), np.array([0.6, 0.6, 0.6]))) == 0
    for fn in (lambda: ds.mixture_factors(["x1", "x2", "x3"], [0.5, 0.5, 0.5], [0.6, 0.6, 0.6], 1.0),
               lambda: od.build_d_optimal(F2, ["Y"], order="linear", constraints=["A + B >= 5"], seed=0)):
        try:
            fn()
            raise AssertionError("expected ValueError")
        except ValueError as exc:
            assert str(exc)
    try:
        an.fit_model(X9, np.r_[0.0, np.arange(1, 9.0)], candidate_terms(F2, "linear"), F2, "Y", transform="ln(y)")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "ln" in str(exc)


if __name__ == "__main__":
    selected = sys.argv[1:]
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and (not selected or any(s in name for s in selected)):
            t0 = time.time()
            try:
                fn()
                print(f"ok   {name} ({time.time() - t0:.1f} s)")
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name} ({time.time() - t0:.1f} s): {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
