"""Augmenting an executed design with new runs (sequential experimentation)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import optimal
from .designs import CATEGORICAL, NUMERIC, Factor, coded_to_frame, is_mixture, mixture_idx
from .i18n import T, register
from .mixture import candidates_for, extreme_vertices, pseudo_upper
from .model import candidate_terms, model_matrix, uses_intercept

AUGMENT_METHODS = {
    "dopt": "D-ótimo: corridas que melhor estimam um modelo maior",
    "axial": "Pontos axiais (transforma o fatorial em composto central)",
    "foldover": "Fold-over (espelhamento de um fatorial fracionado)",
    "center": "Pontos centrais / centroide",
    "replicate": "Replicar todas as corridas existentes",
}
register(dict(zip(AUGMENT_METHODS.values(), [
    "D-optimal: runs that best estimate a larger model",
    "Axial points (turns the factorial into a central composite)",
    "Fold-over (mirror image of a fractional factorial)",
    "Center points / centroid",
    "Replicate all existing runs"])))


def methods_for(factors: list[Factor]) -> list[str]:
    out = ["dopt"]
    if not is_mixture(factors) and any(f.kind == NUMERIC for f in factors):
        out += ["axial", "foldover"]
    return out + ["center", "replicate"]


def block_numbers(labels) -> np.ndarray:
    """Block labels -> 0, 1, ... in natural order (numbers sorted numerically)."""
    labels = pd.Series(labels).astype(str)

    def key(s):
        v = pd.to_numeric(s, errors="coerce")
        return (0, float(v), s) if pd.notna(v) else (1, 0.0, s)

    levels = sorted(set(labels), key=key)
    return labels.map({s: i for i, s in enumerate(levels)}).to_numpy(int)


def _unique_rows(X: np.ndarray) -> np.ndarray:
    if len(X) == 0:
        return X
    _, idx = np.unique(np.round(X, 9), axis=0, return_index=True)
    return X[np.sort(idx)]


def _settings(Xc: np.ndarray, cols: list[int]) -> np.ndarray:
    """Distinct settings of the given columns among the existing runs (at least one empty row)."""
    if not cols:
        return np.zeros((1, 0))
    return _unique_rows(Xc[:, cols])


def _center(factors: list[Factor]) -> np.ndarray:
    x = np.zeros(len(factors))
    mix = mixture_idx(factors)
    if mix:
        V = extreme_vertices(np.zeros(len(mix)), pseudo_upper([factors[i] for i in mix]))
        x[mix] = V.mean(axis=0)
    return x


def augment(
    method: str,
    Xc: np.ndarray,
    factors: list[Factor],
    *,
    order: str = "quadratic",
    n_new: int = 4,
    constraints: list[str] | None = None,
    alpha: str = "face",
    n_center: int = 0,
    fold: int | None = None,
    blocks=None,
    new_block: bool = True,
    seed: int | None = None,
) -> tuple[np.ndarray, list[str], list[str]]:
    """New coded runs for an existing design Xc. Returns (new runs, point types, notes).

    blocks: block labels of the existing runs (None = no blocks). new_block: new runs form a new block.
    """
    Xc = np.asarray(Xc, float)
    k = len(factors)
    num = [i for i, f in enumerate(factors) if f.kind == NUMERIC]
    cat = [i for i, f in enumerate(factors) if f.kind == CATEGORICAL]
    notes: list[str] = []

    if method == "dopt":
        C, _ = candidates_for(factors, constraints)
        terms = candidate_terms(factors, order)
        icpt = uses_intercept(factors)
        F = model_matrix(C, terms, factors, icpt)[0]
        F0 = model_matrix(Xc, terms, factors, icpt)[0]
        old = np.zeros(len(Xc), int) if blocks is None else block_numbers(blocks)
        nb_old = int(old.max()) + 1 if len(old) else 1
        new_id = nb_old if new_block else nb_old - 1
        new = optimal.d_optimal(F, int(n_new), seed=seed, blocks=np.full(int(n_new), new_id),
                                fixed=F0, fixed_blocks=old, prefer_unique=False)
        X = C[new]
        types = ["Aumento D-ótimo"] * len(X)
        p = F.shape[1]
        notes.append(T(f"Modelo desejado com {p} coeficientes; {len(Xc)} corridas existentes + {len(X)} novas, "
                       f"escolhidas entre {len(C)} candidatos para maximizar a informação do conjunto.",
                       f"Target model with {p} coefficients; {len(Xc)} existing runs + {len(X)} new ones, chosen "
                       f"from {len(C)} candidates to maximize the information of the whole set."))
        rank = np.linalg.matrix_rank(np.vstack([F0, F[new]]))
        if rank < p:
            notes.append(T("Atenção: mesmo com as novas corridas o modelo ainda não é totalmente estimável.",
                           "Warning: even with the new runs the model is not fully estimable."))
        return X, types, notes

    if method == "axial":
        if not num:
            raise ValueError(T("Pontos axiais exigem fatores numéricos.", "Axial points need numeric factors."))
        fact = _unique_rows(Xc[np.all(np.isclose(np.abs(Xc[:, num]), 1.0), axis=1)][:, num])
        if alpha == "rotatable":
            a = max(1, len(fact)) ** 0.25
            notes.append(T(f"alpha = {a:.4f} (rotacionável para {len(fact)} pontos fatoriais): os pontos axiais "
                           "ficam FORA dos limites originais.",
                           f"alpha = {a:.4f} (rotatable for {len(fact)} factorial points): the axial points lie "
                           "OUTSIDE the original limits."))
        else:
            a = 1.0
            notes.append(T("alpha = 1 (face centrada): pontos axiais nas faces, dentro dos limites originais.",
                           "alpha = 1 (face-centered): axial points on the faces, inside the original limits."))
        rows, types = [], []
        for setting in _settings(Xc, cat):
            base = np.zeros(k)
            base[cat] = setting
            for i in num:
                for s in (-a, a):
                    r = base.copy()
                    r[i] = s
                    rows.append(r)
                    types.append("Axial")
            for _ in range(int(n_center)):
                rows.append(base.copy())
                types.append("Central")
        if cat:
            notes.append(T("Pontos axiais repetidos para cada combinação de níveis categóricos já usada.",
                           "Axial points repeated for each combination of categorical levels already used."))
        return np.array(rows), types, notes

    if method == "foldover":
        fact = _unique_rows(Xc[np.all(np.isclose(np.abs(Xc[:, num]), 1.0), axis=1)]) if num else Xc
        if len(fact) == 0:
            raise ValueError(T("Não há corridas fatoriais (todos os fatores numéricos em -1/+1) para espelhar.",
                               "There are no factorial runs (all numeric factors at -1/+1) to mirror."))
        X = fact.copy()
        targets = [fold] if fold is not None else range(k)
        for i in targets:
            f = factors[i]
            if f.kind == NUMERIC:
                X[:, i] = -X[:, i]
            elif f.kind == CATEGORICAL and len(f.levels) == 2:
                X[:, i] = 1 - X[:, i]
        if fold is None:
            notes.append(T("Fold-over completo: separa os efeitos principais das interações de 2 fatores.",
                           "Full fold-over: separates the main effects from the two-factor interactions."))
        else:
            notes.append(T(f"Fold-over do fator {factors[fold].name}: separa esse fator e suas interações de 2 "
                           "fatores dos demais efeitos.",
                           f"Fold-over on {factors[fold].name}: separates this factor and its two-factor "
                           "interactions from the other effects."))
        return X, ["Fold-over"] * len(X), notes

    if method == "center":
        n = max(1, int(n_center))
        base = _center(factors)
        rows = []
        for setting in _settings(Xc, cat):
            r = base.copy()
            r[cat] = setting
            rows += [r] * n
        return np.array(rows), ["Central"] * len(rows), notes

    if method == "replicate":
        return Xc.copy(), ["Réplica"] * len(Xc), notes

    raise ValueError(T(f"Método de aumento desconhecido: {method}", f"Unknown augmentation method: {method}"))


def append_runs(
    df: pd.DataFrame,
    X_new: np.ndarray,
    types: list[str],
    factors: list[Factor],
    responses: list[str],
    block_col: str | None,
    new_block: bool,
    randomize: bool = True,
    seed: int | None = None,
) -> tuple[pd.DataFrame, str | None]:
    """Appends the new runs (empty responses) after the existing ones. Returns (table, block column)."""
    df = df.copy()
    n = len(X_new)
    new = coded_to_frame(np.asarray(X_new, float), factors)
    new.insert(0, "Tipo de Ponto", types)
    for r in responses:
        new[r] = np.nan
    if "Ordem Padrão" in df:
        start = int(pd.to_numeric(df["Ordem Padrão"], errors="coerce").max() or 0)
        new.insert(0, "Ordem Padrão", np.arange(start + 1, start + n + 1))
    rng = np.random.default_rng(seed)
    key = rng.permutation(n) if randomize else np.arange(n)
    new = new.iloc[np.argsort(key, kind="stable")].reset_index(drop=True)
    start = int(pd.to_numeric(df["Ordem Execução"], errors="coerce").max() or 0) if "Ordem Execução" in df else len(df)
    new.insert(1 if "Ordem Padrão" in new else 0, "Ordem Execução", np.arange(start + 1, start + n + 1))
    if new_block:
        if block_col is None:
            block_col = "Bloco" if "Bloco" not in df else "Bloco (aumento)"
            df.insert(min(3, len(df.columns)), block_col, 1)
            new[block_col] = 2
        else:
            vals = pd.to_numeric(df[block_col], errors="coerce")
            new[block_col] = int(vals.max()) + 1 if vals.notna().all() else f"Bloco {df[block_col].nunique() + 1}"
    elif block_col is not None:
        new[block_col] = df[block_col].iloc[-1]
    out = pd.concat([df, new], ignore_index=True)
    return out[list(df.columns) + [c for c in new.columns if c not in df.columns]], block_col
