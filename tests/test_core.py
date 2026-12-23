"""Validation against textbook examples (Montgomery, Design and Analysis of Experiments; Cornell,
Experiments with Mixtures).

Run with:  .venv\\Scripts\\python.exe tests\\test_core.py
"""
import itertools
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe import mixture as mx  # noqa: E402
from doe import optimal as od  # noqa: E402
from doe import optimize as opt  # noqa: E402
from doe.model import ModelPlan, block_matrix, candidate_terms, effect_coding, model_matrix, term_label  # noqa: E402


def test_design_sizes():
    f3 = [ds.Factor(n, 0, 10) for n in "XYZ"]
    f5 = [ds.Factor(n, 0, 10) for n in "VWXYZ"]
    assert ds.build_design("full2", f3, ["R"])[0].shape[0] == 8
    assert ds.build_design("bbd", f3, ["R"], center_points=3)[0].shape[0] == 15
    assert ds.build_design("ccd", f3, ["R"], center_points=6)[0].shape[0] == 20
    assert ds.build_design("frac", f5, ["R"], fraction_p=1)[0].shape[0] == 16
    assert ds.build_design("pb", f5, ["R"])[0].shape[0] == 8
    assert ds.build_design("fullgen", f3[:2], ["R"], levels=[3, 4])[0].shape[0] == 12
    assert abs(ds.ccd_alpha(3) - 1.6818) < 1e-4


def test_orthogonality_and_resolution():
    for k in range(2, 24):
        m = ds.plackett_burman(k)
        assert np.allclose(m.T @ m, len(m) * np.eye(k)), k
    expected = {(5, 1): 5, (6, 2): 4, (7, 4): 3, (8, 2): 5, (9, 3): 4, (9, 4): 4, (10, 4): 4, (10, 5): 4}
    for (k, p), res in expected.items():
        m, r, _ = ds.fractional_factorial(k, p)
        assert r == res, (k, p, r)
        assert np.allclose(m.T @ m, len(m) * np.eye(k))


def test_filtration_rate_2_4():
    # Montgomery, Example 6.2 (single replicate 2^4), standard order.
    y = np.array([45, 71, 48, 65, 68, 60, 80, 65, 43, 100, 45, 104, 75, 86, 70, 96], float)
    Xc = ds.two_level_full(4)
    factors = [ds.Factor(n, -1, 1) for n in ("Temp", "Pressao", "Conc", "Agit")]
    full = an.fit_model(Xc, y, candidate_terms(factors, "full"), factors, "Taxa")
    eff = dict(zip([term_label(t) for t in full.terms], 2 * full.beta[1:]))
    assert abs(eff["A"] - 21.625) < 1e-9
    assert abs(eff["AC"] + 18.125) < 1e-9
    assert abs(eff["AD"] - 16.625) < 1e-9
    assert full.p_method == "Lenth"

    terms = [(1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1), (1, 0, 1, 0), (1, 0, 0, 1)]
    red = an.fit_model(Xc, y, terms, factors, "Taxa")
    assert np.allclose(red.beta, [70.0625, 10.8125, 4.9375, 7.3125, -9.0625, 8.3125])
    assert abs(red.stats["R²"] - 0.9661) < 1e-3
    assert red.anova.loc[0, "p-valor"] < 1e-4


def test_blocks_confounded_with_abcd():
    # Montgomery, Example 7.2: the 2^4 above run in 2 blocks with ABCD confounded; block 1 runs lowered by 20.
    y = np.array([45, 71, 48, 65, 68, 60, 80, 65, 43, 100, 45, 104, 75, 86, 70, 96], float)
    Xc = ds.two_level_full(4)
    gens, order = ds.block_generators(4, 0, 2)
    assert [sorted(g) for g in gens] == [[0, 1, 2, 3]] and order == 4
    blocks = ds.block_labels(Xc, gens)
    y_b = y - 20 * (blocks == blocks[0])
    factors = [ds.Factor(n, -1, 1) for n in ("Temp", "Pressao", "Conc", "Agit")]
    terms = [(1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1), (1, 0, 1, 0), (1, 0, 0, 1)]
    fit = an.fit_model(Xc, y_b, terms, factors, "Taxa", blocks=blocks)
    assert np.allclose(fit.beta[:6], [70.0625 - 10, 10.8125, 4.9375, 7.3125, -9.0625, 8.3125])
    rows = fit.anova.set_index("Fonte")
    s1, s2 = y_b[blocks == 1].sum(), y_b[blocks == 2].sum()
    assert abs(rows.loc["Blocos", "SQ"] - (s1 - s2) ** 2 / 16) < 1e-6
    total = rows.loc["Blocos", "SQ"] + rows.loc["Modelo", "SQ"] + rows.loc["Resíduo", "SQ"]
    assert abs(total - rows.loc["Total (corrigido)", "SQ"]) < 1e-6
    # Block inference is reported (F/p and coefficient t/p).
    assert np.isfinite(rows.loc["Blocos", "F"]) and np.isfinite(rows.loc["Blocos", "p-valor"])
    blk_coef = fit.coef_table[fit.coef_table["Termo"].astype(str).str.startswith("Bloco ")]
    assert len(blk_coef) == 1 and np.isfinite(blk_coef["t"].iloc[0]) and np.isfinite(blk_coef["p-valor"].iloc[0])


def test_block_matrix_is_categorical_not_numeric():
    # Integer labels are treated as categories (effect coding), never as a continuous covariate.
    B, labels = block_matrix([1, 2, 1, 2])
    assert B.shape == (4, 1) and labels == ["Bloco 2"]
    assert set(np.unique(B[:, 0])) <= {-1.0, 1.0}
    B_str, labels_str = block_matrix(["Dia1", "Dia2", "Dia1", "Dia2"])
    assert B_str.shape == (4, 1) and labels_str == ["Bloco Dia2"]
    # Single level / None → no block columns (compatible with unblocked designs).
    assert block_matrix(["A", "A", "A"])[0].shape == (3, 0)
    assert block_matrix(None)[0].shape == (0, 0)


def test_fit_without_blocks_has_no_blocos_row():
    Xc = ds.two_level_full(2)
    y = np.array([10.0, 12.0, 11.0, 13.0])
    factors = [ds.Factor(n, 0, 1) for n in ("A", "B")]
    fit = an.fit_model(Xc, y, candidate_terms(factors, "linear"), factors, "Y", blocks=None)
    assert "Blocos" not in set(fit.anova["Fonte"])
    assert not any(str(t).startswith("Bloco ") for t in fit.coef_table["Termo"])


def test_ccd_chemical_yield():
    # Montgomery, Example 11.2: time 80-90 min, temperature 170-180 °F, CCD with 5 center points.
    a = np.sqrt(2)
    Xc = np.array([[-1, -1], [-1, 1], [1, -1], [1, 1], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0],
                   [a, 0], [-a, 0], [0, a], [0, -a]])
    y = np.array([76.5, 77.0, 78.0, 79.5, 79.9, 80.3, 80.0, 79.7, 79.8, 78.4, 75.6, 78.5, 77.0])
    factors = [ds.Factor("Tempo", 80, 90, "min"), ds.Factor("Temperatura", 170, 180, "F")]
    fit = an.fit_model(Xc, y, candidate_terms(factors, "quadratic"), factors, "Rendimento")
    b = dict(zip(["0"] + [term_label(t) for t in fit.terms], fit.beta))
    assert abs(b["0"] - 79.94) < 0.01
    assert abs(b["A"] - 0.995) < 0.001
    assert abs(b["B"] - 0.515) < 0.001
    assert abs(b["AB"] - 0.25) < 1e-9
    assert abs(b["A²"] + 1.376) < 0.001
    assert abs(b["B²"] + 1.001) < 0.001
    lof = fit.anova[fit.anova["Fonte"] == "  Falta de ajuste"]
    assert len(lof) == 1 and lof["p-valor"].iloc[0] > 0.05

    _, eq = fit.actual_equations()[0]
    xr = ds.coded_to_real(Xc, factors)
    env = {"Tempo": xr[:, 0], "Temperatura": xr[:, 1]}
    pred = eval(eq.split("=", 1)[1].replace("[", "env['").replace("]", "']").replace("^", "**"))
    assert np.allclose(pred, fit.predict(Xc))

    goals = {"Rendimento": opt.Goal("max", y.min(), 80.5)}
    sol, coded = opt.optimize_desirability({"Rendimento": fit}, goals, np.full(2, -a), np.full(2, a))
    assert np.allclose(coded[0], [0.389, 0.306], atol=0.01), coded[0]
    assert abs(sol["Rendimento"].iloc[0] - 80.21) < 0.01


def test_categorical_matches_one_way_anova():
    rng = np.random.default_rng(3)
    groups = [rng.normal(m, 1.0, 5) for m in (10, 12, 11)]
    y = np.concatenate(groups)
    Xc = np.repeat([0.0, 1.0, 2.0], 5)[:, None]
    f = [ds.Factor("Catalisador", kind=ds.CATEGORICAL, levels=["X", "Y", "Z"])]
    fit = an.fit_model(Xc, y, candidate_terms(f, "linear"), f, "R")
    ref = stats.f_oneway(*groups)
    row = fit.anova.set_index("Fonte").loc["A: Catalisador"]
    assert row["GL"] == 2 and abs(row["F"] - ref.statistic) < 1e-9 and abs(row["p-valor"] - ref.pvalue) < 1e-9
    means = [g.mean() for g in groups]
    pred = fit.predict(np.array([[0.0], [1.0], [2.0]]))
    assert np.allclose(pred, means)
    eqs = fit.actual_equations()
    assert len(eqs) == 3 and all(abs(float(eq.split("=")[-1]) - m) < 1e-4 for (_, eq), m in zip(eqs, means))


def test_categorical_in_designs():
    f = [ds.Factor("T", 60, 90), ds.Factor("t", 10, 30), ds.Factor("P", 1, 2),
         ds.Factor("Cat", kind=ds.CATEGORICAL, levels=["A", "B"])]
    df, _ = ds.build_design("bbd", f, ["R"], center_points=3)
    assert len(df) == 2 * (12 + 3) and set(df["Cat"]) == {"A", "B"}
    df, _ = ds.build_design("full2", f, ["R"], center_points=2)
    assert len(df) == 16 + 2 * 2


def test_box_behnken_orthogonal_blocks():
    # Minitab / Box & Behnken: k=3 none; k=4 → 3 blocks; k=5 → 2 blocks.
    assert ds.block_options("bbd", 3) == [1]
    assert ds.block_options("bbd", 4) == [1, 3]
    assert ds.block_options("bbd", 5) == [1, 2]
    assert ds.block_options("bbd", 6) == [1]

    f4 = [ds.Factor(n, 0, 10) for n in "ABCD"]
    df, info = ds.build_design("bbd", f4, ["R"], center_points=1, n_blocks=3, randomize=False)
    assert "Bloco" in df.columns and set(df["Bloco"]) == {1, 2, 3}
    # 24 edge + 1 center × 3 blocks
    assert len(df) == 24 + 3
    assert any("ortogonais" in n.lower() or "orthogonal" in n.lower() for n in info.notes)

    # Orthogonality of block indicators vs linear and interaction columns (edge points).
    edge = df[df["Tipo de Ponto"] == "Aresta"]
    Xc = an.coded_data(edge, f4)
    blocks = edge["Bloco"].to_numpy()
    for b in (1, 2, 3):
        m = blocks == b
        assert abs(Xc[m].sum(axis=0)).max() < 1e-9
        for i in range(4):
            for j in range(i + 1, 4):
                assert abs((Xc[m, i] * Xc[m, j]).sum()) < 1e-9

    f5 = [ds.Factor(n, 0, 10) for n in "ABCDE"]
    df5, _ = ds.build_design("bbd", f5, ["R"], center_points=1, n_blocks=2, randomize=False)
    assert set(df5["Bloco"]) == {1, 2} and len(df5) == 40 + 2

    f3 = [ds.Factor(n, 0, 10) for n in "XYZ"]
    try:
        ds.build_design("bbd", f3, ["R"], n_blocks=3)
        assert False, "expected ValueError for blocked 3-factor BBD"
    except ValueError:
        pass


def test_yarn_elongation_mixture():
    # Montgomery Example 11.5 / Cornell: simplex-lattice {3,2} with replicates.
    pts = {(1, 0, 0): [11.0, 12.4], (0.5, 0.5, 0): [15.0, 14.8, 16.1], (0, 1, 0): [8.8, 10.0],
           (0, 0.5, 0.5): [10.0, 9.7, 11.8], (0, 0, 1): [16.8, 16.0], (0.5, 0, 0.5): [17.7, 16.4, 16.6]}
    Xc = np.array([p for p, ys in pts.items() for _ in ys], float)
    y = np.array([v for ys in pts.values() for v in ys])
    f = ds.mixture_factors(["PE", "PS", "PP"], [0, 0, 0], [1, 1, 1], 1.0)
    fit = an.fit_model(Xc, y, candidate_terms(f, "quadratic"), f, "Elongação")
    assert np.allclose(fit.beta, [11.7, 9.4, 16.4, 19.0, 11.4, -9.6], atol=1e-9)
    assert fit.anova.loc[0, "GL"] == 5
    lat = mx.simplex_lattice(3, 2)
    assert len(lat) == 6 and np.allclose(lat.sum(axis=1), 1)

    # Same experiment in real units with lower bounds: pseudo-components give the same predictions.
    g = ds.mixture_factors(["PE", "PS", "PP"], [0.1, 0.2, 0.0], [0.8, 0.9, 0.7], 1.0)
    real = 0.1 * 0 + np.array([0.1, 0.2, 0.0]) + Xc * g[0].mix_scale
    fit2 = an.fit_model(ds.real_to_coded(real, g), y, candidate_terms(g, "quadratic"), g, "E")
    _, eq = fit2.actual_equations()[0]
    env = {n: real[:, i] for i, n in enumerate(["PE", "PS", "PP"])}
    pred = eval(eq.split("=", 1)[1].replace("[", "env['").replace("]", "']").replace("^", "**"))
    assert np.allclose(pred, fit2.predict(ds.real_to_coded(real, g)))


def test_extreme_vertices_and_mixture_dopt():
    f = ds.mixture_factors(["A", "B", "C"], [0.1, 0.1, 0.0], [0.7, 0.6, 0.3], 1.0)
    df, info = mx.build_mixture_design("dopt", f, ["Y"], order="quadratic", n_lof=2, n_rep=3, seed=1)
    X = df[["A", "B", "C"]].to_numpy()
    assert np.allclose(X.sum(axis=1), 1.0)
    assert np.all(X >= np.array([0.1, 0.1, 0.0]) - 1e-9) and np.all(X <= np.array([0.7, 0.6, 0.3]) + 1e-9)
    assert len(df) == 6 + 2 + 3


def test_d_optimal_finds_orthogonal_factorial():
    f = [ds.Factor(n, -1, 1) for n in "ABC"]
    C = np.array(list(np.ndindex(3, 3, 3)), float) - 1
    F, _, _ = model_matrix(C, candidate_terms(f, "2fi"), f)
    idx = od.d_optimal(F, 8, seed=0)
    X = F[idx]
    assert np.isclose(np.linalg.det(X.T @ X), 8.0 ** 7)


def test_d_optimal_with_constraint():
    f = [ds.Factor("T", 100, 200), ds.Factor("P", 1, 5)]
    df, _ = od.build_d_optimal(f, ["Y"], order="quadratic", n_lof=3, n_rep=2, constraints=["T + 20*P <= 260"],
                               seed=0)
    assert len(df) == 6 + 3 + 2
    assert np.all(df["T"] + 20 * df["P"] <= 260 + 1e-6)


def test_reduce_model_keeps_hierarchy():
    rng = np.random.default_rng(1)
    Xc = np.vstack([ds.box_behnken(3), np.zeros((3, 3))])
    y = 50 + 5 * Xc[:, 0] - 3 * Xc[:, 1] ** 2 + 4 * Xc[:, 0] * Xc[:, 2] + rng.normal(0, 0.3, len(Xc))
    factors = [ds.Factor(n, 0, 1) for n in "XYZ"]
    terms = an.reduce_model(Xc, y, candidate_terms(factors, "quadratic"), factors)
    labels = {term_label(t) for t in terms}
    assert {"A", "AC", "B²"} <= labels
    assert "C" in labels and "B" in labels  # parents kept for hierarchy


def _coefs(fit, terms, beta):
    """True coefficients in the order of fit.terms (fit sorts terms by degree)."""
    true = dict(zip(terms, beta))
    return np.array([true[t] for t in fit.terms])


def _mix_process_factors():
    mix = ds.mixture_factors(["A", "B", "C"], [0, 0, 0], [100, 100, 100], 100.0, "%")
    return mix + [ds.Factor("T", 20, 60, "°C")]


def test_mixture_process_crossed_model():
    f = _mix_process_factors()
    df, _ = mx.build_mixture_design("centroid", f, ["Y"], process_levels=2, randomize=False)
    assert len(df) == 7 * 2
    Xc = an.coded_data(df, f)
    terms = candidate_terms(f, "quadratic*linear")
    assert len(terms) == 12
    beta = np.array([10, 20, 15, 8, -5, 12, 2, -3, 1, 4, 0, 0], float)
    X, _, _ = model_matrix(Xc, terms, f, intercept=False)
    y = X @ beta
    fit = an.fit_model(Xc, y + np.tile([0.01, -0.01], 7), terms, f, "Y")
    assert np.allclose(fit.beta, _coefs(fit, terms, beta), atol=0.05)
    assert "Mistura linear" in set(fit.anova["Fonte"])

    # Real-unit equation (components in %, T in °C) reproduces the predictions.
    _, eq = fit.actual_equations()[0]
    real = ds.coded_to_real(Xc, f)
    env = {n: real[:, i] for i, n in enumerate(["A", "B", "C", "T"])}
    pred = eval(eq.split("=", 1)[1].replace("[", "env['").replace("]", "']").replace("^", "**"))
    assert np.allclose(pred, fit.predict(Xc))

    # Optimization over blend + temperature matches a brute-force grid search.
    goals = {"Y": opt.Goal("max", 0.0, 100.0)}
    res, coded = opt.optimize_desirability({"Y": fit}, goals, np.array([0, 0, 0, -1.0]), np.array([1, 1, 1, 1.0]))
    assert np.isclose(coded[0][:3].sum(), 1.0)
    g = np.linspace(0, 1, 51)
    grid = np.array([(a, b, 1 - a - b, t) for a in g for b in g if a + b <= 1 + 1e-12
                     for t in np.linspace(-1, 1, 21)])
    assert res["Y"].iloc[0] >= fit.predict(grid).max() - 1e-3


def test_mixture_process_reduced_dopt_with_blocks():
    mix = ds.mixture_factors(["A", "B", "C"], [10, 10, 0], [70, 60, 50], 100.0, "%")
    f = mix + [ds.Factor("T", 20, 60), ds.Factor("Cat", kind=ds.CATEGORICAL, levels=["X", "Y"])]
    terms = candidate_terms(f, "quadratic+linear")
    assert len(terms) == 6 + 3 * 2
    df, info = mx.build_mixture_design("dopt", f, ["Y"], order="quadratic+linear", n_lof=3, n_rep=3, n_blocks=2,
                                       constraints=["A + 0.5*T <= 80"], seed=2)
    assert len(df) == 13 + 3 + 3 and set(df["Bloco"]) == {1, 2}
    real = df[["A", "B", "C"]].to_numpy(float)
    assert np.allclose(real.sum(axis=1), 100)
    assert np.all(real >= [10, 10, 0]) and np.all(real <= np.array([70, 60, 50]) + 1e-9)
    assert np.all(df["A"] + 0.5 * df["T"] <= 80 + 1e-6)
    # Simulated response with a block shift: the fit recovers the model exactly.
    Xc = an.coded_data(df, f)
    beta = np.arange(1, 13, dtype=float)
    y = model_matrix(Xc, terms, f, intercept=False)[0] @ beta + np.where(df["Bloco"] == 2, 3.0, -3.0)
    fit = an.fit_model(Xc, y, terms, f, "Y", blocks=df["Bloco"].to_numpy())
    assert np.allclose(fit.beta[:12], _coefs(fit, terms, beta), atol=1e-8)
    assert fit.anova.loc[0, "Fonte"] == "Blocos"


def _blocked_logdet(F, idx, blocks) -> float:
    nb = int(np.max(blocks)) + 1
    E = effect_coding(np.arange(nb), nb)
    X = np.array([np.concatenate([F[j], E[int(b)]]) for j, b in zip(idx, blocks)])
    sign, ld = np.linalg.slogdet(X.T @ X)
    assert sign > 0
    return float(ld)


def test_blocked_d_optimal_is_orthogonal():
    f = [ds.Factor(n, -1, 1) for n in "ABC"]
    C = ds.two_level_full(3)
    F, _, _ = model_matrix(C, candidate_terms(f, "linear"), f)
    blocks = od.even_blocks(8, 2)
    idx = od.d_optimal(F, 8, seed=0, blocks=blocks)
    X = np.column_stack([F[idx], np.where(blocks == 0, -1.0, 1.0)])
    assert np.isclose(np.linalg.det(X.T @ X), 8.0 ** 5)
    assert len(set(idx)) == 8  # the full factorial, split by the ABC interaction


def test_three_block_d_optimal_prefers_distinct_points():
    f = [ds.Factor(n, -1, 1) for n in "ABC"]
    C = ds.two_level_full(3)
    F, _, _ = model_matrix(C, candidate_terms(f, "linear"), f)
    blocks = od.even_blocks(8, 3)
    raw = od.d_optimal(F, 8, seed=5, blocks=blocks, prefer_unique=False)
    pref = od.d_optimal(F, 8, seed=5, blocks=blocks, prefer_unique=True)
    assert len(set(raw)) < 8
    assert len(set(pref)) == 8
    raw_ld, pref_ld = _blocked_logdet(F, raw, blocks), _blocked_logdet(F, pref, blocks)
    assert pref_ld >= raw_ld - 1e-8
    assert abs(pref_ld - raw_ld) <= 1e-8


def test_prefer_unique_false_keeps_unrestricted_design():
    f = [ds.Factor(n, -1, 1) for n in "ABC"]
    C = ds.two_level_full(3)
    F, _, _ = model_matrix(C, candidate_terms(f, "linear"), f)
    blocks = od.even_blocks(8, 2)
    raw = od.d_optimal(F, 8, seed=0, blocks=blocks, prefer_unique=False)
    # The unrestricted search may return either a repeated design or the full factorial.
    # Both are D-optimal here. The exact index list depends on the numeric library.
    assert len(raw) == 8
    X = np.column_stack([F[raw], np.where(blocks == 0, -1.0, 1.0)])
    assert np.isclose(np.linalg.det(X.T @ X), 8.0 ** 5)
    pref = od.d_optimal(F, 8, seed=0, blocks=blocks, prefer_unique=True)
    assert len(set(pref)) == 8
    Xp = np.column_stack([F[pref], np.where(blocks == 0, -1.0, 1.0)])
    assert np.isclose(np.linalg.det(Xp.T @ Xp), 8.0 ** 5)


def test_prefer_unique_rejects_lower_determinant():
    f = [ds.Factor("X", -1, 1)]
    C = np.linspace(-1.0, 1.0, 9)[:, None]
    F, _, _ = model_matrix(C, candidate_terms(f, "quadratic"), f)
    raw = od.d_optimal(F, 6, seed=0, prefer_unique=False)
    chosen = od.d_optimal(F, 6, seed=0, prefer_unique=True)
    assert chosen == raw
    assert len(set(chosen)) < len(chosen)

    def ld(idx) -> float:
        sign, val = np.linalg.slogdet(F[list(idx)].T @ F[list(idx)])
        assert sign > 0
        return float(val)

    best_unique = max(ld(comb) for comb in itertools.combinations(range(len(F)), 6))
    assert ld(chosen) > best_unique + 1e-8


def test_augment_factorial_to_quadratic():
    from doe import augment as ag
    f = [ds.Factor("X1", 0, 10), ds.Factor("X2", 0, 10)]
    df, _ = ds.build_design("full2", f, ["Y"], center_points=1, randomize=False)
    Xc = an.coded_data(df, f)
    X_new, types, _ = ag.augment("dopt", Xc, f, order="quadratic", n_new=4, new_block=True, seed=0)
    assert len(X_new) == 4 and set(types) == {"Aumento D-ótimo"}
    out, bcol = ag.append_runs(df, X_new, types, f, ["Y"], None, True, seed=0)
    assert bcol == "Bloco" and list(out[bcol]) == [1] * 5 + [2] * 4
    assert list(out["Ordem Execução"])[-4:] == [6, 7, 8, 9]
    Xa = an.coded_data(out, f)
    terms = candidate_terms(f, "quadratic")
    y = model_matrix(Xa, terms, f)[0] @ np.array([50, 4, -2, 3, -5, -6.0]) + np.where(out[bcol] == 2, 1.5, 0)
    fit = an.fit_model(Xa, y, terms, f, "Y", blocks=out[bcol].to_numpy())
    assert len(fit.terms) == 5 and not fit.aliased
    assert np.allclose(fit.beta[1:6], _coefs(fit, terms, [4, -2, 3, -5, -6.0]), atol=1e-8)


def test_axial_and_foldover_augmentation():
    from doe import augment as ag
    f = [ds.Factor(n, -1, 1) for n in "ABC"]
    Xc = np.vstack([ds.two_level_full(3), np.zeros((2, 3))])
    X_ax, types, _ = ag.augment("axial", Xc, f, alpha="rotatable", n_center=2)
    assert types.count("Axial") == 6 and types.count("Central") == 2
    assert np.isclose(np.abs(X_ax[:6]).max(), 8 ** 0.25)

    half, _, _ = ds.fractional_factorial(3, 1)
    X_fo, _, _ = ag.augment("foldover", half, f)
    both = np.unique(np.vstack([half, X_fo]), axis=0)
    assert len(both) == 8


def test_compiled_model_matrix_is_bit_identical():
    """ModelPlan (used for repeated predictions) must reproduce model_matrix exactly, for every kind of term."""
    rng = np.random.default_rng(0)
    cat3 = ds.Factor("K", kind=ds.CATEGORICAL, levels=["a", "b", "c"])
    cat2 = ds.Factor("L", kind=ds.CATEGORICAL, levels=["u", "v"])
    proc = [ds.Factor("A", 0, 1), ds.Factor("B", 0, 1), cat3, cat2]
    mix = [ds.Factor(n, 0, 1, kind=ds.MIXTURE) for n in ("x1", "x2", "x3")]
    cases = [(proc, o) for o in ("linear", "2fi", "quadratic", "full")]
    cases += [(mix, o) for o in ("linear", "quadratic", "special_cubic", "cubic")]
    cases += [(mix + [ds.Factor("T", 0, 1), cat3], o) for o in ("quadratic*linear", "cubic+2fi")]
    for factors, order in cases:
        terms = candidate_terms(factors, order)
        cat = [i for i, f in enumerate(factors) if f.is_categorical]
        Xc = rng.uniform(-1.4, 1.4, (257, len(factors)))
        if cat:
            Xc[:, cat] = rng.integers(0, 3, (257, len(cat))) % [len(factors[i].levels) for i in cat]
            Xc[:5, cat] += np.array([0.2, -0.3, 0.49, -0.49, 0.0])[:, None]  # off-grid codes are rounded
        for icpt in (True, False):
            ref = model_matrix(Xc, terms, factors, icpt)[0]
            got = ModelPlan(terms, factors, icpt)(Xc)
            assert got.shape == ref.shape and np.array_equal(got, ref), (order, icpt)
            assert np.array_equal(ModelPlan(terms, factors, icpt)(Xc[0]), ref[:1]), (order, icpt)
    # FitResult predictions use the cached plan; it must be rebuilt when the terms change.
    Xd = np.array([[a, b, k, m] for a in (-1, 0, 1) for b in (-1, 0, 1) for k in range(3) for m in range(2)], float)
    fit = an.fit_model(Xd, rng.normal(size=len(Xd)), candidate_terms(proc, "2fi"), proc, "Y")
    Xn = rng.uniform(-1, 1, (40, 4))
    Xn[:, 2:] = rng.integers(0, 2, (40, 2))
    ref = model_matrix(Xn, fit.terms, proc, fit.intercept)[0]
    assert np.array_equal(fit.predict_t(Xn), ref @ fit.beta[: fit.n_pred])
    fit.terms = fit.terms[:4]
    assert np.array_equal(fit.design_matrix(Xn), model_matrix(Xn, fit.terms, proc, fit.intercept)[0])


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
