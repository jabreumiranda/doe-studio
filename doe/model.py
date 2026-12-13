"""Model terms and model matrices.

A term is a tuple with one exponent per factor, e.g. (1, 0, 2) = A*C^2. The full cubic mixture term
x_i*x_j*(x_i - x_j) is written with +1 at i and -1 at j. Categorical factors enter with effect
(sum-to-zero) coding: a factor with L levels contributes L-1 columns, level 0 being coded -1.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np

from .designs import LETTERS, MIXTURE, Factor, is_combined, is_mixture, mixture_idx, process_idx
from .i18n import register

Term = tuple[int, ...]

MODEL_ORDERS = {
    "linear": "Linear (só efeitos principais)",
    "2fi": "Linear + interações de 2 fatores (2FI)",
    "quadratic": "Quadrático (superfície de resposta)",
    "full": "Todas as interações (fatorial completo)",
}

MIXTURE_ORDERS = {
    "linear": "Linear (Scheffé)",
    "quadratic": "Quadrático (Scheffé)",
    "special_cubic": "Cúbico especial",
    "cubic": "Cúbico completo",
}

_MIX_ADJ = {"linear": "linear", "quadratic": "quadrática", "special_cubic": "cúbica especial"}
_PROC_ADJ = {"linear": "linear", "2fi": "com interações", "quadratic": "quadrático"}

# Mixture + process models, keyed "<mixture order><sep><process order>":
#   "*" crossed: every mixture term multiplied by 1 and by every process term;
#   "+" reduced (Kowalski, Cornell & Vining): mixture terms + linear blending x process main effects
#       + process interactions/squares on their own.
COMBINED_ORDERS = {
    f"{m}{sep}{p}": f"Mistura {ma} {'×' if sep == '*' else '+'} processo {pa} "
                    f"({'cruzado' if sep == '*' else 'reduzido'})"
    for m, ma in _MIX_ADJ.items() for sep in ("+", "*") for p, pa in _PROC_ADJ.items()
}

_MIX_EN = {"linear": "Linear", "quadratic": "Quadratic", "special_cubic": "Special cubic"}
_PROC_EN = {"linear": "linear", "2fi": "2FI", "quadratic": "quadratic"}
register(dict(zip(MODEL_ORDERS.values(), [
    "Linear (main effects only)", "Linear + two-factor interactions (2FI)", "Quadratic (response surface)",
    "All interactions (full factorial)"])))
register(dict(zip(MIXTURE_ORDERS.values(), [
    "Linear (Scheffé)", "Quadratic (Scheffé)", "Special cubic", "Full cubic"])))
register({COMBINED_ORDERS[f"{m}{sep}{p}"]:
          f"{_MIX_EN[m]} mixture {'×' if sep == '*' else '+'} {_PROC_EN[p]} process "
          f"({'crossed' if sep == '*' else 'reduced'})"
          for m in _MIX_ADJ for sep in ("+", "*") for p in _PROC_ADJ})

_SUP = {2: "²", 3: "³", 4: "⁴"}


def orders_for(factors: list[Factor]) -> dict[str, str]:
    if is_combined(factors):
        return COMBINED_ORDERS
    return MIXTURE_ORDERS if is_mixture(factors) else MODEL_ORDERS


def uses_intercept(factors: list[Factor]) -> bool:
    return not is_mixture(factors)


def _unit(k: int, *idx: int, power: int = 1) -> Term:
    t = [0] * k
    for i in idx:
        t[i] = power
    return tuple(t)


def _add(a: Term, b: Term) -> Term:
    return tuple(x + y for x, y in zip(a, b))


def _mixture_terms(k: int, mix: list[int], order: str) -> list[Term]:
    terms = [_unit(k, i) for i in mix]
    pairs = list(itertools.combinations(mix, 2))
    if order in ("quadratic", "special_cubic", "cubic"):
        terms += [_unit(k, i, j) for i, j in pairs]
    if order == "cubic":
        for i, j in pairs:
            t = [0] * k
            t[i], t[j] = 1, -1
            terms.append(tuple(t))
    if order in ("special_cubic", "cubic"):
        terms += [_unit(k, *c) for c in itertools.combinations(mix, 3)]
    return terms


def _process_terms(factors: list[Factor], idx: list[int], order: str) -> list[Term]:
    k = len(factors)
    terms = [_unit(k, i) for i in idx]
    if order in ("2fi", "quadratic"):
        terms += [_unit(k, i, j) for i, j in itertools.combinations(idx, 2)]
    if order == "quadratic":
        terms += [_unit(k, i, power=2) for i in idx if not factors[i].is_categorical]
    if order == "full":
        for r in range(2, len(idx) + 1):
            terms += [_unit(k, *c) for c in itertools.combinations(idx, r)]
    return terms


def candidate_terms(factors: list[Factor], order: str) -> list[Term]:
    k = len(factors)
    mix, proc = mixture_idx(factors), process_idx(factors)
    if is_combined(factors):
        sep = "*" if "*" in order else "+"
        m_order, p_order = order.split(sep)
        m_terms = _mixture_terms(k, mix, m_order)
        p_terms = _process_terms(factors, proc, p_order)
        if sep == "*":
            return m_terms + [_add(m, p) for m in m_terms for p in p_terms]
        linear = [_unit(k, i) for i in mix]
        return (m_terms + [_add(m, p) for m in linear for p in p_terms if degree(p) == 1]
                + [p for p in p_terms if degree(p) > 1])
    if is_mixture(factors):
        return _mixture_terms(k, mix, order)
    return _process_terms(factors, list(range(k)), order)


def degree(t: Term) -> int:
    return sum(abs(x) for x in t) + (1 if any(x < 0 for x in t) else 0)


def is_cubic_diff(t: Term) -> bool:
    return any(x < 0 for x in t)


def is_parent(a: Term, b: Term) -> bool:
    return a != b and all(abs(x) <= abs(y) for x, y in zip(a, b)) and degree(a) < degree(b)


def term_label(t: Term) -> str:
    if is_cubic_diff(t):
        i = t.index(1)
        j = t.index(-1)
        return f"{LETTERS[i]}{LETTERS[j]}({LETTERS[i]}-{LETTERS[j]})"
    parts = []
    for i, p in enumerate(t):
        if p:
            parts.append(LETTERS[i] + ("" if p == 1 else _SUP.get(p, f"^{p}")))
    return "".join(parts) or "Intercepto"


def term_display(t: Term, factors: list[Factor]) -> str:
    lab = term_label(t)
    if degree(t) == 1:
        return f"{lab}: {factors[int(np.argmax(t))].name}"
    return lab


def sort_terms(terms: list[Term]) -> list[Term]:
    return sorted(terms, key=lambda t: (degree(t), is_cubic_diff(t), [-abs(x) for x in t]))


@dataclass
class Column:
    term: Term | None  # None = intercept
    cat: dict[int, int]  # categorical factor index -> contrast level (1..L-1)
    label: str


def effect_coding(idx: np.ndarray, n_levels: int) -> np.ndarray:
    idx = np.round(np.asarray(idx, float)).astype(int)
    E = np.zeros((len(idx), n_levels - 1))
    for j in range(1, n_levels):
        E[:, j - 1] = (idx == j).astype(float) - (idx == 0).astype(float)
    return E


def term_columns(Xc: np.ndarray, t: Term, factors: list[Factor]) -> tuple[np.ndarray, list[Column]]:
    n = len(Xc)
    if is_cubic_diff(t):
        i, j = t.index(1), t.index(-1)
        col = Xc[:, i] * Xc[:, j] * (Xc[:, i] - Xc[:, j])
        return col[:, None], [Column(t, {}, term_label(t))]
    cols = np.ones((n, 1))
    metas: list[dict[int, int]] = [{}]
    for i, p in enumerate(t):
        if p == 0:
            continue
        f = factors[i]
        if f.is_categorical:
            E = effect_coding(Xc[:, i], len(f.levels))
            new_cols, new_meta = [], []
            for c, m in zip(cols.T, metas):
                for j in range(E.shape[1]):
                    new_cols.append(c * E[:, j])
                    new_meta.append({**m, i: j + 1})
            cols = np.column_stack(new_cols)
            metas = new_meta
        else:
            cols = cols * (Xc[:, i] ** p)[:, None]
    base = term_label(t)
    out = []
    for m in metas:
        suffix = "".join(f"[{factors[i].levels[j]}]" for i, j in sorted(m.items()))
        out.append(Column(t, m, base + suffix))
    return cols, out


def model_matrix(
    Xc: np.ndarray, terms: list[Term], factors: list[Factor], intercept: bool = True
) -> tuple[np.ndarray, list[list[int]], list[Column]]:
    """Returns X, the column indices of each term and the column descriptions."""
    Xc = np.atleast_2d(np.asarray(Xc, float))
    blocks = [np.ones((len(Xc), 1))] if intercept else []
    columns: list[Column] = [Column(None, {}, "Intercepto")] if intercept else []
    groups: list[list[int]] = []
    pos = len(columns)
    for t in terms:
        c, meta = term_columns(Xc, t, factors)
        blocks.append(c)
        columns += meta
        groups.append(list(range(pos, pos + c.shape[1])))
        pos += c.shape[1]
    X = np.column_stack(blocks) if blocks else np.zeros((len(Xc), 0))
    return X, groups, columns


def plan_key(terms: list[Term], factors: list[Factor], intercept: bool) -> tuple:
    return (tuple(map(tuple, terms)), tuple(len(f.levels) if f.is_categorical else 0 for f in factors), intercept)


class ModelPlan:
    """Numeric part of model_matrix compiled once, for repeated evaluation (optimizer, plot grids).

    Each column is built with the same floating-point operations in the same order as term_columns, so the result
    is bit-for-bit equal to model_matrix(...)[0]; only the labels and column descriptions are not rebuilt per call.
    """

    def __init__(self, terms: list[Term], factors: list[Factor], intercept: bool = True):
        self.key = plan_key(terms, factors, intercept)
        self.intercept = intercept
        self.ops: list[tuple] = []
        for t in terms:
            if is_cubic_diff(t):
                self.ops.append(("cubic", t.index(1), t.index(-1)))
                continue
            combos: list[list[tuple]] = [[]]
            for i, p in enumerate(t):
                if p == 0:
                    continue
                if factors[i].is_categorical:
                    combos = [c + [("cat", i, j)] for c in combos for j in range(1, len(factors[i].levels))]
                else:
                    combos = [c + [("pow", i, p)] for c in combos]
            self.ops += [("prod", tuple(c)) for c in combos]

    def __call__(self, Xc: np.ndarray) -> np.ndarray:
        Xc = np.atleast_2d(np.asarray(Xc, float))
        n = len(Xc)
        X = np.empty((n, len(self.ops) + int(self.intercept)))
        k = 0
        if self.intercept:
            X[:, 0] = 1.0
            k = 1
        codes: dict[int, np.ndarray] = {}
        cache: dict[tuple, np.ndarray] = {}
        for op in self.ops:
            if op[0] == "cubic":
                _, i, j = op
                X[:, k] = Xc[:, i] * Xc[:, j] * (Xc[:, i] - Xc[:, j])
            else:
                col = None  # starting from the first factor equals starting from ones: 1.0 * x == x exactly
                for kind, i, q in op[1]:
                    f = cache.get((kind, i, q))
                    if f is None:
                        if kind == "pow":
                            f = Xc[:, i] ** q
                        else:
                            if i not in codes:
                                codes[i] = np.round(Xc[:, i]).astype(int)
                            f = (codes[i] == q).astype(float) - (codes[i] == 0).astype(float)
                        cache[(kind, i, q)] = f
                    col = f if col is None else col * f
                X[:, k] = col
            k += 1
        return X


def block_matrix(blocks) -> tuple[np.ndarray, list[str]]:
    """Effect-coded block columns (blocks are nuisance terms without interactions)."""
    if blocks is None:
        return np.zeros((0, 0)), []
    labels = [str(b) for b in blocks]
    levels = sorted(set(labels), key=lambda s: (len(s), s))
    if len(levels) < 2:
        return np.zeros((len(labels), 0)), []
    idx = np.array([levels.index(s) for s in labels])
    return effect_coding(idx, len(levels)), [f"Bloco {lv}" for lv in levels[1:]]


def is_linear_mixture_term(t: Term, factors: list[Factor]) -> bool:
    return degree(t) == 1 and factors[int(np.argmax(np.abs(t)))].kind == MIXTURE
