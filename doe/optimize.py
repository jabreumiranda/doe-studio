"""Numerical optimization of fitted models with the Derringer-Suich desirability function."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import optimize

from .analysis import FitResult
from .designs import Factor, coded_to_frame, frame_to_coded, is_mixture, mixture_idx
from .i18n import T
from .mixture import extreme_vertices

GOALS = {
    "Maximizar": "max",
    "Minimizar": "min",
    "Alvo": "target",
    "Dentro da faixa": "range",
    "Nenhum": "none",
}


@dataclass
class Goal:
    kind: str
    low: float
    high: float
    target: float | None = None
    weight: float = 1.0
    importance: float = 1.0


def individual_desirability(y: np.ndarray, g: Goal) -> np.ndarray:
    y = np.asarray(y, float)
    L, H, w = g.low, g.high, g.weight
    span = max(H - L, 1e-300)
    if g.kind == "max":
        d = np.clip((y - L) / span, 0, 1) ** w
    elif g.kind == "min":
        d = np.clip((H - y) / span, 0, 1) ** w
    elif g.kind == "target":
        T = L + span / 2 if g.target is None else g.target
        below = np.clip((y - L) / max(T - L, 1e-300), 0, 1)
        above = np.clip((H - y) / max(H - T, 1e-300), 0, 1)
        d = np.where(y <= T, below, above) ** w
    elif g.kind == "range":
        # Tiny absolute tolerance so a bound sitting at exactly H/L is not flipped by float noise.
        # (Does not relax genuine out-of-range predictions — order ~1e-10 of the limit scale.)
        tol = 1e-10 * max(1.0, abs(L), abs(H), span)
        d = ((y >= L - tol) & (y <= H + tol)).astype(float)
    else:
        d = np.ones_like(y)
    return np.where(np.isfinite(d), d, 0.0)


def overall_desirability(fits: dict[str, FitResult], goals: dict[str, Goal], Xc: np.ndarray) -> tuple[np.ndarray, dict]:
    Xc = np.atleast_2d(Xc)
    num = np.zeros(len(Xc))
    den = 0.0
    parts = {}
    for name, g in goals.items():
        if g.kind == "none" or name not in fits:
            continue
        d = individual_desirability(fits[name].predict(Xc), g)
        parts[name] = d
        with np.errstate(divide="ignore"):
            num += g.importance * np.log(d)
        den += g.importance
    if den == 0:
        return np.ones(len(Xc)), parts
    return np.exp(num / den), parts


GUIDE_FLOOR = 1e-6


def limit_violation(y: np.ndarray, g: Goal) -> np.ndarray:
    """Distance from y to the region where d > 0, in units of (high - low); 0 inside it, NaN if y is not finite."""
    y = np.asarray(y, float)
    span = max(g.high - g.low, 1e-300)
    if g.kind == "max":
        v = (g.low - y) / span
    elif g.kind == "min":
        v = (y - g.high) / span
    elif g.kind in ("target", "range"):
        v = np.maximum(g.low - y, y - g.high) / span
    else:
        v = np.zeros_like(y)
    return np.maximum(v, 0.0)


def guided_log_desirability(fits: dict[str, FitResult], goals: dict[str, Goal], Xc: np.ndarray) -> np.ndarray:
    """Search objective only (never reported): log of a continuous surrogate of D.

    Where d > 0 the surrogate is GUIDE_FLOOR + (1 - GUIDE_FLOOR) d; where d = 0 it is GUIDE_FLOOR * exp(-violation),
    so it keeps decreasing with the distance to the acceptable limits instead of being flat. It is monotone in the
    original D among feasible points and always below it outside the feasible region. Worked in log scale so that
    narrow ranges (large normalized distances) do not underflow to a flat zero.
    """
    Xc = np.atleast_2d(Xc)
    num = np.zeros(len(Xc))
    den = 0.0
    for name, g in goals.items():
        if g.kind == "none" or name not in fits:
            continue
        y = fits[name].predict(Xc)
        d = individual_desirability(y, g)
        v = limit_violation(y, g)
        with np.errstate(divide="ignore", invalid="ignore"):
            inside = np.log(GUIDE_FLOOR + (1 - GUIDE_FLOOR) * d)
            logd = np.where(v > 0, np.log(GUIDE_FLOOR) - v, inside)
        num += g.importance * np.where(np.isfinite(y) & np.isfinite(logd), logd, -1e12)
        den += g.importance
    return num / den if den else np.zeros(len(Xc))


def experimental_search_bounds(
    coded_lo: np.ndarray,
    coded_hi: np.ndarray,
    *,
    use_full_region: bool,
) -> tuple[np.ndarray, np.ndarray]:
    """Coded search box from the observed experimental range (`FitResult.coded_range`).

    - ``use_full_region=True``: search the full observed coded extent (may exceed ±1 for CCD axials).
    - ``use_full_region=False``: intersect that extent with the conventional [-1, +1] cube.

    Does **not** change fitted models, predictions, goals, or the desirability function — only the
    optimization domain. For designs whose observed coded range already lies in [-1, +1] (e.g. BBD),
    both modes return the same bounds.
    """
    lo = np.asarray(coded_lo, float).copy()
    hi = np.asarray(coded_hi, float).copy()
    if use_full_region:
        return lo, hi
    return np.maximum(lo, -1.0), np.minimum(hi, 1.0)


def _beyond(fits: dict[str, FitResult], goals: dict[str, Goal], X: np.ndarray) -> np.ndarray:
    """Tie-breaker for solutions with the same D: how far max/min goals go past their limits."""
    score = np.zeros(len(X))
    for name, g in goals.items():
        if name not in fits or g.kind not in ("max", "min"):
            continue
        y = fits[name].predict(X)
        span = max(g.high - g.low, 1e-300)
        score += g.importance * ((y - g.low) if g.kind == "max" else (g.high - y)) / span
    return np.nan_to_num(score, nan=-np.inf)


def _rank_indices(fits: dict[str, FitResult], goals: dict[str, Goal], C: np.ndarray,
                  D: np.ndarray, G: np.ndarray) -> np.ndarray:
    """Best → worst: overall D (importance-weighted), then search surrogate, then max/min stretch."""
    return np.lexsort((-_beyond(fits, goals, C), -np.round(G, 9), -np.round(D, 9)))


def _select_solutions(order: np.ndarray, C: np.ndarray, n_solutions: int,
                      min_sep: float = 0.02) -> list[int]:
    """Pick up to ``n_solutions`` distinct coded points, preferring higher-ranked ones.

    First pass enforces coded separation ``min_sep``; if fewer than requested remain, fill with the
    next-best candidates (relaxing uniqueness) so the table has as many as the search pool allows,
    never more than ``n_solutions``.
    """
    n_solutions = max(1, int(n_solutions))
    chosen: list[int] = []
    for i in order:
        if all(np.max(np.abs(C[i] - C[j])) > min_sep for j in chosen):
            chosen.append(int(i))
        if len(chosen) >= n_solutions:
            return chosen
    # Fill remaining slots with next-best unused points (same D ranking; may be closer in factor space).
    seen = set(chosen)
    for i in order:
        if int(i) in seen:
            continue
        chosen.append(int(i))
        seen.add(int(i))
        if len(chosen) >= n_solutions:
            break
    return chosen


def _box_global(score, lower, upper, rng, n_samples, n_local=15) -> np.ndarray:
    """score(X) -> array to maximize (batch). Random samples + vectorized differential evolution; returns the
    differential-evolution optimum followed by the best n_local samples (starting points for _box_polish)."""
    free = upper - lower > 1e-12
    dim = int(free.sum())
    if dim == 0:
        return lower[None, :].copy()
    lo, hi = lower[free], upper[free]

    def full(z):
        z = np.atleast_2d(z)
        X = np.tile(lower, (len(z), 1))
        X[:, free] = z
        return X

    samples = np.vstack([lo + (hi - lo) * rng.random((n_samples, dim)), (lo + hi) / 2])
    order = np.argsort(-score(full(samples)))
    init = samples[order[: max(5, min(15, 5 * dim))]]
    starts = samples[order[:max(n_local, 1)]]
    if len(init) >= 5:
        de = optimize.differential_evolution(lambda Z: -score(full(Z.T)), list(zip(lo, hi)), init=init,
                                             vectorized=True, updating="deferred", seed=int(rng.integers(1 << 31)),
                                             tol=1e-10, maxiter=300, polish=False)
        starts = np.vstack([de.x, starts])
    return full(starts)


def _box_polish(score, lower, upper, starts) -> list[np.ndarray]:
    """Bounded Powell local search from each starting point (full coded vectors)."""
    free = upper - lower > 1e-12
    if not free.any():
        return []
    lo, hi = lower[free], upper[free]

    def obj(z):
        x = lower.copy()
        x[free] = z
        return -float(score(x[None, :])[0])

    out = []
    for x0 in starts:
        res = optimize.minimize(obj, x0[free], method="Powell", bounds=list(zip(lo, hi)),
                                options={"xtol": 1e-8, "ftol": 1e-12})
        x = lower.copy()
        x[free] = np.clip(res.x, lo, hi)
        out.append(x)
    return out


def _mixture_candidates(score, lower, upper, mix, rng, n_samples, n_local=15) -> list[np.ndarray]:
    """Mixture components (indices mix) sum to 1; the other factors stay inside [lower, upper]."""
    V = extreme_vertices(lower[mix], upper[mix])
    if len(V) == 0:
        raise ValueError(T("Os limites dos componentes não permitem nenhuma mistura.",
                           "The component limits do not allow any blend."))
    W = rng.dirichlet(np.ones(len(V)), n_samples)
    blends = np.vstack([W @ V, V, V.mean(axis=0)])
    samples = np.tile((lower + upper) / 2, (len(blends), 1))
    samples[:, mix] = blends
    proc = [i for i in range(len(lower)) if i not in mix and upper[i] > lower[i]]
    if proc:
        samples[: len(W), proc] = lower[proc] + (upper - lower)[proc] * rng.random((len(W), len(proc)))
    order = np.argsort(-score(samples))[:n_local]

    free = upper - lower > 1e-12
    mix_free = np.isin(np.flatnonzero(free), mix)
    fixed_mix = float(sum(lower[i] for i in mix if not free[i]))

    def full(z):
        x = lower.copy()
        x[free] = z
        return x

    cons = [{"type": "eq", "fun": lambda z: np.sum(z[mix_free]) + fixed_mix - 1.0}]
    bounds = list(zip(lower[free], upper[free]))
    out = [samples[order[0]]]
    for x0 in samples[order]:
        res = optimize.minimize(lambda z: -float(score(full(z)[None, :])[0]), x0[free], method="SLSQP",
                                bounds=bounds, constraints=cons,
                                options={"ftol": 1e-10, "maxiter": 300})
        x = np.clip(full(res.x), lower, upper)
        if abs(x[mix].sum() - 1) < 1e-6:
            out.append(x)
    return out


EXHAUSTIVE_LIMIT = 256
SCREEN_LIMIT = 100_000
N_SCREEN = 64
MAX_OPTIMIZED = 64
MAX_POLISHED = 8


@dataclass
class SearchReport:
    """How the optimum was searched and whether it satisfies every goal limit (D > 0)."""
    feasible: bool
    message: str
    seed: int
    categorical_search: str  # "none", "exhaustive", "screened" or "sampled"
    n_combinations: int
    n_combinations_optimized: int
    n_combinations_screened: int
    n_candidates: int
    n_rejected: int
    global_categorical_guarantee: bool
    parameters: dict = field(default_factory=dict)


def _screen_points(lower, upper, cat, mix, rng, n) -> np.ndarray:
    """Points shared by every categorical combination during screening (categorical columns filled later)."""
    X = np.tile((lower + upper) / 2, (n, 1))
    other = [i for i in range(len(lower)) if i not in cat and i not in mix and upper[i] > lower[i]]
    X[:, other] = lower[other] + (upper - lower)[other] * rng.random((n, len(other)))
    if mix:
        V = extreme_vertices(lower[mix], upper[mix])
        if len(V) == 0:
            raise ValueError(T("Os limites dos componentes não permitem nenhuma mistura.",
                               "The component limits do not allow any blend."))
        X[:, mix] = np.vstack([V, rng.dirichlet(np.ones(len(V)), max(n - len(V), 0)) @ V])[:n]
    return X


def _is_valid(X, lower, upper, cat, choices, mix, tol=1e-7) -> np.ndarray:
    """Every candidate must respect the factor bounds, allowed categorical levels and the mixture total."""
    num = [i for i in range(X.shape[1]) if i not in cat]
    ok = np.all(np.isfinite(X), axis=1)
    ok &= np.all(X[:, num] >= lower[num] - tol, axis=1) & np.all(X[:, num] <= upper[num] + tol, axis=1)
    for i, allowed in zip(cat, choices):
        ok &= np.isin(X[:, i], np.asarray(allowed, float))
    if mix:
        ok &= np.abs(X[:, mix].sum(axis=1) - 1) < 1e-6
    return ok


ESTIMANDS = ("median", "smearing", "normal")


class _MeanView:
    """A fit whose predict() returns the conditional mean (FitResult.predict_mean) instead of the median."""

    def __init__(self, fit: FitResult, method: str):
        self.fit, self.method, self.factors = fit, method, fit.factors

    def predict(self, Xc):
        return self.fit.predict_mean(np.atleast_2d(Xc), self.method)


DEFAULT_N_SOLUTIONS = 100


def optimize_desirability_report(
    fits: dict[str, FitResult],
    goals: dict[str, Goal],
    lower: np.ndarray,
    upper: np.ndarray,
    n_solutions: int = DEFAULT_N_SOLUTIONS,
    seed: int = 0,
    cat_levels: dict[int, list[int]] | None = None,
    estimand: str = "median",
) -> tuple[pd.DataFrame, np.ndarray, SearchReport]:
    """Finds the settings with the highest overall desirability D (Derringer-Suich).

    lower/upper are coded bounds (pseudo-components for mixtures). Numeric factors with lower == upper are held
    fixed. cat_levels restricts the levels tried for each categorical factor (all levels by default).

    The search maximizes a continuous surrogate (guided_log_desirability) so that it is attracted towards the
    acceptable limits even where D = 0; every candidate is then checked against the constraints and ranked by the
    original D — which already weights each response by its **importance** (ties: surrogate, then how far max/min
    goals go past their limits). Returns up to ``n_solutions`` rows (default 100); if fewer distinct candidates
    exist, returns as many as the search pool allows.
    Categorical combinations are all searched (random samples + differential evolution, Powell polish for the best
    MAX_POLISHED) when there are at most EXHAUSTIVE_LIMIT of them; otherwise they are screened on shared random
    points and only the best MAX_OPTIMIZED are searched, so the global categorical optimum is not guaranteed.
    For transformed responses, estimand selects what the goals refer to: "median" (FitResult.predict, default),
    or the conditional mean ("smearing" or "normal", see FitResult.predict_mean).
    Returns the solution table (real units), the coded solutions (best first) and a SearchReport.
    """
    if estimand not in ESTIMANDS:
        raise ValueError(estimand)
    n_solutions = max(1, int(n_solutions))
    if estimand != "median":
        fits = {n: f if f.transform == "Nenhuma" else _MeanView(f, estimand) for n, f in fits.items()}
    lower = np.asarray(lower, float)
    upper = np.asarray(upper, float)
    if not any(g.kind != "none" for g in goals.values()):
        raise ValueError(T("Defina um objetivo para pelo menos uma resposta.", "Set a goal for at least one response."))
    factors = next(iter(fits.values())).factors
    rng = np.random.default_rng(seed)

    def score(X):
        return guided_log_desirability(fits, goals, X)

    mix = mixture_idx(factors) if is_mixture(factors) else []
    cat = [i for i, f in enumerate(factors) if f.is_categorical]
    cat_levels = cat_levels or {}
    choices = [list(cat_levels.get(i) or range(len(factors[i].levels))) for i in cat]
    n_total = int(np.prod([len(c) for c in choices])) if cat else 1
    continuous = bool(mix) or any(upper[i] > lower[i] for i in range(len(lower)) if i not in cat)

    n_screened = 0
    if not cat:
        mode, combos = "none", [()]
    elif n_total <= EXHAUSTIVE_LIMIT:
        mode, combos = "exhaustive", list(itertools.product(*choices))
    else:
        if n_total <= SCREEN_LIMIT:
            mode, pool = "screened", np.array(list(itertools.product(*choices)), float)
        else:
            mode = "sampled"
            pool = np.unique(np.column_stack([rng.choice(c, SCREEN_LIMIT) for c in choices]).astype(float), axis=0)
        P = _screen_points(lower, upper, cat, mix, rng, N_SCREEN if continuous else 1)
        best = np.empty(len(pool))
        step = max(1, 200_000 // len(P))
        for s in range(0, len(pool), step):
            block = pool[s:s + step]
            X = np.repeat(P[None, :, :], len(block), axis=0)
            X[:, :, cat] = block[:, None, :]
            best[s:s + step] = score(X.reshape(-1, len(lower))).reshape(len(block), len(P)).max(axis=1)
        n_screened = len(pool)
        keep = np.argsort(-best, kind="stable")[:MAX_OPTIMIZED]
        combos = [tuple(int(v) for v in pool[k]) for k in keep]
        if not continuous and mode == "screened":
            mode = "exhaustive"  # every combination was evaluated exactly at its single point

    # Keep a wide scored cloud so we can return/rank up to n_solutions; polish stays modest (speed).
    n_samples = max(800, 6000 // len(combos), min(n_solutions, 100) * 20)
    base_local = 15 if len(combos) <= 4 else max(3, 60 // len(combos))
    n_local = max(base_local, min(n_solutions, 120))  # cloud size for the ranked table
    n_polish = base_local  # local refinement of the best starts only
    candidates: list[np.ndarray] = []
    staged = []
    for combo in combos:
        lo, hi = lower.copy(), upper.copy()
        for i, lv in zip(cat, combo):
            lo[i] = hi[i] = lv
        if mix:
            candidates += _mixture_candidates(score, lo, hi, mix, rng, n_samples, n_local)
        else:
            starts = _box_global(score, lo, hi, rng, n_samples, n_local)
            staged.append((float(score(starts).max()), lo, hi, starts))
            candidates += list(starts)
    for _, lo, hi, starts in sorted(staged, key=lambda s: -s[0])[:MAX_POLISHED]:
        candidates += _box_polish(score, lo, hi, starts[:n_polish])

    C = np.array(candidates)
    valid = _is_valid(C, lower, upper, cat, choices, mix)
    n_rejected = int((~valid).sum())
    C = C[valid]
    if len(C) == 0:
        raise ValueError(T("Nenhum candidato respeita as restrições dos fatores.",
                           "No candidate satisfies the factor constraints."))
    # Drop near-duplicate coded points so the ranked table is not padded with clones.
    _, uniq = np.unique(np.round(C, 8), axis=0, return_index=True)
    C = C[np.sort(uniq)]
    D, parts = overall_desirability(fits, goals, C)
    G = score(C)
    order = _rank_indices(fits, goals, C, D, G)
    chosen = _select_solutions(order, C, n_solutions)

    out = coded_to_frame(C[chosen], factors)
    for name, fit in fits.items():
        out[name] = fit.predict(C[chosen])
    for name, d in parts.items():
        out[f"d({name})"] = d[chosen]
    out["Desejabilidade"] = D[chosen]
    out["Viável?"] = D[chosen] > 0
    out.insert(0, "Solução", np.arange(1, len(chosen) + 1))

    feasible = bool(D[chosen[0]] > 0)
    if feasible:
        message = T(f"Solução viável encontrada (D = {D[chosen[0]]:.4g}).",
                    f"Feasible solution found (D = {D[chosen[0]]:.4g}).")
    else:
        best = C[chosen[:1]]
        gaps = []
        for name, g in goals.items():
            if g.kind == "none" or name not in fits:
                continue
            y = float(fits[name].predict(best)[0])
            if individual_desirability(np.array([y]), g)[0] <= 0:
                gaps.append(f"{name} = {y:.4g} [{g.low:.4g}, {g.high:.4g}]")
        message = T("Nenhuma solução viável: D = 0 em todos os candidatos avaliados. Na aproximação mais próxima, "
                    "fora dos limites: " + "; ".join(gaps) + ". Revise os limites ou a região de busca.",
                    "No feasible solution: D = 0 for every candidate evaluated. At the closest approximation, out of "
                    "limits: " + "; ".join(gaps) + ". Revise the limits or the search region.")
    if len(chosen) < n_solutions:
        message += " " + T(
            f"Retornadas {len(chosen)} de até {n_solutions} soluções pedidas (máximo disponível nesta busca).",
            f"Returned {len(chosen)} of up to {n_solutions} requested solutions (maximum available in this search).")
    if mode in ("screened", "sampled"):
        message += " " + T(
            f"Busca categórica parcial: {n_screened} de {n_total} combinações triadas, {len(combos)} otimizadas; "
            "o ótimo global não é garantido.",
            f"Partial categorical search: {n_screened} of {n_total} combinations screened, {len(combos)} "
            "optimized; the global optimum is not guaranteed.")
    report = SearchReport(
        feasible=feasible, message=message, seed=seed, categorical_search=mode, n_combinations=n_total,
        n_combinations_optimized=len(combos), n_combinations_screened=n_screened, n_candidates=len(C),
        n_rejected=n_rejected, global_categorical_guarantee=mode in ("none", "exhaustive"),
        parameters={"n_samples": n_samples, "n_local": n_local, "n_solutions": n_solutions,
                    "n_returned": len(chosen), "exhaustive_limit": EXHAUSTIVE_LIMIT,
                    "screen_limit": SCREEN_LIMIT, "n_screen": N_SCREEN, "max_optimized": MAX_OPTIMIZED,
                    "max_polished": MAX_POLISHED, "guide_floor": GUIDE_FLOOR, "estimand": estimand})
    return out, C[chosen], report


def optimize_desirability(fits, goals, lower, upper, n_solutions=DEFAULT_N_SOLUTIONS, seed=0,
                          cat_levels=None, estimand="median"):
    """Same as optimize_desirability_report without the report: (solution table, coded solutions)."""
    out, coded, _ = optimize_desirability_report(fits, goals, lower, upper, n_solutions, seed, cat_levels, estimand)
    return out, coded


# --------------------------------------------------------------------------- #
# Manual candidate evaluation (same prediction + D path as the optimizer)
# --------------------------------------------------------------------------- #

@dataclass
class ManualCandidateResult:
    """Point evaluation at a user-defined factor setting — not a new search."""

    ok: bool
    message: str
    coded: np.ndarray | None = None
    actual: dict = field(default_factory=dict)
    predictions: dict[str, float] = field(default_factory=dict)
    individual_d: dict[str, float] = field(default_factory=dict)
    D: float = 0.0
    feasible: bool = False
    acceptance: dict[str, str] = field(default_factory=dict)  # Pass / Fail / N/A
    acceptance_ok: bool | None = None
    reliability: dict[str, str] = field(default_factory=dict)
    reliability_notes: dict[str, list[str]] = field(default_factory=dict)
    gradient_notes: list[str] = field(default_factory=list)
    snapped_to_reference: bool = False
    zero_d_responses: list[str] = field(default_factory=list)


def _prep_fits_for_estimand(fits: dict[str, FitResult], estimand: str) -> dict:
    if estimand not in ESTIMANDS:
        raise ValueError(estimand)
    if estimand == "median":
        return fits
    return {n: f if f.transform == "Nenhuma" else _MeanView(f, estimand) for n, f in fits.items()}


def factor_natural_bounds(f: Factor) -> tuple[float, float] | None:
    """Natural-unit bounds for validation; None for categorical (levels checked separately)."""
    if f.is_categorical:
        return None
    return float(f.low), float(f.high)


def gradient_setting_display(
    factor: Factor,
    coded_value: float,
    *,
    profile_map: dict | None = None,
) -> dict:
    """Map a gradient-like factor from coded ↔ natural using the Factor DoE configuration.

    ``profile_map`` is optional project metadata (e.g. coded key → %ACN time-profile text).
    When absent, ``profile`` is None and ``limitation`` explains that no ACN schedule is stored.
    """
    coded = float(coded_value)
    natural = float(factor.to_real(coded))
    profile = None
    limitation = None
    if profile_map:
        # Exact key, then nearest coded key among finite floats.
        if coded in profile_map:
            profile = profile_map[coded]
        else:
            try:
                keys = [float(k) for k in profile_map.keys()]
                nearest = min(keys, key=lambda k: abs(k - coded))
                if abs(nearest - coded) < 1e-9:
                    profile = profile_map.get(nearest, profile_map.get(str(nearest)))
                else:
                    # Allow string keys that match the coded value as text
                    profile = profile_map.get(str(coded)) or profile_map.get(f"{coded:g}")
            except (TypeError, ValueError):
                profile = profile_map.get(str(coded))
    if profile is None:
        limitation = T(
            f"O fator '{factor.name}' está configurado no DoE como "
            f"[{factor.low:g}, {factor.high:g}]{(' ' + factor.unit) if factor.unit else ''}; "
            "não há um perfil %ACN × tempo armazenado neste projeto. "
            "O valor natural abaixo é a escala cadastrada no fator (via to_real), não um cronograma de gradiente.",
            f"Factor '{factor.name}' is configured in the DoE as "
            f"[{factor.low:g}, {factor.high:g}]{(' ' + factor.unit) if factor.unit else ''}; "
            "no %ACN × time profile is stored in this project. "
            "The natural value below is the factor's registered scale (via to_real), not a gradient schedule.",
        )
    return {
        "name": factor.name,
        "coded": coded,
        "natural": natural,
        "unit": factor.unit or "",
        "low": float(factor.low),
        "high": float(factor.high),
        "profile": profile,
        "limitation": limitation,
    }


def validate_manual_settings(
    factors: list[Factor],
    actual: dict,
) -> list[str]:
    """Return human-readable validation errors for out-of-range / unknown levels. Empty = OK."""
    errors: list[str] = []
    for f in factors:
        if f.name not in actual:
            errors.append(T(f"Falta o fator '{f.name}'.", f"Missing factor '{f.name}'."))
            continue
        val = actual[f.name]
        if f.is_categorical:
            label = str(val)
            if label not in f.levels:
                errors.append(T(
                    f"{f.name}: nível '{label}' inválido (permitidos: {f.levels}).",
                    f"{f.name}: invalid level '{label}' (allowed: {f.levels})."))
            continue
        try:
            x = float(val)
        except (TypeError, ValueError):
            errors.append(T(f"{f.name}: valor não numérico.", f"{f.name}: non-numeric value."))
            continue
        if not np.isfinite(x):
            errors.append(T(f"{f.name}: valor não finito.", f"{f.name}: non-finite value."))
            continue
        lo, hi = float(f.low), float(f.high)
        if x < lo - 1e-12 or x > hi + 1e-12:
            unit = f" {f.unit}" if f.unit else ""
            errors.append(T(
                f"{f.name}: {x:g} fora dos limites do fator [{lo:g}, {hi:g}]{unit}.",
                f"{f.name}: {x:g} outside factor bounds [{lo:g}, {hi:g}]{unit}."))
    return errors


# Coded-space tolerance: display rounding (e.g. Streamlit %.6g / table sig-figs) is ~1e-6 in coded
# units for typical numeric factors; an intentional edit of the natural level is orders of magnitude larger.
_MANUAL_SNAP_ATOL_CODED = 1e-5


def _evaluate_at_coded(
    fits: dict[str, FitResult],
    goals: dict[str, Goal],
    factors: list[Factor],
    coded: np.ndarray,
    *,
    estimand: str = "median",
    criteria: list | None = None,
    profile_map: dict | None = None,
    gradient_names: tuple[str, ...] = ("Gradiente", "Gradient", "gradient"),
    snapped_to_reference: bool = False,
) -> ManualCandidateResult:
    """Core point evaluation at an exact coded vector (shared by manual + snap path)."""
    coded = np.asarray(coded, float).ravel().copy()
    if len(coded) != len(factors):
        return ManualCandidateResult(
            ok=False,
            message=T(
                f"Dimensão codificada {len(coded)} ≠ n° de fatores {len(factors)}.",
                f"Coded dimension {len(coded)} ≠ number of factors {len(factors)}."))

    view = _prep_fits_for_estimand(fits, estimand)
    D_arr, parts = overall_desirability(view, goals, coded[None, :])
    D = float(D_arr[0])
    predictions: dict[str, float] = {}
    individual_d: dict[str, float] = {}
    for name, fit in view.items():
        y = float(np.asarray(fit.predict(coded[None, :]), float).ravel()[0])
        predictions[name] = y
        g = goals.get(name)
        if g is not None and g.kind != "none":
            individual_d[name] = float(parts[name][0]) if name in parts else float(
                individual_desirability(np.array([y]), g)[0])
        elif g is not None and g.kind == "none":
            individual_d[name] = float("nan")  # excluded from D
        else:
            individual_d[name] = float("nan")

    zero_d = [
        name for name, d in individual_d.items()
        if np.isfinite(d) and d <= 0.0
    ]

    reliability: dict[str, str] = {}
    reliability_notes: dict[str, list[str]] = {}
    try:
        from .robustness import assess_fit_reliability
    except ImportError:  # pragma: no cover
        assess_fit_reliability = None  # type: ignore
    if assess_fit_reliability is not None:
        for name, fit in fits.items():
            rel, reasons = assess_fit_reliability(fit)
            reliability[name] = rel
            reliability_notes[name] = list(reasons)

    acceptance: dict[str, str] = {}
    acceptance_ok: bool | None = None
    if criteria is not None:
        from .robustness import active_complete_criteria, evaluate_value
        active = active_complete_criteria(criteria)
        if active:
            flags = []
            by_resp = {c.response: c for c in active}
            for name in fits:
                c = by_resp.get(name)
                if c is None:
                    acceptance[name] = T("N/A", "N/A")
                    continue
                y = predictions.get(name, float("nan"))
                ok = bool(evaluate_value(y, c)) if np.isfinite(y) else False
                acceptance[name] = T("Passa", "Pass") if ok else T("Falha", "Fail")
                flags.append(ok)
            for c in active:
                if c.response not in acceptance:
                    y = predictions.get(c.response, float("nan"))
                    ok = bool(evaluate_value(y, c)) if np.isfinite(y) else False
                    acceptance[c.response] = T("Passa", "Pass") if ok else T("Falha", "Fail")
                    flags.append(ok)
            acceptance_ok = all(flags) if flags else None
        else:
            for name in fits:
                acceptance[name] = T("N/A", "N/A")
    else:
        for name, g in goals.items():
            if name not in fits:
                continue
            if g.kind == "none":
                acceptance[name] = T("N/A", "N/A")
            else:
                d = individual_d.get(name, 0.0)
                acceptance[name] = (
                    T("Passa", "Pass") if (np.isfinite(d) and d > 0) else T("Falha", "Fail"))
        acceptance_ok = bool(D > 0)

    gradient_notes: list[str] = []
    # Full-precision natural values (avoid sig-fig rounding that would re-break round-trips).
    actual_out = {}
    for i, f in enumerate(factors):
        if f.is_categorical:
            lv = int(round(coded[i]))
            actual_out[f.name] = f.levels[lv] if 0 <= lv < len(f.levels) else str(coded[i])
        else:
            actual_out[f.name] = float(f.to_real(coded[i]))
    for i, f in enumerate(factors):
        if f.name in gradient_names or "gradient" in f.name.lower() or "gradiente" in f.name.lower():
            info = gradient_setting_display(f, coded[i], profile_map=profile_map)
            note = (
                f"{f.name}: coded={info['coded']:.6g}, natural={info['natural']:.6g}"
                + (f" {info['unit']}" if info["unit"] else "")
            )
            if info["profile"] is not None:
                note += f"; profile={info['profile']}"
            elif info["limitation"]:
                note += f". {info['limitation']}"
            gradient_notes.append(note)

    msg = T(f"Candidato avaliado (D = {D:.6g}).", f"Candidate evaluated (D = {D:.6g}).")
    if snapped_to_reference:
        msg += " " + T(
            "Valores coincidem com a solução de referência dentro da tolerância de exibição — "
            "avaliação no vetor codificado exato do otimizador.",
            "Values match the reference solution within display tolerance — "
            "evaluated at the optimizer's exact coded vector.")
    if D <= 0 and zero_d:
        detail = "; ".join(
            f"{n}={predictions.get(n, float('nan')):.6g} (d=0)" for n in zero_d
        )
        msg += " " + T(
            f"D = 0 porque pelo menos uma resposta ativa saiu da região desejável: {detail}.",
            f"D = 0 because at least one active response left the desirable region: {detail}.")

    return ManualCandidateResult(
        ok=True,
        message=msg,
        coded=coded,
        actual=actual_out,
        predictions=predictions,
        individual_d=individual_d,
        D=D,
        feasible=bool(D > 0),
        acceptance=acceptance,
        acceptance_ok=acceptance_ok,
        reliability=reliability,
        reliability_notes=reliability_notes,
        gradient_notes=gradient_notes,
        snapped_to_reference=bool(snapped_to_reference),
        zero_d_responses=zero_d,
    )


def evaluate_manual_candidate(
    fits: dict[str, FitResult],
    goals: dict[str, Goal],
    factors: list[Factor],
    actual: dict | None = None,
    *,
    coded: np.ndarray | None = None,
    reference_coded: np.ndarray | None = None,
    snap_atol_coded: float = _MANUAL_SNAP_ATOL_CODED,
    estimand: str = "median",
    criteria: list | None = None,
    profile_map: dict | None = None,
    gradient_names: tuple[str, ...] = ("Gradiente", "Gradient", "gradient"),
) -> ManualCandidateResult:
    """Predict responses and desirability at a user-defined setting.

    Uses the same ``predict`` / ``individual_desirability`` / ``overall_desirability`` path as
    ``optimize_desirability_report``. Does not search, refit, or mutate ``fits`` / ``goals``.
    Independent of the experimental-region search-domain checkbox.

    Pass ``coded=`` to evaluate an exact coded vector (avoids real↔coded round-trip).
    Pass ``reference_coded=`` with natural ``actual`` values so tiny display/table rounding
    snaps back to the optimizer solution instead of falsely driving range goals (e.g. Flu tR) to d=0.
    """
    snapped = False
    if coded is not None:
        x = np.asarray(coded, float).ravel()
    else:
        if actual is None:
            return ManualCandidateResult(
                ok=False,
                message=T("Informe os valores dos fatores ou o vetor codificado.",
                          "Provide factor values or a coded vector."))
        errors = validate_manual_settings(factors, actual)
        if errors:
            return ManualCandidateResult(ok=False, message="; ".join(errors))
        row = {f.name: actual[f.name] for f in factors}
        x = np.asarray(frame_to_coded(pd.DataFrame([row]), factors)[0], float)
        if reference_coded is not None:
            ref = np.asarray(reference_coded, float).ravel()
            if len(ref) == len(x) and np.allclose(x, ref, rtol=0.0, atol=snap_atol_coded):
                x = ref.copy()
                snapped = True

    return _evaluate_at_coded(
        fits, goals, factors, x,
        estimand=estimand, criteria=criteria, profile_map=profile_map,
        gradient_names=gradient_names, snapped_to_reference=snapped,
    )


def compare_manual_to_reference(
    manual: ManualCandidateResult,
    *,
    ref_coded: np.ndarray,
    ref_D: float,
    ref_predictions: dict[str, float],
    ref_individual_d: dict[str, float],
    factors: list[Factor],
    ref_feasible: bool | None = None,
) -> dict:
    """Side-by-side comparison dict for UI / tests (does not re-optimize)."""
    if not manual.ok or manual.coded is None:
        return {"ok": False, "message": manual.message}
    ref_actual = coded_to_frame(np.atleast_2d(np.asarray(ref_coded, float)), factors).iloc[0].to_dict()
    d_abs = float(manual.D - ref_D)
    d_rel = d_abs / ref_D if abs(ref_D) > 1e-15 else float("nan")
    return {
        "ok": True,
        "manual_actual": dict(manual.actual),
        "ref_actual": ref_actual,
        "manual_D": float(manual.D),
        "ref_D": float(ref_D),
        "delta_D": d_abs,
        "delta_D_rel": d_rel,
        "manual_feasible": bool(manual.feasible),
        "ref_feasible": bool(ref_feasible if ref_feasible is not None else ref_D > 0),
        "manual_predictions": dict(manual.predictions),
        "ref_predictions": dict(ref_predictions),
        "manual_individual_d": dict(manual.individual_d),
        "ref_individual_d": dict(ref_individual_d),
        "coded_delta": {
            f.name: float(manual.coded[i] - float(np.asarray(ref_coded, float).ravel()[i]))
            for i, f in enumerate(factors)
        },
    }
