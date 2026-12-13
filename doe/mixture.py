"""Mixture designs: components are proportions that add up to a fixed total.

Points are generated in L-pseudo-components z (0 <= z <= upper, sum z = 1) and converted to real
amounts with x = L + z * (total - sum L).
"""
from __future__ import annotations

import itertools

import numpy as np

from . import optimal
from .designs import DesignInfo, Factor, assemble_frame, mixture_idx, process_idx
from .i18n import T, register, tr
from .model import orders_for

MIXTURE_DESIGNS = {
    "lattice": "Simplex-lattice",
    "centroid": "Simplex-centroide",
    "dopt": "D-ótimo / vértices extremos (com limites máximos)",
}
register({"Simplex-centroide": "Simplex-centroid",
          "D-ótimo / vértices extremos (com limites máximos)": "D-optimal / extreme vertices (with upper bounds)"})


def pseudo_upper(factors: list[Factor]) -> np.ndarray:
    return np.array([(f.high - f.low) / f.mix_scale for f in factors])


def is_constrained(factors: list[Factor]) -> bool:
    return bool(np.any(pseudo_upper(factors) < 1 - 1e-9))


def simplex_lattice(q: int, m: int) -> np.ndarray:
    pts = [np.array(c, float) / m for c in itertools.product(range(m + 1), repeat=q) if sum(c) == m]
    return np.array(sorted(pts, key=lambda z: (-(z.max()), -z.tolist().count(0.0), [-v for v in z])))


def simplex_centroid(q: int) -> np.ndarray:
    pts = []
    for r in range(1, q + 1):
        for c in itertools.combinations(range(q), r):
            z = np.zeros(q)
            z[list(c)] = 1.0 / r
            pts.append(z)
    return np.array(pts)


def axial_points(q: int) -> np.ndarray:
    pts = np.full((q, q), 1.0 / (2 * q))
    np.fill_diagonal(pts, (q + 1) / (2 * q))
    return pts


def point_type(z: np.ndarray) -> str:
    nz = int(np.sum(z > 1e-9))
    if nz == 1:
        return "Vértice"
    if nz == len(z) and np.allclose(z, 1.0 / len(z)):
        return "Centroide global"
    if nz == 2:
        return "Aresta"
    return "Interior"


def _unique(pts: list[np.ndarray], types: list[str]) -> tuple[np.ndarray, list[str]]:
    arr = np.array(pts)
    _, idx = np.unique(np.round(arr, 9), axis=0, return_index=True)
    idx = np.sort(idx)
    return arr[idx], [types[i] for i in idx]


def extreme_vertices(lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
    """Vertices of {lower <= z <= upper, sum z = 1} (McLean & Anderson)."""
    q = len(upper)
    verts = []
    for i in range(q):
        others = [j for j in range(q) if j != i]
        for bits in itertools.product([0, 1], repeat=q - 1):
            z = np.zeros(q)
            for j, b in zip(others, bits):
                z[j] = upper[j] if b else lower[j]
            z[i] = 1.0 - z[others].sum()
            if lower[i] - 1e-9 <= z[i] <= upper[i] + 1e-9:
                verts.append(np.clip(z, lower, upper))
    if not verts:
        return np.zeros((0, q))
    return _unique(verts, [""] * len(verts))[0]


def mixture_candidates(lower: np.ndarray, upper: np.ndarray) -> tuple[np.ndarray, list[str]]:
    V = extreme_vertices(lower, upper)
    if len(V) == 0:
        raise ValueError(T("Os limites dos componentes não permitem nenhuma mistura.",
                           "The component limits do not allow any blend."))
    q = len(upper)
    c = V.mean(axis=0)

    def active(z):
        return {(j, "L") for j in range(q) if z[j] <= lower[j] + 1e-9} | \
               {(j, "U") for j in range(q) if z[j] >= upper[j] - 1e-9}

    acts = [active(v) for v in V]
    pts, types = list(V), ["Vértice"] * len(V)
    for a, b in itertools.combinations(range(len(V)), 2):
        if len(acts[a] & acts[b]) >= q - 2:
            for w in (0.5, 1 / 3, 2 / 3):
                pts.append(w * V[a] + (1 - w) * V[b])
                types.append("Aresta")
    pts += [(v + c) / 2 for v in V]
    types += ["Interior"] * len(V)
    pts.append(c)
    types.append("Centroide")
    return _unique(pts, types)


def process_grid(factors: list[Factor], n_levels: int = 2) -> np.ndarray:
    """Full factorial of process factors (numeric at n_levels coded levels, categorical at all levels)."""
    grids = [np.arange(len(f.levels), dtype=float) if f.is_categorical else np.linspace(-1, 1, n_levels)
             for f in factors]
    return np.array(list(itertools.product(*grids)), float)


def cross(Z: np.ndarray, P: np.ndarray, factors: list[Factor]) -> np.ndarray:
    """Every blend of Z (mixture columns) combined with every process setting of P."""
    mix, proc = mixture_idx(factors), process_idx(factors)
    out = np.zeros((len(Z) * max(1, len(P)), len(factors)))
    out[:, mix] = np.repeat(Z, max(1, len(P)), axis=0)
    if proc:
        out[:, proc] = np.tile(P, (len(Z), 1))
    return out


def candidates_for(factors: list[Factor], constraints: list[str] | None = None,
                   max_size: int = 20000) -> tuple[np.ndarray, list[str]]:
    """Candidate points (coded) for D-optimal designs of process, mixture or mixture-process experiments."""
    mix, proc = mixture_idx(factors), process_idx(factors)
    if len(mix) < 2:
        C = optimal.process_candidates(factors, constraints)
        return C, ["Modelo"] * len(C)
    mf = [factors[i] for i in mix]
    Z, ztypes = mixture_candidates(np.zeros(len(mf)), pseudo_upper(mf))
    if proc:
        P = optimal.process_candidates([factors[i] for i in proc], None, max_size=max(9, max_size // len(Z)))
        C = cross(Z, P, factors)
        types = [t for t in ztypes for _ in range(len(P))]
    else:
        C, types = Z, list(ztypes)
    ok = optimal.constraint_mask(C, factors, constraints)
    if not ok.any():
        raise ValueError(T("Nenhum ponto satisfaz as restrições dentro dos limites dos fatores.",
                           "No point satisfies the constraints inside the factor limits."))
    return C[ok], [t for t, o in zip(types, ok) if o]


def build_mixture_design(
    kind: str,
    factors: list[Factor],
    responses: list[str],
    *,
    degree: int = 2,
    augment: bool = False,
    process_levels: int = 2,
    order: str = "quadratic",
    n_model: int | None = None,
    n_lof: int = 0,
    n_rep: int = 0,
    n_blocks: int = 1,
    constraints: list[str] | None = None,
    replicates: int = 1,
    blocks_by_replicate: bool = False,
    randomize: bool = True,
    seed: int | None = None,
):
    """Mixture designs; when factors also contain process factors, the blend design is crossed with a
    factorial in the process factors (or chosen D-optimally from the crossed candidates)."""
    mix, proc = mixture_idx(factors), process_idx(factors)
    mf = [factors[i] for i in mix]
    q = len(mf)
    notes: list[str] = []
    if any(f.low > 0 for f in mf):
        notes.append(T("Os mínimos dos componentes são respeitados usando pseudo-componentes.",
                       "The component minimums are respected by using pseudo-components."))
    blocks = None
    if kind in ("lattice", "centroid"):
        if is_constrained(mf):
            raise ValueError(T("Algum máximo restringe a região da mistura: use o planejamento D-ótimo.",
                               "An upper bound constrains the mixture region: use the D-optimal design."))
        if kind == "lattice":
            Z = simplex_lattice(q, degree)
            name = f"Simplex-lattice {{{q}, {degree}}}"
        else:
            Z = simplex_centroid(q)
            name = T(f"Simplex-centroide com {q} componentes", f"Simplex-centroid with {q} components")
        types = [point_type(z) for z in Z]
        if augment:
            extra = [axial_points(q)]
            extra_types = ["Axial"] * q
            if not any(t == "Centroide global" for t in types):
                extra.append(np.full((1, q), 1.0 / q))
                extra_types.append("Centroide global")
            Z = np.vstack([Z] + extra)
            types += extra_types
            name += T(" aumentado", " augmented")
        if proc:
            P = process_grid([factors[i] for i in proc], process_levels)
            X = cross(Z, P, factors)
            types = [t for t in types for _ in range(len(P))]
            name += T(f" × fatorial do processo ({len(P)} combinações)",
                      f" × process factorial ({len(P)} combinations)")
            notes.append(T(f"Cada mistura é testada em todas as {len(P)} combinações dos fatores de processo "
                           "(planejamento cruzado).",
                           f"Each blend is run at all {len(P)} combinations of the process factors "
                           "(crossed design)."))
        else:
            X = Z
    elif kind == "dopt":
        C, ctypes = candidates_for(factors, constraints)
        idx, types, blocks, p = optimal.select_design(C, factors, order, n_model=n_model, n_lof=n_lof, n_rep=n_rep,
                                                      n_blocks=n_blocks, seed=seed, model_types=ctypes)
        X = C[idx]
        label = tr(orders_for(factors)[order])
        name = T("D-ótimo para modelo ", "D-optimal for the model ") + label[0].lower() + label[1:]
        notes += optimal.design_notes(p, idx, types, len(C), constraints, blocks)
    else:
        raise ValueError(T(f"Tipo de mistura desconhecido: {kind}", f"Unknown mixture design: {kind}"))

    if kind != "dopt":
        reps_n = max(1, int(replicates))
        if blocks_by_replicate and reps_n > 1:
            blocks = np.repeat(np.arange(1, reps_n + 1), len(X))
            notes.append(T(f"Cada réplica forma um bloco ({reps_n} blocos).",
                           f"Each replicate is a block ({reps_n} blocks)."))
        X = np.vstack([X] * reps_n)
        types = types * reps_n
    df = assemble_frame(X, types, factors, responses, blocks, randomize, seed)
    return df, DesignInfo(kind=f"mix_{kind}", name=name, n_runs=len(df), notes=notes)
