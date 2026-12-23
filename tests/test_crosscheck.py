"""Independent cross-check of the statistics against statsmodels / SciPy.

statsmodels builds its own design matrices from formulas (patsy), so these tests do not reuse any DoE Studio
code for the reference values. Every number shown in the ANOVA, coefficient, residual and prediction tables
is compared, plus power (Monte Carlo), VIF, Box-Cox and Lenth's method.

Run with:  .venv\\Scripts\\python.exe tests\\test_crosscheck.py      (needs statsmodels)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.outliers_influence import variance_inflation_factor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import evaluate as ev  # noqa: E402
from doe import optimal as od  # noqa: E402
from doe.model import candidate_terms, model_matrix  # noqa: E402

TOL = dict(rtol=1e-7, atol=1e-9)
L = [f"x{i}" for i in range(1, 9)]  # not "C": it would hide patsy's C() function


def sm_name(t) -> str:
    """statsmodels/patsy name of a polynomial term given as exponents per factor."""
    parts = [L[i] if e == 1 else f"I({L[i]} ** 2)" for i, e in enumerate(t) if e]
    return ":".join(parts)


def frame(Xc, y, extra=None) -> pd.DataFrame:
    d = pd.DataFrame(Xc, columns=L[: Xc.shape[1]])
    d["y"] = y
    return d.assign(**(extra or {}))


def cell_means_ssr(d: pd.DataFrame, cols) -> tuple[float, int]:
    cell = d[cols].round(6).astype(str).agg("|".join, axis=1)
    r = smf.ols("y ~ C(cell)", d.assign(cell=cell)).fit()
    return r.ssr, int(r.df_resid)


def term_rows(fit) -> dict:
    a = fit.anova
    start = int((a["Fonte"] == "Blocos").any()) + 1
    return {t: a.iloc[start + i] for i, t in enumerate(fit.terms)}


# --------------------------------------------------------------------------- #
def _bbd():
    rng = np.random.default_rng(7)
    Xc = np.vstack([ds.box_behnken(3), np.zeros((3, 3))])
    a, b, c = Xc.T
    y = 50 + 5 * a - 3 * b + 2 * c + 4 * a * b - 6 * a ** 2 - 2 * b ** 2 + rng.normal(0, 1.0, len(Xc))
    factors = [ds.Factor(n, 0, 10) for n in ("X1", "X2", "X3")]
    fit = an.fit_model(Xc, y, candidate_terms(factors, "quadratic"), factors, "Y")
    d = frame(Xc, y)
    ref = smf.ols("y ~ " + " + ".join(sm_name(t) for t in fit.terms), d).fit()
    return fit, ref, d


def test_response_surface_matches_statsmodels():
    fit, ref, d = _bbd()
    names = ["Intercept"] + [sm_name(t) for t in fit.terms]
    ct = fit.coef_table
    assert np.allclose(fit.beta, ref.params[names], **TOL)
    assert np.allclose(ct["Erro padrão"], ref.bse[names], **TOL)
    assert np.allclose(ct["t"].iloc[1:], ref.tvalues[names[1:]], **TOL)
    assert np.allclose(ct["p-valor"].iloc[1:], ref.pvalues[names[1:]], **TOL)
    ci = ref.conf_int(0.05).loc[names]
    assert np.allclose(ct["IC 95% inf"], ci[0], **TOL) and np.allclose(ct["IC 95% sup"], ci[1], **TOL)

    rows = fit.anova.set_index("Fonte")
    assert np.isclose(rows.loc["Modelo", "F"], ref.fvalue) and np.isclose(rows.loc["Modelo", "p-valor"], ref.f_pvalue)
    assert np.isclose(rows.loc["Resíduo", "SQ"], ref.ssr) and rows.loc["Resíduo", "GL"] == ref.df_resid
    assert np.isclose(rows.loc["Total (corrigido)", "SQ"], ref.centered_tss)
    t3 = sm.stats.anova_lm(ref, typ=3)
    for t, row in term_rows(fit).items():
        r = t3.loc[sm_name(t)]
        assert np.isclose(row["SQ"], r["sum_sq"]) and np.isclose(row["F"], r["F"]), t
        assert np.isclose(row["p-valor"], r["PR(>F)"], **TOL), t

    st = fit.stats
    infl = ref.get_influence()
    assert np.isclose(st["R²"], ref.rsquared) and np.isclose(st["R² ajustado"], ref.rsquared_adj)
    press = float(np.sum(infl.resid_press ** 2))
    assert np.isclose(st["PRESS"], press) and np.isclose(st["R² predito"], 1 - press / ref.centered_tss)
    assert np.isclose(st["Desvio padrão"], np.sqrt(ref.mse_resid))

    # Lack of fit = comparison with the cell-means (pure error) model.
    ss_pe, df_pe = cell_means_ssr(d, L[:3])
    df_lof = int(ref.df_resid) - df_pe
    F_lof = ((ref.ssr - ss_pe) / df_lof) / (ss_pe / df_pe)
    assert np.isclose(rows.loc["  Erro puro", "SQ"], ss_pe) and rows.loc["  Erro puro", "GL"] == df_pe
    assert np.isclose(rows.loc["  Falta de ajuste", "F"], F_lof)
    assert np.isclose(rows.loc["  Falta de ajuste", "p-valor"], stats.f.sf(F_lof, df_lof, df_pe))

    res = fit.residual_table()
    assert np.allclose(res["Alavancagem"], infl.hat_matrix_diag, **TOL)
    assert np.allclose(res["Resíduo studentizado"], infl.resid_studentized_internal, **TOL)
    assert np.allclose(res["Distância de Cook"], infl.cooks_distance[0], **TOL)
    assert np.allclose(res["Previsto"], ref.fittedvalues, **TOL)

    rng = np.random.default_rng(0)
    new = rng.uniform(-1, 1, (6, 3))
    ours = fit.intervals(new, 0.95)
    theirs = ref.get_prediction(frame(new, np.zeros(6))).summary_frame(alpha=0.05)
    assert np.allclose(ours["Previsto"], theirs["mean"], **TOL)
    assert np.allclose(ours["IC 95% inf"], theirs["mean_ci_lower"], **TOL)
    assert np.allclose(ours["IC 95% sup"], theirs["mean_ci_upper"], **TOL)
    assert np.allclose(ours["IP 95% inf"], theirs["obs_ci_lower"], **TOL)
    assert np.allclose(ours["IP 95% sup"], theirs["obs_ci_upper"], **TOL)


def test_categorical_factor_matches_statsmodels():
    rng = np.random.default_rng(11)
    grid = np.array([(a, c) for a in (-1.0, 0.0, 1.0) for c in (0.0, 1.0, 2.0)] * 2)
    shift = np.array([0.0, 3.0, -1.5])[grid[:, 1].astype(int)]
    y = 20 + 4 * grid[:, 0] + shift + 2 * grid[:, 0] * (grid[:, 1] == 2) + rng.normal(0, 0.7, len(grid))
    factors = [ds.Factor("T", 10, 30), ds.Factor("Cat", kind=ds.CATEGORICAL, levels=["X", "Y", "Z"])]
    fit = an.fit_model(grid, y, candidate_terms(factors, "2fi"), factors, "Y")
    d = pd.DataFrame({"x1": grid[:, 0], "cat": grid[:, 1].astype(int), "y": y})
    ref = smf.ols("y ~ x1 + C(cat, Sum(omit=0)) + x1:C(cat, Sum(omit=0))", d).fit()
    t3 = sm.stats.anova_lm(ref, typ=3)
    names = {(1, 0): "x1", (0, 1): "C(cat, Sum(omit=0))", (1, 1): "x1:C(cat, Sum(omit=0))"}
    for t, row in term_rows(fit).items():
        r = t3.loc[names[t]]
        assert row["GL"] == r["df"] and np.isclose(row["F"], r["F"]), t
        assert np.isclose(row["p-valor"], r["PR(>F)"], **TOL), t
    cat = "C(cat, Sum(omit=0))"
    order = ["Intercept", "x1", f"{cat}[S.1]", f"{cat}[S.2]", f"x1:{cat}[S.1]", f"x1:{cat}[S.2]"]
    assert np.allclose(fit.beta, ref.params[order], **TOL)
    assert np.allclose(fit.coef_table["Erro padrão"], ref.bse[order], **TOL)
    assert np.isclose(fit.stats["R²"], ref.rsquared) and np.isclose(fit.stats["R² ajustado"], ref.rsquared_adj)
    assert np.allclose(fit.predict(grid), ref.fittedvalues, **TOL)


def test_mixture_scheffe_matches_statsmodels():
    # Cornell / Montgomery yarn elongation data.
    pts = {(1, 0, 0): [11.0, 12.4], (0.5, 0.5, 0): [15.0, 14.8, 16.1], (0, 1, 0): [8.8, 10.0],
           (0, 0.5, 0.5): [10.0, 9.7, 11.8], (0, 0, 1): [16.8, 16.0], (0.5, 0, 0.5): [17.7, 16.4, 16.6]}
    Xc = np.array([p for p, ys in pts.items() for _ in ys], float)
    y = np.array([v for ys in pts.values() for v in ys])
    f = ds.mixture_factors(["PE", "PS", "PP"], [0, 0, 0], [1, 1, 1], 1.0)
    fit = an.fit_model(Xc, y, candidate_terms(f, "quadratic"), f, "E")
    d = frame(Xc, y)
    names = [sm_name(t) for t in fit.terms]
    ref = smf.ols("y ~ " + " + ".join(names) + " - 1", d).fit()
    assert np.allclose(fit.beta, ref.params[names], **TOL)
    assert np.allclose(fit.coef_table["Erro padrão"], ref.bse[names], **TOL)
    nonlin = [i for i, t in enumerate(fit.terms) if sum(t) > 1]
    assert np.allclose(fit.col_p[nonlin], ref.pvalues[[names[i] for i in nonlin]], **TOL)

    rows = fit.anova.set_index("Fonte")
    mean_only = smf.ols("y ~ 1", d).fit()
    cmp = sm.stats.anova_lm(mean_only, ref)
    assert np.isclose(rows.loc["Modelo", "F"], cmp["F"].iloc[1])
    assert np.isclose(rows.loc["Modelo", "p-valor"], cmp["Pr(>F)"].iloc[1], **TOL)
    assert np.isclose(rows.loc["Resíduo", "SQ"], ref.ssr)
    lin = ref.f_test("x1 = x3, x2 = x3")
    assert np.isclose(rows.loc["Mistura linear", "F"], float(np.squeeze(lin.fvalue)))
    r2 = 1 - ref.ssr / mean_only.ssr
    assert np.isclose(fit.stats["R²"], r2)
    assert np.isclose(fit.stats["R² ajustado"], 1 - (ref.ssr / ref.df_resid) / (mean_only.ssr / (len(y) - 1)))
    infl = ref.get_influence()
    assert np.isclose(fit.stats["PRESS"], float(np.sum(infl.resid_press ** 2)))
    assert np.allclose(fit.leverage, infl.hat_matrix_diag, **TOL)


def test_blocked_factorial_matches_statsmodels():
    rng = np.random.default_rng(5)
    base = ds.two_level_full(3)
    blk = np.where(base.prod(axis=1) > 0, 2, 1)
    Xc = np.vstack([base, np.zeros((4, 3))])
    blocks = np.concatenate([blk, [1, 1, 2, 2]])
    a, b, c = Xc.T
    y = 30 + 3 * a - 2 * b + 1.5 * a * c + np.where(blocks == 2, 2.0, -2.0) + rng.normal(0, 0.5, len(Xc))
    factors = [ds.Factor(n, 0, 1) for n in ("X1", "X2", "X3")]
    fit = an.fit_model(Xc, y, candidate_terms(factors, "2fi"), factors, "Y", blocks=blocks)
    d = frame(Xc, y, {"blk": blocks})
    names = [sm_name(t) for t in fit.terms]
    ref = smf.ols("y ~ C(blk, Sum(omit=0)) + " + " + ".join(names), d).fit()
    p = len(names) + 1
    assert np.allclose(fit.beta[1:p], ref.params[names], **TOL)
    assert np.allclose(fit.coef_table["p-valor"].iloc[1:p], ref.pvalues[names], **TOL)

    # Block coefficient inference (effect-coded) matches statsmodels Sum coding.
    blk_rows = fit.coef_table[fit.coef_table["Termo"].astype(str).str.startswith("Bloco ")]
    assert len(blk_rows) == 1
    sm_blk = [k for k in ref.params.index if k.startswith("C(blk")]
    assert len(sm_blk) == 1
    assert np.isclose(blk_rows["Coeficiente"].iloc[0], ref.params[sm_blk[0]])
    assert np.isclose(blk_rows["Erro padrão"].iloc[0], ref.bse[sm_blk[0]])
    assert np.isclose(blk_rows["t"].iloc[0], ref.tvalues[sm_blk[0]])
    assert np.isclose(blk_rows["p-valor"].iloc[0], ref.pvalues[sm_blk[0]])

    t1 = sm.stats.anova_lm(ref, typ=1)
    rows = fit.anova.set_index("Fonte")
    assert np.isclose(rows.loc["Blocos", "SQ"], t1["sum_sq"].iloc[0])
    assert np.isclose(rows.loc["Blocos", "F"], t1["F"].iloc[0])
    assert np.isclose(rows.loc["Blocos", "p-valor"], t1["PR(>F)"].iloc[0])
    assert np.isfinite(rows.loc["Blocos", "F"]) and rows.loc["Blocos", "p-valor"] < 0.05
    assert np.isclose(rows.loc["Modelo", "SQ"], t1["sum_sq"].iloc[1:-1].sum())
    assert np.isclose(rows.loc["Resíduo", "SQ"], ref.ssr)
    ss_pe, df_pe = cell_means_ssr(d, L[:3] + ["blk"])
    assert np.isclose(rows.loc["  Erro puro", "SQ"], ss_pe) and rows.loc["  Erro puro", "GL"] == df_pe


def test_power_matches_simulation():
    Xc = np.vstack([ds.two_level_full(3), np.zeros((4, 3))])
    factors = [ds.Factor(n, 0, 1) for n in ("X1", "X2", "X3")]
    e = ev.evaluate_design(Xc, factors, "linear", alpha=0.05, snr=2.0)
    power_a = e["table"]["Poder (%)"].iloc[0] / 100
    rng = np.random.default_rng(42)
    X = sm.add_constant(Xc)
    n_sim = 4000
    hits = sum(sm.OLS(Xc[:, 0] * 1.0 + rng.normal(0, 1, len(Xc)), X).fit().pvalues[1] < 0.05
               for _ in range(n_sim))
    assert abs(hits / n_sim - power_a) < 0.025, (hits / n_sim, power_a)


def test_vif_matches_statsmodels():
    f = [ds.Factor("T", 100, 200), ds.Factor("P", 1, 5)]
    df, _ = od.build_d_optimal(f, ["Y"], order="quadratic", n_lof=3, n_rep=2, constraints=["T + 20*P <= 260"],
                               seed=0)
    Xc = an.coded_data(df, f)
    X = model_matrix(Xc, candidate_terms(f, "quadratic"), f)[0]
    ref = [variance_inflation_factor(X, i) for i in range(1, X.shape[1])]
    e = ev.evaluate_design(Xc, f, "quadratic")
    assert np.allclose(e["table"]["VIF"], ref, rtol=1e-6)
    y = np.random.default_rng(1).normal(size=len(Xc))
    fit = an.fit_model(Xc, y, candidate_terms(f, "quadratic"), f, "Y")
    Xf = model_matrix(Xc, fit.terms, f)[0]
    ref_fit = [variance_inflation_factor(Xf, i) for i in range(1, Xf.shape[1])]
    assert np.allclose(fit.coef_table["VIF"].iloc[1:], ref_fit, rtol=1e-6)


def test_box_cox_matches_statsmodels():
    fit, _, d = _bbd()
    bc = an.box_cox(fit)
    rhs = " + ".join(sm_name(t) for t in fit.terms)
    gm = stats.gmean(d["y"])
    for lam, ln_sse in zip(bc["lambdas"][::10], bc["ln_sse"][::10]):
        z = gm * np.log(d["y"]) if lam == 0 else (d["y"] ** lam - 1) / (lam * gm ** (lam - 1))
        ref = smf.ols("z ~ " + rhs, d.assign(z=z)).fit()
        assert np.isclose(ln_sse, np.log(ref.ssr), rtol=1e-8), lam


def test_lenth_matches_hand_calculation():
    # Montgomery Example 6.2 (unreplicated 2^4): Lenth's pseudo standard error, computed by hand.
    y = np.array([45, 71, 48, 65, 68, 60, 80, 65, 43, 100, 45, 104, 75, 86, 70, 96], float)
    Xc = ds.two_level_full(4)
    factors = [ds.Factor(n, -1, 1) for n in ("Temp", "Pressao", "Conc", "Agit")]
    fit = an.fit_model(Xc, y, candidate_terms(factors, "full"), factors, "Taxa")
    effects = 2 * fit.beta[1:]
    assert np.allclose(sorted(np.abs(effects)), [0.125, 0.375, 1.125, 1.375, 1.625, 1.875, 2.375, 2.625, 3.125, 4.125,
                                                 9.875, 14.625, 16.625, 18.125, 21.625])
    # s0 = 1.5 * 2.625 = 3.9375; the 10 effects below 2.5 * s0 have median (1.625 + 1.875) / 2 = 1.75.
    s0 = 1.5 * np.median(np.abs(effects))
    pse = 1.5 * np.median(np.abs(effects)[np.abs(effects) < 2.5 * s0])
    assert np.isclose(s0, 3.9375) and np.isclose(pse, 2.625)
    t = effects / pse
    assert np.allclose(fit.coef_table["t"].iloc[1:], t)
    assert np.allclose(fit.coef_table["p-valor"].iloc[1:], 2 * stats.t.sf(np.abs(t), len(effects) / 3))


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
