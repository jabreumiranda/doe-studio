"""End-to-end flow for factorial, response-surface and mixture experiments:
design -> Excel export -> re-import with a missing response -> fit -> independent reference (statsmodels) ->
optimization (checked against a dense grid) -> export -> reopen and compare.

Run with:  .venv\\Scripts\\python.exe tests\\test_integration.py      (needs statsmodels)
"""
import io
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import statsmodels.api as sm  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import mixture as mx  # noqa: E402
from doe import optimize as opt  # noqa: E402
from doe.excel_io import read_upload, to_excel, workbook  # noqa: E402
from doe.i18n import set_lang  # noqa: E402
from doe.model import candidate_terms, is_linear_mixture_term  # noqa: E402

TOL = dict(rtol=1e-7, atol=1e-9)


def _file(data: bytes, name="dados.xlsx"):
    b = io.BytesIO(data)
    b.name = name
    return b


def _roundtrip(df, factors, responses, info=None):
    """Export to the app's workbook and read it back exactly as the upload button does."""
    return read_upload(_file(workbook(df, factors, responses, info)))


def _same_factors(a, b):
    assert [(f.name, f.kind, f.unit, f.levels) for f in a] == [(f.name, f.kind, f.unit, f.levels) for f in b]
    for f, g in zip(a, b):
        if not f.is_categorical:
            assert np.isclose(f.low, g.low) and np.isclose(f.high, g.high), (f, g)


def _same_frame(a: pd.DataFrame, b: pd.DataFrame, cols):
    for c in cols:
        x, y = a[c], b[c]
        if pd.api.types.is_numeric_dtype(x):
            assert np.allclose(x.to_numpy(float), y.to_numpy(float), equal_nan=True), c
        else:
            assert list(x.astype(str)) == list(y.astype(str)), c


def _sm_name(name: str) -> str:
    """statsmodels/patsy column name -> app label (A:B -> AB, I(A ** 2) -> A², C(K, Sum)[S.lv] -> C[lv]).
    The categorical column is called K in the data frames because patsy reserves the name C."""
    name = re.sub(r"C\(K, Sum\(omit=0\)\)\[S\.(\w+)\]", r"C[\1]", name)
    name = re.sub(r"C\(K, Sum\(omit=0\)\)", "C", name)  # term rows of anova_lm
    name = re.sub(r"I\((\w) \*\* 2\)", r"\1²", name)
    return "Intercepto" if name == "Intercept" else name.replace(":", "")


def _labels(fit):
    return [c.label for c in fit.columns]


def _compare_with_statsmodels(fit, frame, formula, new_points: pd.DataFrame, Xnew):
    ref = smf.ols(formula, frame).fit()
    sm_coef = {_sm_name(k): v for k, v in ref.params.items()}
    ours = dict(zip(_labels(fit), fit.beta))
    assert set(sm_coef) == set(ours), (sorted(sm_coef), sorted(ours))
    for k in ours:
        assert np.isclose(ours[k], sm_coef[k], **TOL), (k, ours[k], sm_coef[k])
    rows = fit.anova.set_index("Fonte")
    assert np.isclose(rows.loc["Resíduo", "SQ"], ref.ssr, **TOL) and rows.loc["Resíduo", "GL"] == ref.df_resid
    t3 = sm.stats.anova_lm(ref, typ=3)
    t3.index = [_sm_name(i) for i in t3.index]
    for t in fit.terms:
        if is_linear_mixture_term(t, fit.factors):
            continue  # Scheffé linear terms are tested jointly ("Mistura linear"), not one by one
        lab = an.term_label(t)
        key = next(i for i in t3.index if i.split("[")[0] == lab or i == lab)
        disp = an.term_display(t, fit.factors)
        assert np.isclose(rows.loc[disp, "F"], t3.loc[key, "F"], **TOL), (lab, rows.loc[disp, "F"], t3.loc[key, "F"])
    pred = ref.get_prediction(new_points).summary_frame(alpha=0.05)
    mine = fit.intervals(Xnew)
    for a, b in (("Previsto", "mean"), ("IC 95% inf", "mean_ci_lower"), ("IC 95% sup", "mean_ci_upper"),
                 ("IP 95% inf", "obs_ci_lower"), ("IP 95% sup", "obs_ci_upper")):
        assert np.allclose(mine[a], pred[b], **TOL), a
    return ref


def _optimize_and_check(fits, goals, lower, upper, grid, cat_levels=None):
    res, coded, rep = opt.optimize_desirability_report(fits, goals, lower, upper, seed=0, cat_levels=cat_levels)
    D_grid = opt.overall_desirability(fits, goals, grid)[0]
    assert rep.feasible and rep.global_categorical_guarantee
    assert res["Desejabilidade"].iloc[0] >= D_grid.max() - 1e-6, (res["Desejabilidade"].iloc[0], D_grid.max())
    return res, coded, rep, float(D_grid.max())


def _export_and_reopen_optimization(res):
    from doe.i18n import get_lang, set_lang
    # to_excel translates sheet/column labels; pin Portuguese so the round-trip matches `res`.
    prev = get_lang()
    set_lang("pt")
    try:
        raw = to_excel({"Otimização": res})
        back = pd.read_excel(_file(raw), sheet_name="Otimização")
        assert list(back.columns) == list(res.columns)
        _same_frame(res, back, [c for c in res.columns if c != "Viável?"])
        assert list(back["Viável?"].astype(bool)) == list(res["Viável?"])
    finally:
        set_lang(prev)


def _fill(df, values, missing_row):
    out = df.copy()
    out["Y"] = values
    out.loc[out.index[missing_row], "Y"] = np.nan
    return out


def _report(name, rep, d_opt, d_grid, ref):
    print(f"     {name}: n = {int(ref.nobs)}, residual df = {int(ref.df_resid)}, D optimizer = {d_opt:.6f}, "
          f"D grid max = {d_grid:.6f}, categorical search = {rep.categorical_search}")


def test_factorial_flow():
    f = [ds.Factor("T", 100, 200, "°C"), ds.Factor("P", 1, 5, "bar"),
         ds.Factor("Cat", kind=ds.CATEGORICAL, levels=["X", "Y"])]
    df, info = ds.build_design("full2", f, ["Y"], center_points=2, seed=1)
    df1, f1, r1, _ = _roundtrip(df, f, ["Y"], info)
    _same_factors(f, f1)
    assert r1 == ["Y"] and len(df1) == len(df)
    rng = np.random.default_rng(10)
    T, P, K = df1["T"].to_numpy(float), df1["P"].to_numpy(float), (df1["Cat"] == "Y").to_numpy(float)
    y = 50 + 0.1 * (T - 150) + 2 * (P - 3) + 1.5 * K + 0.02 * (T - 150) * (P - 3) + rng.normal(0, 0.5, len(T))
    data = _fill(df1, y, 3)
    df2, f2, r2, _ = _roundtrip(data, f1, r1, info)
    _same_frame(data, df2, list(data.columns))
    Xc = an.coded_data(df2, f2)
    fit = an.fit_model(Xc, df2["Y"].to_numpy(float), candidate_terms(f2, "2fi"), f2, "Y")
    assert fit.stats["Corridas usadas"] == len(df2) - 1
    keep = df2["Y"].notna().to_numpy()
    frame = pd.DataFrame({"A": Xc[keep, 0], "B": Xc[keep, 1], "K": np.where(Xc[keep, 2] == 1, "Y", "X"),
                          "y": df2["Y"].to_numpy(float)[keep]})
    new = np.array([[0.3, -0.7, 0], [-1, 1, 1], [0.5, 0.5, 1]])
    newf = pd.DataFrame({"A": new[:, 0], "B": new[:, 1], "K": np.where(new[:, 2] == 1, "Y", "X")})
    ref = _compare_with_statsmodels(fit, frame, "y ~ (A + B + C(K, Sum(omit=0)))**2", newf, new)
    goals = {"Y": opt.Goal("max", float(np.nanmin(y)), float(np.nanmax(y)) + 5)}
    g = np.linspace(-1, 1, 81)
    grid = np.array([[a, b, c] for a in g for b in g for c in (0, 1)])
    res, coded, rep, dg = _optimize_and_check({"Y": fit}, goals, np.r_[-1, -1, 0], np.r_[1, 1, 0], grid)
    _report("factorial", rep, res["Desejabilidade"].iloc[0], dg, ref)
    _export_and_reopen_optimization(res)
    refit = an.fit_model(an.coded_data(_roundtrip(df2, f2, r2)[0], f2), df2["Y"].to_numpy(float),
                         candidate_terms(f2, "2fi"), f2, "Y")
    assert np.allclose(refit.beta, fit.beta, **TOL)


def test_response_surface_flow():
    f = [ds.Factor("Tempo", 30, 90, "min"), ds.Factor("Temp", 140, 180, "°C")]
    df, info = ds.build_design("ccd", f, ["Y"], center_points=5, seed=2)
    df1, f1, r1, _ = _roundtrip(df, f, ["Y"], info)
    _same_factors(f, f1)
    Xc0 = an.coded_data(df1, f1)
    rng = np.random.default_rng(20)
    a, b = Xc0[:, 0], Xc0[:, 1]
    y = 80 + 3 * a + 2 * b - 4 * a ** 2 - 3 * b ** 2 + 1.5 * a * b + rng.normal(0, 0.4, len(a))
    data = _fill(df1, y, 0)
    df2, f2, r2, _ = _roundtrip(data, f1, r1, info)
    _same_frame(data, df2, list(data.columns))
    Xc = an.coded_data(df2, f2)
    fit = an.fit_model(Xc, df2["Y"].to_numpy(float), candidate_terms(f2, "quadratic"), f2, "Y")
    keep = df2["Y"].notna().to_numpy()
    frame = pd.DataFrame({"A": Xc[keep, 0], "B": Xc[keep, 1], "y": df2["Y"].to_numpy(float)[keep]})
    new = np.array([[0.0, 0.0], [0.4, 0.3], [-1.2, 0.9]])
    ref = _compare_with_statsmodels(fit, frame, "y ~ A + B + A:B + I(A**2) + I(B**2)",
                                    pd.DataFrame({"A": new[:, 0], "B": new[:, 1]}), new)
    # analytical stationary point of the fitted surface (maximum, inside the cube)
    c = dict(zip(_labels(fit), fit.beta))
    H = np.array([[2 * c["A²"], c["AB"]], [c["AB"], 2 * c["B²"]]])
    xs = np.linalg.solve(H, -np.array([c["A"], c["B"]]))
    assert np.all(np.linalg.eigvalsh(H) < 0) and np.all(np.abs(xs) < 1)
    ymax = float(fit.predict(xs[None, :])[0])
    goals = {"Y": opt.Goal("max", 60.0, ymax + 10)}  # d < 1 everywhere: unique optimum = stationary point
    g = np.linspace(-1, 1, 201)
    grid = np.array([[u, v] for u in g for v in g])
    res, coded, rep, dg = _optimize_and_check({"Y": fit}, goals, -np.ones(2), np.ones(2), grid)
    assert np.allclose(coded[0], xs, atol=1e-4), (coded[0], xs)
    _report("response surface", rep, res["Desejabilidade"].iloc[0], dg, ref)
    print(f"     stationary point (coded) {xs.round(5)}, optimizer {coded[0].round(5)}")
    _export_and_reopen_optimization(res)


def test_mixture_flow():
    f = ds.mixture_factors(["A", "B", "C"], [0.1, 0.1, 0.0], [0.7, 0.6, 0.3], 1.0)
    df, info = mx.build_mixture_design("dopt", f, ["Y"], order="quadratic", n_lof=2, n_rep=3, seed=1)
    df1, f1, r1, _ = _roundtrip(df, f, ["Y"], info)
    _same_factors(f, f1)
    X = df1[["A", "B", "C"]].to_numpy(float)
    rng = np.random.default_rng(30)
    y = 10 * X[:, 0] + 14 * X[:, 1] + 8 * X[:, 2] + 12 * X[:, 0] * X[:, 1] - 6 * X[:, 1] * X[:, 2] \
        + rng.normal(0, 0.2, len(X))
    data = _fill(df1, y, 5)
    df2, f2, r2, _ = _roundtrip(data, f1, r1, info)
    _same_frame(data, df2, list(data.columns))
    Xc = an.coded_data(df2, f2)
    fit = an.fit_model(Xc, df2["Y"].to_numpy(float), candidate_terms(f2, "quadratic"), f2, "Y")
    keep = df2["Y"].notna().to_numpy()
    frame = pd.DataFrame({"A": Xc[keep, 0], "B": Xc[keep, 1], "C": Xc[keep, 2], "y": df2["Y"].to_numpy(float)[keep]})
    new = Xc[[0, 3, 7]] * 0.5 + Xc[[1, 4, 8]] * 0.5
    ref = _compare_with_statsmodels(fit, frame, "y ~ A + B + C + A:B + A:C + B:C - 1",
                                    pd.DataFrame(new, columns=["A", "B", "C"]), new)
    from doe.mixture import pseudo_upper
    lo, hi = np.zeros(3), np.asarray(pseudo_upper(f2), float)
    goals = {"Y": opt.Goal("max", 8.0, 20.0)}
    s = np.linspace(0, 1, 301)
    grid = np.array([[u, v, 1 - u - v] for u in s for v in s if u + v <= 1 + 1e-12])
    grid = grid[np.all(grid <= hi + 1e-12, axis=1)]
    res, coded, rep, dg = _optimize_and_check({"Y": fit}, goals, lo, hi, grid)
    assert abs(coded[0].sum() - 1) < 1e-6
    real = ds.coded_to_real(coded[:1], f2)[0]
    assert np.all(real >= np.array([0.1, 0.1, 0.0]) - 1e-9) and np.all(real <= np.array([0.7, 0.6, 0.3]) + 1e-9)
    _report("mixture", rep, res["Desejabilidade"].iloc[0], dg, ref)
    _export_and_reopen_optimization(res)


def test_english_export_reimport():
    set_lang("en")
    try:
        f = [ds.Factor("T", 100, 200, "°C"), ds.Factor("Cat", kind=ds.CATEGORICAL, levels=["X", "Y"])]
        df, info = ds.build_design("full2", f, ["Y"], center_points=1, seed=3)
        df = _fill(df, np.arange(len(df), dtype=float), 2)
        raw = pd.ExcelFile(_file(workbook(df, f, ["Y"], info)))
        assert "Design" in raw.sheet_names and "Planejamento" not in raw.sheet_names
        df2, f2, r2, _ = read_upload(_file(workbook(df, f, ["Y"], info)))
    finally:
        set_lang("pt")
    _same_factors(f, f2)
    assert r2 == ["Y"]
    _same_frame(df, df2, list(df.columns))


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            t0 = time.time()
            try:
                fn()
                print(f"ok   {name} ({time.time() - t0:.1f} s)")
            except Exception as exc:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                failed += 1
                print(f"FAIL {name} ({time.time() - t0:.1f} s): {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
