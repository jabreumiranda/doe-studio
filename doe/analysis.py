"""Regression modelling, ANOVA and equations for designed experiments."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

from .designs import NUMERIC, Factor, frame_to_coded, is_mixture, mixture_idx, mixture_total
from .i18n import T, tr
from .model import (
    MIXTURE_ORDERS,
    MODEL_ORDERS,
    Column,
    ModelPlan,
    Term,
    block_matrix,
    candidate_terms,
    degree,
    is_cubic_diff,
    is_linear_mixture_term,
    is_parent,
    model_matrix,
    plan_key,
    orders_for,
    sort_terms,
    term_columns,
    term_display,
    term_label,
)

__all__ = [
    "MIXTURE_ORDERS", "MODEL_ORDERS", "TRANSFORMS", "FitResult", "box_cox", "candidate_terms", "coded_data",
    "fit_model", "orders_for", "reduce_model", "report_tables", "term_display", "term_label",
]

TRANSFORMS = {
    "Nenhuma": (lambda y: y, lambda z: z),
    "ln(y)": (np.log, np.exp),
    "log10(y)": (np.log10, lambda z: 10.0 ** z),
    "raiz(y)": (np.sqrt, lambda z: np.square(z)),
    "1/y": (lambda y: 1.0 / y, lambda z: 1.0 / z),
}


def coded_data(df: pd.DataFrame, factors: list[Factor]) -> np.ndarray:
    return frame_to_coded(df, factors)


RANK_TOL = 1e-7


def numerical_rank(X: np.ndarray) -> int:
    """Rank of X after scaling every column to unit norm; singular values below RANK_TOL times the largest count as
    zero (relative tolerance of the same order as the QR tolerance of R's lm). Near-collinear columns are therefore
    treated as not identifiable instead of being silently truncated by the pseudo-inverse."""
    if X.shape[1] == 0:
        return 0
    norms = np.linalg.norm(X, axis=0)
    Xn = X[:, norms > 0] / norms[norms > 0]
    if Xn.shape[1] == 0:
        return 0
    s = np.linalg.svd(Xn, compute_uv=False)
    return int(np.sum(s > RANK_TOL * s[0]))


def split_estimable(Xc: np.ndarray, terms: list[Term], factors: list[Factor], intercept: bool,
                    B: np.ndarray) -> tuple[list[Term], list[Term]]:
    """Keeps terms (lowest order first) only if all their columns add numerical rank to the model matrix."""
    n = len(Xc)
    parts = ([np.ones((n, 1))] if intercept else []) + ([B] if B.shape[1] else [])
    X = np.column_stack(parts) if parts else np.zeros((n, 0))
    rank = numerical_rank(X)
    kept, aliased = [], []
    for t in sort_terms(terms):
        c, _ = term_columns(Xc, t, factors)
        cand = np.column_stack([X, c])
        if cand.shape[1] <= n and numerical_rank(cand) - rank == c.shape[1]:
            kept.append(t)
            X, rank = cand, rank + c.shape[1]
        else:
            aliased.append(t)
    return kept, aliased


# --------------------------------------------------------------------------- #
# Polynomials (equations in real units)
# --------------------------------------------------------------------------- #
def _poly_mul(a: dict, b: dict) -> dict:
    out: dict = {}
    for ka, va in a.items():
        for kb, vb in b.items():
            k = tuple(x + y for x, y in zip(ka, kb))
            out[k] = out.get(k, 0.0) + va * vb
    return out


def _poly_add(a: dict, b: dict, s: float = 1.0) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, 0.0) + s * v
    return out


def _column_poly(col: Column, factors: list[Factor], levels: dict[int, int]) -> dict:
    k = len(factors)
    zero = (0,) * k
    if col.term is None:
        return {zero: 1.0}
    mult = 1.0
    for i, j in col.cat.items():
        lv = levels[i]
        mult *= 1.0 if lv == j else (-1.0 if lv == 0 else 0.0)
    if mult == 0:
        return {}

    def lin(i):
        f = factors[i]
        unit = tuple(1 if m == i else 0 for m in range(k))
        return {unit: 1.0 / f.half_range, zero: -f.center / f.half_range}

    t = col.term
    if is_cubic_diff(t):
        i, j = t.index(1), t.index(-1)
        li, lj = lin(i), lin(j)
        poly = _poly_add(_poly_mul(_poly_mul(li, li), lj), _poly_mul(_poly_mul(li, lj), lj), -1.0)
    else:
        poly = {zero: 1.0}
        for i, p in enumerate(t):
            if p and not factors[i].is_categorical:
                for _ in range(p):
                    poly = _poly_mul(poly, lin(i))
    return {kk: v * mult for kk, v in poly.items()}


def _format_poly(poly: dict, factors: list[Factor]) -> str:
    keys = sorted(poly, key=lambda t: (sum(t), [-x for x in t]))
    parts = []
    for t in keys:
        v = poly[t]
        if abs(v) < 1e-12 * max(1.0, max(abs(x) for x in poly.values())):
            continue
        if sum(t) == 0:
            parts.insert(0, f"{v:.10g}")
            continue
        names = [f"[{factors[i].name}]" + ("" if p == 1 else f"^{p}") for i, p in enumerate(t) if p]
        parts.append(f"{v:+.10g}*" + "*".join(names))
    return " ".join(parts) if parts else "0"


# --------------------------------------------------------------------------- #
# Fit result
# --------------------------------------------------------------------------- #
@dataclass
class FitResult:
    response: str
    factors: list[Factor]
    terms: list[Term]
    aliased: list[Term]
    transform: str
    alpha: float
    intercept: bool
    columns: list[Column]
    block_labels: list[str]
    beta: np.ndarray
    xtx_inv: np.ndarray
    mse: float
    df_resid: int
    Xc: np.ndarray
    y: np.ndarray
    y_t: np.ndarray
    fitted_t: np.ndarray
    resid_t: np.ndarray
    leverage: np.ndarray
    run_order: np.ndarray
    blocks: np.ndarray | None
    term_p: np.ndarray
    col_p: np.ndarray
    p_method: str
    anova: pd.DataFrame
    coef_table: pd.DataFrame
    stats: dict
    pareto_names: list[str]
    pareto_values: np.ndarray
    pareto_ref: float
    warnings: list[str] = field(default_factory=list)
    exact_fit: bool = False

    @property
    def k(self) -> int:
        return len(self.factors)

    @property
    def mixture(self) -> bool:
        return is_mixture(self.factors)

    @property
    def n_pred(self) -> int:
        return len(self.columns)

    @property
    def numeric_idx(self) -> list[int]:
        """Numeric process factors (excludes mixture components and categorical factors)."""
        return [i for i, f in enumerate(self.factors) if f.kind == NUMERIC]

    @property
    def mixture_idx(self) -> list[int]:
        return mixture_idx(self.factors)

    @property
    def coded_range(self) -> tuple[np.ndarray, np.ndarray]:
        return self.Xc.min(axis=0), self.Xc.max(axis=0)

    @property
    def lhs(self) -> str:
        if self.transform == "Nenhuma":
            return self.response
        t = tr(self.transform)
        return t.replace("(y)", f"({self.response})") if "(y)" in t else t.replace("y", self.response)

    def reference(self) -> np.ndarray:
        """Default reference point: center for numeric factors, first level for categorical,
        design centroid for mixture components."""
        ref = np.zeros(self.k)
        mix = self.mixture_idx
        if mix:
            ref[mix] = self.Xc[:, mix].mean(axis=0)
        return ref

    def design_matrix(self, Xc: np.ndarray) -> np.ndarray:
        plan = self.__dict__.get("_plan")
        if plan is None or plan.key != plan_key(self.terms, self.factors, self.intercept):
            plan = self.__dict__["_plan"] = ModelPlan(self.terms, self.factors, self.intercept)
        return plan(Xc)

    def predict_t(self, Xc: np.ndarray) -> np.ndarray:
        return self.design_matrix(Xc) @ self.beta[: self.n_pred]

    def predict(self, Xc: np.ndarray) -> np.ndarray:
        """Back-transformed prediction inv(x'b). For the monotone transforms in TRANSFORMS and errors symmetric on
        the transformed scale this is the conditional MEDIAN of y on the original scale (the mean if no transform)."""
        inv = TRANSFORMS[self.transform][1]
        with np.errstate(all="ignore"):
            return inv(self.predict_t(Xc))

    def predict_mean(self, Xc: np.ndarray, method: str = "smearing") -> np.ndarray:
        """Conditional MEAN of y on the original scale for a transformed response.

        "smearing": Duan (1983), mean over the residuals e_j of inv(x'b + e_j); no distributional assumption, needs
        homoscedastic, independent errors on the transformed scale. "normal": assumes normal errors with variance
        MSE on the transformed scale: ln -> exp(m + s2/2); log10 -> 10^m exp((ln 10)^2 s2/2); sqrt -> m^2 + s2;
        1/y -> undefined (the mean of 1/Z does not exist for normal Z), returned as NaN. Both ignore the
        estimation variance of x'b. Undefined (NaN) when there are no residual degrees of freedom.
        """
        mu = self.predict_t(Xc)
        if self.transform == "Nenhuma":
            return mu
        if self.df_resid <= 0:
            return np.full(len(mu), np.nan)
        inv = TRANSFORMS[self.transform][1]
        with np.errstate(all="ignore"):
            if method == "smearing":
                return inv(mu[:, None] + self.resid_t[None, :]).mean(axis=1)
            if method != "normal":
                raise ValueError(method)
            s2 = self.mse
            if self.transform == "ln(y)":
                return np.exp(mu + s2 / 2)
            if self.transform == "log10(y)":
                return 10.0 ** mu * np.exp(np.log(10.0) ** 2 * s2 / 2)
            if self.transform == "raiz(y)":
                return mu ** 2 + s2
            return np.full(len(mu), np.nan)

    def prediction_table(self, Xc: np.ndarray, level: float = 0.95) -> pd.DataFrame:
        """intervals() plus, for a transformed response, both estimates of the conditional mean."""
        out = self.intervals(Xc, level)
        if self.transform != "Nenhuma":
            out["Média (smearing)"] = self.predict_mean(Xc, "smearing")
            out["Média (normal)"] = self.predict_mean(Xc, "normal")
        return out

    def intervals(self, Xc: np.ndarray, level: float = 0.95) -> pd.DataFrame:
        """Previsto = predict() (median if transformed); IC = interval for that same estimand (inv of the interval
        for x'beta); IP = prediction interval for one new observation, valid on the original scale."""
        X = self.design_matrix(Xc)
        mean_t = X @ self.beta[: self.n_pred]
        inv = TRANSFORMS[self.transform][1]
        out = pd.DataFrame({"Previsto": inv(mean_t)})
        if self.df_resid > 0 and self.exact_fit:
            for lab in ("IC", "IP"):
                out[f"{lab} {level:.0%} inf"] = np.nan
                out[f"{lab} {level:.0%} sup"] = np.nan
        elif self.df_resid > 0:
            V = self.xtx_inv[: self.n_pred, : self.n_pred]
            var_fit = np.einsum("ij,jk,ik->i", X, V, X) * self.mse
            tc = stats.t.ppf(0.5 + level / 2, self.df_resid)
            for lab, se in (("IC", np.sqrt(var_fit)), ("IP", np.sqrt(var_fit + self.mse))):
                a, b = inv(mean_t - tc * se), inv(mean_t + tc * se)
                out[f"{lab} {level:.0%} inf"] = np.minimum(a, b)
                out[f"{lab} {level:.0%} sup"] = np.maximum(a, b)
        return out

    def equation_coded(self) -> str:
        parts = []
        for col, b in zip(self.columns, self.beta[: self.n_pred]):
            parts.append(f"{b:.6g}" if col.term is None else f"{b:+.6g}*{col.label}")
        if parts:
            parts[0] = parts[0].lstrip("+")
        return f"{self.lhs} = " + " ".join(parts)

    def actual_equations(self, max_eq: int = 24) -> list[tuple[str, str]]:
        cat_idx = [i for i, f in enumerate(self.factors) if f.is_categorical]
        combos = list(itertools.product(*[range(len(self.factors[i].levels)) for i in cat_idx])) or [()]
        out = []
        zero = (0,) * self.k
        for combo in combos[:max_eq]:
            levels = dict(zip(cat_idx, combo))
            poly: dict = {}
            for col, b in zip(self.columns, self.beta[: self.n_pred]):
                poly = _poly_add(poly, _column_poly(col, self.factors, levels), float(b))
            if self.mixture:
                c = poly.pop(zero, 0.0)
                total = mixture_total(self.factors)
                for i in self.mixture_idx:
                    unit = tuple(1 if m == i else 0 for m in range(self.k))
                    poly[unit] = poly.get(unit, 0.0) + c / total
            title = ", ".join(f"{self.factors[i].name} = {self.factors[i].levels[lv]}" for i, lv in levels.items())
            out.append((title, f"{self.lhs} = " + _format_poly(poly, self.factors)))
        return out

    def residual_table(self) -> pd.DataFrame:
        if self.df_resid > 0 and not self.exact_fit:
            stud = self.resid_t / np.sqrt(self.mse * np.clip(1 - self.leverage, 1e-12, None))
        else:
            stud = np.full(len(self.y), np.nan)
        p = len(self.beta)
        cook = stud ** 2 / p * self.leverage / np.clip(1 - self.leverage, 1e-12, None)
        return pd.DataFrame(
            {
                "Ordem Execução": self.run_order,
                "Observado": self.y,
                "Previsto": TRANSFORMS[self.transform][1](self.fitted_t),
                "Resíduo": self.resid_t,
                "Resíduo studentizado": stud,
                "Alavancagem": self.leverage,
                "Distância de Cook": cook,
            }
        )


# --------------------------------------------------------------------------- #
# Fitting
# --------------------------------------------------------------------------- #
def _lenth(effects: np.ndarray) -> tuple[float, float]:
    """Pseudo standard error and its degrees of freedom (Lenth, 1989)."""
    a = np.abs(effects)
    s0 = 1.5 * np.median(a)
    trimmed = a[a < 2.5 * s0]
    pse = 1.5 * np.median(trimmed) if len(trimmed) else s0
    return float(pse), len(effects) / 3.0


def _col_name(col: Column, factors: list[Factor]) -> str:
    if col.term is None:
        return "Intercepto"
    if degree(col.term) == 1:
        return f"{col.label}: {factors[int(np.argmax(np.abs(col.term)))].name}"
    return col.label


def fit_model(
    Xc: np.ndarray,
    y: np.ndarray,
    terms: list[Term],
    factors: list[Factor],
    response: str = "Y",
    transform: str = "Nenhuma",
    alpha: float = 0.05,
    run_order: np.ndarray | None = None,
    blocks=None,
) -> FitResult:
    Xc = np.asarray(Xc, float)
    y = np.asarray(y, float)
    x_ok = np.all(np.isfinite(Xc), axis=1)
    mask = np.isfinite(y) & x_ok
    warns: list[str] = []
    n_nan, n_inf, n_badx = int(np.isnan(y).sum()), int(np.isinf(y).sum()), int((np.isfinite(y) & ~x_ok).sum())
    if not mask.any():
        raise ValueError(T("Nenhuma corrida tem resposta e fatores numéricos válidos.",
                           "No run has a valid numeric response and factor settings."))
    if n_nan:
        warns.append(T(f"{n_nan} corrida(s) sem resposta foram excluídas da análise.",
                       f"{n_nan} run(s) without a response were excluded from the analysis."))
    if n_inf:
        warns.append(T(f"{n_inf} corrida(s) com resposta infinita (±inf) foram excluídas: verifique os dados.",
                       f"{n_inf} run(s) with an infinite response (±inf) were excluded: check the data."))
    if n_badx:
        warns.append(T(f"{n_badx} corrida(s) com níveis de fator ausentes ou não finitos foram excluídas.",
                       f"{n_badx} run(s) with missing or non-finite factor settings were excluded."))
    Xc, y = Xc[mask], y[mask]
    run_order = np.arange(1, len(y) + 1) if run_order is None else np.asarray(run_order)[mask]
    blocks = None if blocks is None else np.asarray(blocks, object)[mask]
    mixture = is_mixture(factors)
    intercept = not mixture

    fwd = TRANSFORMS[transform][0]
    with np.errstate(all="ignore"):
        y_t = fwd(y)
    if not np.all(np.isfinite(y_t)):
        raise ValueError(T(f"A transformação {transform} não é válida para os dados (valores <= 0?).",
                           f"The {tr(transform)} transform is not valid for these data (values <= 0?)."))

    B, block_labels = block_matrix(blocks)
    if B.size == 0:
        B, block_labels = np.zeros((len(y), 0)), []

    kept, aliased = split_estimable(Xc, terms, factors, intercept, B)
    if aliased:
        warns.append(T("Termos não estimáveis com estes dados (removidos): ",
                       "Terms that cannot be estimated from these data (removed): ")
                     + ", ".join(term_label(t) for t in aliased))
    if not kept:
        raise ValueError(T("Nenhum termo do modelo é estimável com estes dados.",
                           "No model term can be estimated from these data."))

    Xp, groups, columns = model_matrix(Xc, kept, factors, intercept)
    X = np.column_stack([Xp, B])
    n, p = X.shape
    n_pred = Xp.shape[1]
    xtx_inv = np.linalg.pinv(X.T @ X)
    beta = xtx_inv @ X.T @ y_t
    fitted = X @ beta
    resid = y_t - fitted
    sse = float(resid @ resid)
    df_res = n - p
    mse = sse / df_res if df_res > 0 else np.nan
    lev = np.einsum("ij,jk,ik->i", X, xtx_inv, X)
    # Residuals at round-off level: sigma estimate is 0, so t, F, p-values and intervals are undefined.
    rms = np.sqrt(sse / n)
    exact_fit = bool(df_res > 0 and rms <= max(1e-10 * float(np.std(y_t)), 64 * np.finfo(float).eps
                                                * float(np.max(np.abs(y_t)))))
    if df_res > 0 and float(np.ptp(y_t)) == 0:
        warns.append(T("Resposta constante (todas as corridas iguais): não há variação a explicar; R², testes F/t, "
                       "valores-p e intervalos são indefinidos.",
                       "Constant response (every run equal): there is no variation to explain; R², F/t tests, "
                       "p-values and intervals are undefined."))
    elif exact_fit:
        warns.append(T("Ajuste exato: os resíduos são nulos (nível de arredondamento), então o desvio-padrão "
                       "estimado é 0 e testes F/t, valores-p e intervalos são indefinidos.",
                       "Exact fit: the residuals are zero (round-off level), so the estimated standard deviation is "
                       "0 and F/t tests, p-values and intervals are undefined."))

    X0 = np.column_stack([np.ones(n), B])
    r0 = y_t - X0 @ np.linalg.lstsq(X0, y_t, rcond=None)[0]
    sse0 = float(r0 @ r0)
    sst = float(((y_t - y_t.mean()) ** 2).sum())
    ss_blocks = sst - sse0
    ss_model = max(sse0 - sse, 0.0)
    df_blocks = B.shape[1]
    df_model = n_pred - 1

    def hypothesis(C: np.ndarray) -> float:
        b = C @ beta
        S = C @ xtx_inv @ C.T
        return float(b @ np.linalg.pinv(S) @ b)

    def f_test(ss: float, df: int, ms_den=mse, df_den=df_res):
        if df > 0 and df_den > 0 and np.isfinite(ms_den) and ms_den > 0 and not exact_fit:
            F = ss / df / ms_den
            return F, float(stats.f.sf(F, df, df_den))
        return np.nan, np.nan

    # Term tests (Type III / general linear hypotheses)
    term_ss = np.zeros(len(kept))
    term_df = np.array([len(g) for g in groups])
    for i, g in enumerate(groups):
        C = np.zeros((len(g), p))
        C[np.arange(len(g)), g] = 1.0
        term_ss[i] = hypothesis(C)
    lin_idx = [i for i, t in enumerate(kept) if is_linear_mixture_term(t, factors)]
    lin_row = None
    if mixture and len(lin_idx) >= 2:
        cols = [groups[i][0] for i in lin_idx]
        C = np.zeros((len(cols) - 1, p))
        for r, c in enumerate(cols[:-1]):
            C[r, c], C[r, cols[-1]] = 1.0, -1.0
        lin_row = (hypothesis(C), len(cols) - 1)

    term_F = np.full(len(kept), np.nan)
    term_p = np.full(len(kept), np.nan)
    for i in range(len(kept)):
        if i in lin_idx:
            continue
        term_F[i], term_p[i] = f_test(term_ss[i], term_df[i])

    # Column statistics
    inference = df_res > 0 and not exact_fit
    se_col = np.sqrt(np.clip(np.diag(xtx_inv), 0, None) * mse) if inference else np.full(p, np.nan)
    t_col = beta / se_col if inference else np.full(p, np.nan)
    p_col = 2 * stats.t.sf(np.abs(t_col), df_res) if inference else np.full(p, np.nan)

    pareto_idx = [i for i in range(len(kept)) if i not in lin_idx]
    p_method = "t" if inference else "-"
    ref = stats.t.ppf(1 - alpha / 2, df_res) if df_res > 0 else np.nan
    if df_res == 0 and intercept and df_blocks == 0 and all(len(g) == 1 for g in groups) and len(groups) >= 3:
        effects = 2 * beta[1:n_pred]
        pse, d = _lenth(effects)
        if pse > 0:
            t_l = effects / pse
            p_l = 2 * stats.t.sf(np.abs(t_l), d)
            term_p = p_l.copy()
            t_col[1:n_pred], p_col[1:n_pred], se_col[1:n_pred] = t_l, p_l, pse / 2
            ref = stats.t.ppf(1 - alpha / 2, d)
            p_method = "Lenth"
            warns.append(T("Modelo saturado (sem graus de liberdade para o erro). Significância estimada pelo "
                           "método de Lenth. Considere adicionar pontos centrais ou réplicas.",
                           "Saturated model (no degrees of freedom for error). Significance estimated with "
                           "Lenth's method. Consider adding center points or replicates."))
    elif df_res == 0:
        warns.append(T("Modelo saturado: sem graus de liberdade para o erro, não há testes de significância.",
                       "Saturated model: no degrees of freedom for error, so there are no significance tests."))

    pareto_vals = []
    for i in pareto_idx:
        g = groups[i]
        if p_method == "Lenth" or len(g) == 1:
            pareto_vals.append(abs(t_col[g[0]]) if np.isfinite(t_col[g[0]]) else abs(beta[g[0]]))
        elif np.isfinite(term_p[i]):
            pareto_vals.append(float(stats.t.isf(max(term_p[i], 1e-300) / 2, df_res)))
        else:
            pareto_vals.append(np.nan)

    # Pure error / lack of fit
    keys = ["|".join(f"{v:.6f}" for v in r) + ("" if blocks is None else f"#{b}") for r, b in
            zip(Xc, blocks if blocks is not None else [None] * n)]
    grp = pd.Series(y_t).groupby(np.array(keys))
    ss_pe = float(grp.apply(lambda s: ((s - s.mean()) ** 2).sum()).sum())
    df_pe = n - grp.ngroups
    df_lof = df_res - df_pe

    rows = []
    if df_blocks:
        F_b, p_b = f_test(ss_blocks, df_blocks)
        rows.append({"Fonte": "Blocos", "SQ": ss_blocks, "GL": df_blocks, "QM": ss_blocks / df_blocks,
                     "F": F_b, "p-valor": p_b})
    F_m, p_m = f_test(ss_model, df_model)
    rows.append({"Fonte": "Modelo", "SQ": ss_model, "GL": df_model, "QM": ss_model / df_model if df_model else np.nan,
                 "F": F_m, "p-valor": p_m})
    if lin_row is not None:
        F_l, p_l_ = f_test(*lin_row)
        rows.append({"Fonte": "Mistura linear", "SQ": lin_row[0], "GL": lin_row[1], "QM": lin_row[0] / lin_row[1],
                     "F": F_l, "p-valor": p_l_})
    for i, t in enumerate(kept):
        if i in lin_idx:
            continue
        rows.append({"Fonte": term_display(t, factors), "SQ": term_ss[i], "GL": int(term_df[i]),
                     "QM": term_ss[i] / term_df[i], "F": term_F[i], "p-valor": term_p[i]})
    rows.append({"Fonte": "Resíduo", "SQ": sse, "GL": df_res, "QM": mse, "F": np.nan, "p-valor": np.nan})
    if df_pe > 0 and df_lof > 0:
        ms_pe = ss_pe / df_pe
        F_lof, p_lof = f_test(sse - ss_pe, df_lof, ms_pe, df_pe)
        rows.append({"Fonte": "  Falta de ajuste", "SQ": sse - ss_pe, "GL": df_lof, "QM": (sse - ss_pe) / df_lof,
                     "F": F_lof, "p-valor": p_lof})
        rows.append({"Fonte": "  Erro puro", "SQ": ss_pe, "GL": df_pe, "QM": ms_pe, "F": np.nan, "p-valor": np.nan})
    rows.append({"Fonte": "Total (corrigido)", "SQ": sst, "GL": n - 1, "QM": np.nan, "F": np.nan, "p-valor": np.nan})
    anova = pd.DataFrame(rows)
    anova["Significativo?"] = np.where(anova["p-valor"].isna(), "",
                                       np.where(anova["p-valor"] < alpha, "Sim", "Não"))

    # VIF (process models only: mixture columns are collinear by construction)
    vif = np.full(p, np.nan)
    if not mixture and n_pred > 2:
        Z = X[:, 1:n_pred]
        if np.all(Z.std(axis=0) > 0):
            try:
                vif[1:n_pred] = np.diag(np.linalg.inv(np.corrcoef(Z, rowvar=False)))
            except np.linalg.LinAlgError:
                pass
    elif not mixture and n_pred == 2:
        vif[1] = 1.0

    lin_cols = {groups[i][0] for i in lin_idx}
    names = [_col_name(c, factors) for c in columns] + block_labels
    # Block coefficients keep t/p (categorical nuisance). Mixture linear cols and intercept stay without p.
    show_t = np.array([np.nan if j in lin_cols else t_col[j] for j in range(p)])
    show_p = np.array([np.nan if (j in lin_cols or (intercept and j == 0)) else p_col[j]
                       for j in range(p)])
    coef_table = pd.DataFrame({
        "Termo": names,
        "Coeficiente": beta,
        "Erro padrão": se_col,
        "t": show_t,
        "p-valor": show_p,
        "VIF": vif,
    })
    if df_res > 0:
        tc = stats.t.ppf(1 - alpha / 2, df_res)
        coef_table.insert(3, f"IC {1 - alpha:.0%} inf", beta - tc * se_col)
        coef_table.insert(4, f"IC {1 - alpha:.0%} sup", beta + tc * se_col)

    denom = ss_model + sse
    r2 = ss_model / denom if denom > 0 else np.nan
    r2adj = 1 - (sse / df_res) / (denom / (df_model + df_res)) if df_res > 0 and denom > 0 else np.nan
    if np.all(lev < 1 - 1e-8):
        press = float(np.sum((resid / (1 - lev)) ** 2))
        r2pred = 1 - press / denom if denom > 0 else np.nan
    else:
        press, r2pred = np.nan, np.nan
    # A constant response has no variation to explain. A round-off gap between the
    # null-model and full-model sums of squares would otherwise report R² = 1.
    if float(np.ptp(y_t)) == 0.0:
        r2 = r2adj = r2pred = np.nan
        press = np.nan
    sd_res = np.sqrt(mse) if df_res > 0 else np.nan
    adeq = (fitted.max() - fitted.min()) / np.sqrt(p * mse / n) if df_res > 0 and mse > 0 else np.nan
    st = {
        "R²": r2,
        "R² ajustado": r2adj,
        "R² predito": r2pred,
        "Precisão adequada": adeq,
        "Desvio padrão": sd_res,
        "Média": float(y_t.mean()),
        "CV %": 100 * sd_res / abs(y_t.mean()) if y_t.mean() != 0 else np.nan,
        "PRESS": press,
        "Corridas usadas": n,
        "Coeficientes no modelo": p,
        "GL do resíduo": df_res,
        "Breusch-Pagan (p)": breusch_pagan(resid, X)[1] if inference else np.nan,
    }
    if np.isfinite(st["Breusch-Pagan (p)"]) and st["Breusch-Pagan (p)"] < alpha:
        warns.append(T(f"Variância dos resíduos não constante (Breusch-Pagan/Koenker, p = {st['Breusch-Pagan (p)']:.4f}"
                       "): erros-padrão, testes e intervalos podem estar incorretos. Considere uma transformação "
                       "(veja Box-Cox).",
                       f"Non-constant residual variance (Breusch-Pagan/Koenker, p = {st['Breusch-Pagan (p)']:.4f}): "
                       "standard errors, tests and intervals may be wrong. Consider a transform (see Box-Cox)."))

    if df_res > 0 and np.isfinite(p_m) and p_m >= alpha:
        warns.append(T(f"O modelo NÃO é significativo (p = {p_m:.4f}).", f"The model is NOT significant (p = {p_m:.4f})."))
    lof = anova[anova["Fonte"] == "  Falta de ajuste"]
    if len(lof) and lof["p-valor"].iloc[0] < alpha:
        p_lof = lof["p-valor"].iloc[0]
        warns.append(T(f"Falta de ajuste significativa (p = {p_lof:.4f}): o modelo pode não descrever bem a "
                       "curvatura. Tente um modelo de ordem maior ou uma transformação.",
                       f"Significant lack of fit (p = {p_lof:.4f}): the model may not describe the curvature "
                       "well. Try a higher-order model or a transform."))
    if np.isfinite(r2pred) and np.isfinite(r2adj) and r2adj - r2pred > 0.2:
        warns.append(T("R² predito está mais de 0,2 abaixo do R² ajustado: possível excesso de termos ou outliers.",
                       "Predicted R² is more than 0.2 below adjusted R²: possibly too many terms or outliers."))
    if np.isfinite(r2pred) and r2pred < 0:
        warns.append(T("R² predito negativo: a média geral prevê melhor que o modelo.",
                       "Negative predicted R²: the overall mean predicts better than the model."))
    if np.isfinite(adeq) and adeq < 4:
        warns.append(T(f"Precisão adequada = {adeq:.2f} (< 4): sinal fraco em relação ao ruído.",
                       f"Adequate precision = {adeq:.2f} (< 4): weak signal compared with the noise."))
    if np.any(vif[np.isfinite(vif)] > 10):
        warns.append(T("Há termos com VIF > 10 (multicolinearidade).", "Some terms have VIF > 10 (multicollinearity)."))

    return FitResult(
        response=response, factors=factors, terms=kept, aliased=aliased, transform=transform, alpha=alpha,
        intercept=intercept, columns=columns, block_labels=block_labels, beta=beta, xtx_inv=xtx_inv, mse=mse,
        df_resid=df_res, Xc=Xc, y=y, y_t=y_t, fitted_t=fitted, resid_t=resid, leverage=lev,
        run_order=run_order, blocks=blocks, term_p=term_p, col_p=p_col[:n_pred], p_method=p_method,
        anova=anova, coef_table=coef_table, stats=st,
        pareto_names=[term_display(kept[i], factors) for i in pareto_idx],
        pareto_values=np.array(pareto_vals, float), pareto_ref=float(ref) if np.isfinite(ref) else np.nan,
        warnings=warns, exact_fit=exact_fit,
    )


def breusch_pagan(resid: np.ndarray, X: np.ndarray) -> tuple[float, float]:
    """Koenker's studentized Breusch-Pagan test: LM = n R^2 of e^2 regressed on the model columns X (which contain
    the constant, explicitly or through the Scheffé mixture terms); LM ~ chi2(rank(X) - 1). Returns (LM, p)."""
    u = resid ** 2
    n = len(u)
    r = numerical_rank(X)
    sst = float(((u - u.mean()) ** 2).sum())
    if r < 2 or n <= r or sst <= 0:
        return np.nan, np.nan
    fitted = X @ np.linalg.lstsq(X, u, rcond=None)[0]
    lm = n * (1 - float(((u - fitted) ** 2).sum()) / sst)
    return lm, float(stats.chi2.sf(lm, r - 1))


def reduce_model(Xc, y, terms, factors, transform="Nenhuma", alpha=0.05, blocks=None) -> list[Term]:
    """Backward elimination of non-significant terms, preserving model hierarchy."""
    fit = fit_model(Xc, y, terms, factors, transform=transform, alpha=alpha, blocks=blocks)
    while True:
        if fit.p_method == "-":
            break
        candidates = [
            (pv, t) for t, pv in zip(fit.terms, fit.term_p)
            if np.isfinite(pv) and pv > alpha and not is_linear_mixture_term(t, factors)
            and not any(is_parent(t, u) for u in fit.terms)
        ]
        if not candidates or len(fit.terms) <= 1:
            break
        worst = max(candidates, key=lambda c: c[0])[1]
        fit = fit_model(Xc, y, [t for t in fit.terms if t != worst], factors, transform=transform, alpha=alpha,
                        blocks=blocks)
    return fit.terms


BOX_COX_TRANSFORMS = {1.0: "Nenhuma", 0.5: "raiz(y)", 0.0: "ln(y)", -1.0: "1/y"}
_TRANSFORM_LAMBDA = {"Nenhuma": 1.0, "raiz(y)": 0.5, "ln(y)": 0.0, "log10(y)": 0.0, "1/y": -1.0}


def box_cox(fit: FitResult, lambdas: np.ndarray | None = None) -> dict | None:
    """Box-Cox analysis of the fitted model: ln(SSE) of the scaled power transform for each lambda.

    Returns None when the response has values <= 0 or there are no residual degrees of freedom."""
    y = fit.y
    if np.any(y <= 0) or fit.df_resid <= 0:
        return None
    lambdas = np.round(np.linspace(-3, 3, 121), 6) if lambdas is None else np.asarray(lambdas, float)
    B, _ = block_matrix(fit.blocks)
    X = fit.design_matrix(fit.Xc)
    if B.size:
        X = np.column_stack([X, B])
    gm = float(np.exp(np.mean(np.log(y))))
    ln_sse = np.empty(len(lambdas))
    for n, lam in enumerate(lambdas):
        z = gm * np.log(y) if abs(lam) < 1e-9 else (y ** lam - 1) / (lam * gm ** (lam - 1))
        r = z - X @ np.linalg.lstsq(X, z, rcond=None)[0]
        ln_sse[n] = np.log(max(float(r @ r), 1e-300))
    i = int(np.argmin(ln_sse))
    df = fit.df_resid
    limit = ln_sse[i] + np.log(1 + stats.t.ppf(1 - fit.alpha / 2, df) ** 2 / df)
    inside = lambdas[ln_sse <= limit]
    lo, hi = float(inside.min()), float(inside.max())
    ok = [lam for lam in BOX_COX_TRANSFORMS if lo <= lam <= hi]
    rec = 1.0 if 1.0 in ok else (min(ok, key=lambda v: abs(v - lambdas[i])) if ok else
                                 min(BOX_COX_TRANSFORMS, key=lambda v: abs(v - lambdas[i])))
    return {"lambdas": lambdas, "ln_sse": ln_sse, "best": float(lambdas[i]), "low": lo, "high": hi,
            "limit": float(limit), "current": _TRANSFORM_LAMBDA.get(fit.transform, 1.0),
            "recommended": BOX_COX_TRANSFORMS[rec], "recommended_lambda": rec}


def report_tables(fit: FitResult) -> dict[str, pd.DataFrame]:
    eqs = [(T("Codificada", "Coded") + (T(" (pseudo-componentes)", " (pseudo-components)") if fit.mixture
                                        else T(" (-1 a +1)", " (-1 to +1)")), fit.equation_coded())]
    eqs += [(T("Unidades reais", "Actual units") + (f" - {title}" if title else ""), eq)
            for title, eq in fit.actual_equations()]
    st = pd.DataFrame({"Estatística": list(fit.stats), "Valor": list(fit.stats.values())})
    return {
        "Estatísticas": st,
        "ANOVA": fit.anova,
        "Coeficientes": fit.coef_table,
        "Equações": pd.DataFrame(eqs, columns=["Tipo", "Equação"]),
        "Resíduos": fit.residual_table(),
    }


def term_pvalues(
    fit: FitResult,
    *,
    include_block: bool = False,
    include_intercept: bool = False,
) -> dict[str, float]:
    """Map term label → p-value from the coefficient table (finite p only)."""
    out: dict[str, float] = {}
    if fit.coef_table is None or "Termo" not in fit.coef_table.columns:
        return out
    for _, r in fit.coef_table.iterrows():
        term = str(r["Termo"])
        if not include_intercept and term in ("Intercepto", "Intercept"):
            continue
        if not include_block and term.startswith("Bloco"):
            continue
        p = r.get("p-valor")
        if pd.notna(p) and np.isfinite(float(p)):
            out[term] = float(p)
    return out


def significance_matrix(
    fits: dict[str, FitResult],
    *,
    alpha: float = 0.05,
    include_block: bool = False,
    significant_only: bool = True,
) -> tuple[list[str], list[str], np.ndarray]:
    """Build responses × terms matrix of p-values for a cross-response heatmap.

    Returns ``(responses, terms, P)`` where ``P[i, j]`` is the p-value (NaN if absent /
    not significant when ``significant_only``). Applicable whenever ≥2 fits expose
    finite term p-values (factorial, RSM, mixture, combined, with or without blocks).
    """
    per: dict[str, dict[str, float]] = {}
    all_terms: set[str] = set()
    for name, fit in fits.items():
        d = term_pvalues(fit, include_block=include_block)
        if significant_only:
            d = {t: p for t, p in d.items() if p < alpha}
        per[name] = d
        all_terms |= set(d)
    responses = [n for n in fits if per.get(n)]
    terms = sorted(all_terms)
    if not responses or not terms:
        return [], [], np.zeros((0, 0))
    P = np.full((len(responses), len(terms)), np.nan)
    for i, resp in enumerate(responses):
        for j, term in enumerate(terms):
            if term in per[resp]:
                P[i, j] = per[resp][term]
    return responses, terms, P
