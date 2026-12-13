"""Design evaluation before running the experiment: degrees of freedom, standard errors, VIF, power and
fraction of design space (FDS)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .analysis import _col_name
from .designs import Factor, is_mixture, mixture_idx
from .i18n import T, register
from .mixture import extreme_vertices, pseudo_upper
from .model import block_matrix, candidate_terms, model_matrix, uses_intercept

register({"Erro padrão (σ)": "Std. error (σ)", "Poder (%)": "Power (%)",
          "Coeficiente assumido (σ)": "Assumed coefficient (σ)", "GL": "df",
          "Poder F conjunto (%)": "Joint F power (%)", "Configuração": "Configuration"})

EFFECT_CONVENTIONS = ("range", "half")


def column_range(col, factors: list[Factor]) -> float:
    """Range of a model column over the coded region (numeric factors in [-1, 1], effect-coded categorical columns
    in {-1, 0, 1}): 1 when every numeric exponent is even and there is no categorical part (e.g. A^2 in [0, 1]),
    otherwise 2 (A, AB, A^3, A^2 B, categorical contrasts)."""
    t = col.term
    if t is None or any(x < 0 for x in t):
        return 2.0
    if col.cat:
        return 2.0
    return 1.0 if all(p % 2 == 0 for p in t) else 2.0


def assumed_coefficients(columns, factors: list[Factor], snr: float, convention: str = "range") -> np.ndarray:
    """Coefficient (in sigma units) whose effect power is reported for each column.

    "range": the term changes the response by snr sigma across the coded region, beta = snr / column_range
             (A, AB: snr/2 as before; A^2: centre-to-edge change = snr, beta = snr).
    "half":  beta = snr / 2 for every column (previous convention; for A^2 this is a centre-to-edge change of
             only snr/2 sigma)."""
    if convention not in EFFECT_CONVENTIONS:
        raise ValueError(convention)
    if convention == "half":
        return np.full(len(columns), snr / 2)
    return np.array([snr / column_range(c, factors) for c in columns])


def t_power(beta, se, df, alpha):
    """Two-sided t test of H0: beta = 0 with noncentral t (noncentrality beta / se, sigma = 1)."""
    tc = stats.t.ppf(1 - alpha / 2, df)
    delta = np.asarray(beta) / np.asarray(se)
    return stats.nct.sf(tc, df, delta) + stats.nct.cdf(-tc, df, delta)


def f_power(lam, df1, df2, alpha):
    """Power of an F test with noncentrality lambda."""
    fc = stats.f.ppf(1 - alpha, df1, df2)
    return stats.ncf.sf(fc, df1, df2, lam)


def _joint_categorical_power(groups, columns, factors, M, df_res, alpha, snr, convention):
    """Joint F test for each term with more than one column and exactly one categorical factor.

    Least favourable configuration for a given largest difference (Montgomery's operating-characteristic
    convention): two levels differ by c, the others sit at the mean; lambda = beta' (C M C')^-1 beta minimized over
    the level pairs. c = snr / range of the numeric part (snr for a categorical main effect)."""
    rows = []
    for g in groups:
        if len(g) < 2:
            continue
        col = columns[g[0]]
        if len(col.cat) != 1:
            continue
        ci = next(iter(col.cat))
        L = len(factors[ci].levels)
        num = tuple(p if i != ci else 0 for i, p in enumerate(col.term))
        r = 1.0 if not any(num) or all(p % 2 == 0 for p in num) else 2.0
        c = snr / r if convention == "range" else snr
        Minv = np.linalg.inv(M[np.ix_(g, g)])
        lam_min, pair = np.inf, None
        for i in range(L):
            for j in range(i + 1, L):
                tau = np.zeros(L)
                tau[i], tau[j] = c / 2, -c / 2
                b = tau[1:]  # effect coding: column j = deviation of level j, level 0 = -sum
                lam = float(b @ Minv @ b)
                if lam < lam_min:
                    lam_min, pair = lam, (i, j)
        name = _col_name(col, factors).split("[")[0]
        rows.append({"Termo": name, "GL": len(g), "Poder F conjunto (%)": 100 * f_power(lam_min, len(g), df_res, alpha),
                     "Configuração": f"{factors[ci].levels[pair[0]]} − {factors[ci].levels[pair[1]]} = {c:g} σ"})
    return pd.DataFrame(rows, columns=["Termo", "GL", "Poder F conjunto (%)", "Configuração"])


def sample_region(Xc: np.ndarray, factors: list[Factor], n: int = 4000, seed: int = 0) -> np.ndarray:
    """Random coded points over the region spanned by the design (mixtures: over the constrained simplex)."""
    rng = np.random.default_rng(seed)
    lo, hi = Xc.min(axis=0), Xc.max(axis=0)
    S = np.empty((n, len(factors)))
    for i, f in enumerate(factors):
        if f.is_categorical:
            S[:, i] = rng.integers(0, len(f.levels), n)
        else:
            S[:, i] = rng.uniform(lo[i], hi[i], n)
    mix = mixture_idx(factors)
    if is_mixture(factors):
        V = extreme_vertices(np.zeros(len(mix)), pseudo_upper([factors[i] for i in mix]))
        S[:, mix] = rng.dirichlet(np.full(len(V), 0.7), n) @ V
    return S


def evaluate_design(Xc: np.ndarray, factors: list[Factor], order: str, blocks=None, alpha: float = 0.05,
                    snr: float = 2.0, convention: str = "range") -> dict:
    """Properties of a design for a model, in units of the error standard deviation (sigma = 1).

    snr: effect size to detect, in sigma units: change of the response caused by the term across the coded factor
    region (low to high level for main effects). See assumed_coefficients for how it maps to each coefficient
    (convention) and _joint_categorical_power for terms with several columns."""
    Xc = np.asarray(Xc, float)
    terms = candidate_terms(factors, order)
    icpt = uses_intercept(factors)
    X, groups, columns = model_matrix(Xc, terms, factors, icpt)
    n_pred = X.shape[1]
    B, _ = block_matrix(blocks)
    F = np.column_stack([X, B]) if B.size else X
    n, p = F.shape
    if np.linalg.matrix_rank(F) < p:
        raise ValueError(T("Este planejamento não consegue estimar todos os termos do modelo escolhido "
                           "(escolha um modelo menor).",
                           "This design cannot estimate every term of the chosen model (choose a smaller model)."))
    M = np.linalg.inv(F.T @ F)
    df_res = n - p
    keys = [tuple(np.round(r, 6)) + (() if blocks is None else (str(b),)) for r, b in
            zip(Xc, blocks if blocks is not None else [None] * n)]
    df_pe = n - len(set(keys))
    df_lof = df_res - df_pe
    se = np.sqrt(np.diag(M))[:n_pred]
    vif = np.full(n_pred, np.nan)
    if not is_mixture(factors) and n_pred > 2:
        Z = X[:, 1:]
        if np.all(Z.std(axis=0) > 0):
            try:
                vif[1:] = np.diag(np.linalg.inv(np.corrcoef(Z, rowvar=False)))
            except np.linalg.LinAlgError:
                pass
    power = np.full(n_pred, np.nan)
    beta = np.full(n_pred, np.nan)
    joint = pd.DataFrame(columns=["Termo", "GL", "Poder F conjunto (%)", "Configuração"])
    if df_res > 0 and not is_mixture(factors):
        beta = assumed_coefficients(columns, factors, snr, convention)
        power = t_power(beta, se, df_res, alpha)
        joint = _joint_categorical_power(groups, columns, factors, M, df_res, alpha, snr, convention)
    first = 1 if icpt else 0
    table = pd.DataFrame({"Termo": [_col_name(c, factors) for c in columns],
                          "Erro padrão (σ)": se, "VIF": vif, "Coeficiente assumido (σ)": beta,
                          "Poder (%)": 100 * power}).iloc[first:]
    lev = np.einsum("ij,jk,ik->i", F, M, F)
    S = sample_region(Xc, factors)
    FS = model_matrix(S, terms, factors, icpt)[0]
    if B.size:
        FS = np.column_stack([FS, np.zeros((len(FS), B.shape[1]))])
    se_mean = np.sort(np.sqrt(np.einsum("ij,jk,ik->i", FS, M, FS)))
    sign, logdet = np.linalg.slogdet(F.T @ F)
    d_eff = 100 * np.exp(logdet / p) / n if sign > 0 and not is_mixture(factors) else np.nan
    return {"n": n, "p": p, "df_res": df_res, "df_pe": df_pe, "df_lof": df_lof, "table": table,
            "max_leverage": float(lev.max()), "mean_leverage": float(lev.mean()), "fds": se_mean,
            "d_efficiency": float(d_eff), "snr": snr, "alpha": alpha, "convention": convention, "joint": joint}
