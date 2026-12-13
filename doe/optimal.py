"""D-optimal designs (Fedorov exchange) and candidate sets for process factors."""
from __future__ import annotations

import ast
import itertools
import re

import numpy as np

from .designs import DesignInfo, Factor, assemble_frame, coded_to_real
from .i18n import T, tr
from .model import MODEL_ORDERS, candidate_terms, effect_coding, model_matrix, uses_intercept


def d_optimal(
    F: np.ndarray,
    n: int,
    n_starts: int = 8,
    seed: int | None = None,
    max_pass: int = 30,
    blocks: np.ndarray | None = None,
    fixed: np.ndarray | None = None,
    fixed_blocks: np.ndarray | None = None,
    prefer_unique: bool = True,
) -> list[int]:
    """Selects n rows of the candidate model matrix F maximizing det(X'X).

    blocks: block number (0, 1, ...) of each new run, sorted; the model then includes effect-coded block
    columns and the exchange keeps every run in its block. fixed / fixed_blocks: model rows (and blocks) of
    runs already in the design (augmentation). Returns the chosen candidate indices in run order.

    Candidates may be repeated. The unrestricted Fedorov exchange is the primary search. When its best
    design repeats a candidate and prefer_unique is set, that result is compared with repeat-free designs
    already reached by those starts and with a second exchange restricted to distinct candidates (each start
    is drawn without replacement; a run may keep its own candidate but cannot take one already chosen by
    another run; block assignments stay as given). A repeat-free design is accepted only when its
    log-determinant is greater than or equal to the unrestricted best, within 1e-8. prefer_unique=False
    skips the comparison and returns the unrestricted design.
    """
    F = np.asarray(F, float)
    N, p = F.shape
    blocks = np.zeros(n, int) if blocks is None else np.asarray(blocks, int)
    fixed = np.zeros((0, p)) if fixed is None else np.asarray(fixed, float)
    fixed_blocks = np.zeros(len(fixed), int) if fixed_blocks is None else np.asarray(fixed_blocks, int)
    nb = int(max(blocks.max(initial=0), fixed_blocks.max(initial=0))) + 1
    E = effect_coding(np.arange(nb), nb)
    G = [np.hstack([F, np.tile(E[b], (N, 1))]) for b in range(nb)]
    P = p + nb - 1
    if n + len(fixed) < P:
        raise ValueError(T(f"São necessárias pelo menos {P} corridas para estimar o modelo ({p} coeficientes"
                           + (f" + {nb - 1} de blocos)." if nb > 1 else ")."),
                           f"At least {P} runs are needed to estimate the model ({p} coefficients"
                           + (f" + {nb - 1} for blocks)." if nb > 1 else ").")))
    M0 = np.zeros((P, P))
    if len(fixed):
        G0 = np.hstack([fixed, E[fixed_blocks]])
        M0 = G0.T @ G0
    rng = np.random.default_rng(seed)
    ridge = 1e-7 * max(1.0, float(np.mean(np.sum(F ** 2, axis=1))))
    eye = np.eye(P)
    best_idx, best_ld = None, -np.inf
    unique_idx, unique_ld = None, -np.inf

    def info(idx):
        X = np.array([G[b][j] for j, b in zip(idx, blocks)])
        return M0 + X.T @ X

    def refresh(idx):
        Minv = np.linalg.inv(info(idx) + ridge * eye)
        return Minv, [np.einsum("ij,jk,ik->i", Gb, Minv, Gb) for Gb in G]

    def search(enforce_unique: bool) -> None:
        nonlocal best_idx, best_ld, unique_idx, unique_ld
        for _ in range(n_starts):
            idx = rng.choice(N, size=n, replace=False if enforce_unique else n > N)
            Minv, d_c = refresh(idx)
            for _ in range(max_pass):
                improved = False
                for i in range(n):
                    b = blocks[i]
                    Gb = G[b]
                    xi = Gb[idx[i]]
                    v = Minv @ xi
                    d_i = float(xi @ v)
                    d_ic = Gb @ v
                    delta = d_c[b] - d_i - (d_i * d_c[b] - d_ic ** 2)
                    if enforce_unique:
                        taken = np.bincount(idx, minlength=N)
                        taken[idx[i]] -= 1
                        delta[taken > 0] = -np.inf
                    j = int(np.argmax(delta))
                    if delta[j] <= 1e-7 * max(1.0, d_i) or j == idx[i]:
                        continue
                    improved = True
                    denom = 1.0 - d_i
                    idx[i] = j
                    if denom < 1e-9:
                        Minv, d_c = refresh(idx)
                        continue
                    Minv = Minv + np.outer(v, v) / denom
                    d_c = [d + (Gx @ v) ** 2 / denom for d, Gx in zip(d_c, G)]
                    u = Minv @ Gb[j]
                    den2 = 1.0 + float(Gb[j] @ u)
                    Minv = Minv - np.outer(u, u) / den2
                    d_c = [d - (Gx @ u) ** 2 / den2 for d, Gx in zip(d_c, G)]
                Minv, d_c = refresh(idx)
                if not improved:
                    break
            sign, ld = np.linalg.slogdet(info(idx))
            if not enforce_unique and sign > 0 and ld > best_ld + 1e-9:
                best_idx, best_ld = idx.copy(), ld
            if prefer_unique and sign > 0 and len(np.unique(idx)) == n and ld > unique_ld + 1e-9:
                unique_idx, unique_ld = idx.copy(), ld

    search(False)
    if prefer_unique and best_idx is not None and n <= N and len(np.unique(best_idx)) < n:
        search(True)
        if unique_idx is not None and unique_ld >= best_ld - 1e-8:
            best_idx, best_ld = unique_idx, unique_ld
    if best_idx is None:
        raise ValueError(T("Não foi possível obter um planejamento não singular. Aumente o número de corridas "
                           "ou relaxe as restrições.",
                           "Could not find a non-singular design. Increase the number of runs or relax the "
                           "constraints."))
    order = np.lexsort((best_idx, blocks))
    return [int(best_idx[o]) for o in order]


def even_blocks(n: int, n_blocks: int) -> np.ndarray:
    """Block numbers 0..n_blocks-1 for n runs, sizes as equal as possible, sorted."""
    return np.sort(np.arange(n) % max(1, n_blocks))


def _distance(C: np.ndarray, x: np.ndarray, cat_mask: np.ndarray) -> np.ndarray:
    diff = C - x
    diff[:, cat_mask] = (np.abs(diff[:, cat_mask]) > 0.5) * 2.0
    return np.sqrt(np.sum(diff ** 2, axis=1))


def add_lof_points(C: np.ndarray, chosen: list[int], n_add: int, cat_mask: np.ndarray | None = None) -> list[int]:
    """Greedy maximin: candidates as far as possible from the points already in the design."""
    if n_add <= 0:
        return []
    cat_mask = np.zeros(C.shape[1], bool) if cat_mask is None else cat_mask
    dmin = np.full(len(C), np.inf)
    for i in set(chosen):
        dmin = np.minimum(dmin, _distance(C, C[i], cat_mask))
    out = []
    for _ in range(n_add):
        j = int(np.argmax(dmin))
        out.append(j)
        dmin = np.minimum(dmin, _distance(C, C[j], cat_mask))
    return out


def add_replicates(F: np.ndarray, chosen: list[int], n_rep: int) -> list[int]:
    """Replicates the distinct design points with the highest leverage."""
    if n_rep <= 0:
        return []
    X = F[chosen]
    Minv = np.linalg.pinv(X.T @ X)
    uniq = sorted(set(chosen))
    lev = {i: float(F[i] @ Minv @ F[i]) for i in uniq}
    order = sorted(uniq, key=lambda i: -lev[i])
    return [order[r % len(order)] for r in range(n_rep)]


# --------------------------------------------------------------------------- #
# Constraints in real units, e.g. "Temperatura + 2*Tempo <= 150"
# --------------------------------------------------------------------------- #
_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow,
            ast.USub, ast.UAdd, ast.Constant, ast.Name, ast.Load)


def parse_constraint(text: str, factors: list[Factor]):
    s = text.strip().replace("≤", "<=").replace("≥", ">=").replace(",", ".")
    for op in ("<=", ">=", "<", ">"):
        if op in s:
            lhs, rhs = s.split(op, 1)
            break
    else:
        raise ValueError(T(f"Restrição sem <= ou >=: '{text}'", f"Constraint without <= or >=: '{text}'"))
    numeric = [(i, f.name) for i, f in enumerate(factors) if not f.is_categorical]
    names = sorted(numeric, key=lambda x: -len(x[1]))
    lut = {name: f" __x{i} " for i, name in names}
    expr = f"({lhs}) - ({rhs})"
    if names:
        expr = re.sub("|".join(re.escape(n) for _, n in names), lambda m: lut[m.group(0)], expr)
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise ValueError(T(f"Restrição inválida: '{text}'", f"Invalid constraint: '{text}'")) from exc
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise ValueError(T(f"Restrição inválida: '{text}' (use apenas números, nomes de fatores e + - * /)",
                               f"Invalid constraint: '{text}' (use only numbers, factor names and + - * /)"))
        if isinstance(node, ast.Name) and not re.fullmatch(r"__x\d+", node.id):
            raise ValueError(T(f"Restrição '{text}': nome desconhecido '{node.id}'.",
                               f"Constraint '{text}': unknown name '{node.id}'."))
        if isinstance(node, ast.Constant) and not isinstance(node.value, (int, float)):
            raise ValueError(T(f"Restrição inválida: '{text}'", f"Invalid constraint: '{text}'"))
    code = compile(tree, "<restricao>", "eval")
    less = op in ("<=", "<")

    def check(real: np.ndarray) -> np.ndarray:
        env = {f"__x{i}": real[:, i] for i, _ in numeric}
        val = eval(code, {"__builtins__": {}}, env)  # noqa: S307 - AST validated above
        return np.asarray(val <= 1e-9 if less else val >= -1e-9)

    return check


def constraint_mask(C: np.ndarray, factors: list[Factor], constraints: list[str] | None) -> np.ndarray:
    """Which coded candidate points satisfy all constraints (written in real units)."""
    checks = [parse_constraint(c, factors) for c in (constraints or []) if c.strip()]
    if not checks:
        return np.ones(len(C), bool)
    real = coded_to_real(C, factors)
    return np.all([chk(real) for chk in checks], axis=0)


def process_candidates(factors: list[Factor], constraints: list[str] | None = None, max_size: int = 30000) -> np.ndarray:
    num = [i for i, f in enumerate(factors) if not f.is_categorical]
    n_cat = int(np.prod([len(f.levels) for f in factors if f.is_categorical])) if len(num) < len(factors) else 1
    checks = [c for c in (constraints or []) if c.strip()]
    for n_lv in ((9, 7, 5, 3) if checks else (5, 3)):
        if n_lv ** len(num) * n_cat <= max_size:
            break
    grids = [np.arange(len(f.levels), dtype=float) if f.is_categorical else np.linspace(-1, 1, n_lv) for f in factors]
    size = int(np.prod([len(g) for g in grids]))
    if size <= max_size:
        C = np.array(list(itertools.product(*grids)), float)
    else:
        rng = np.random.default_rng(0)
        C = np.column_stack([rng.choice(g, max_size) for g in grids])
        corners = np.array(list(itertools.product(*[[g[0], g[-1]] for g in grids])), float)
        C = np.unique(np.vstack([corners[:max_size], C]), axis=0)
    if checks:
        C = C[constraint_mask(C, factors, checks)]
        if len(C) == 0:
            raise ValueError(T("Nenhum ponto satisfaz as restrições dentro dos limites dos fatores.",
                               "No point satisfies the constraints inside the factor limits."))
    return C


def select_design(
    C: np.ndarray,
    factors: list[Factor],
    order: str,
    *,
    n_model: int | None = None,
    n_lof: int = 0,
    n_rep: int = 0,
    n_blocks: int = 1,
    seed: int | None = None,
    model_types: list[str] | None = None,
):
    """D-optimal model points + lack-of-fit points + replicates from candidate set C.

    Returns (candidate indices, point types, block numbers 1.. or None, number of model coefficients)."""
    terms = candidate_terms(factors, order)
    F, _, _ = model_matrix(C, terms, factors, uses_intercept(factors))
    p = F.shape[1]
    nb = max(1, int(n_blocks))
    n_model = max(p + nb - 1, int(n_model or p))
    if np.linalg.matrix_rank(F) < p:
        raise ValueError(T("O modelo escolhido não é estimável com os pontos candidatos (restrições muito fortes?).",
                           "The chosen model cannot be estimated from the candidate points (constraints too "
                           "tight?)."))
    model_blocks = even_blocks(n_model, nb)
    chosen = d_optimal(F, n_model, seed=seed, blocks=model_blocks if nb > 1 else None)
    cat_mask = np.array([f.is_categorical for f in factors])
    lof = add_lof_points(C, chosen, n_lof, cat_mask)
    reps = add_replicates(F, chosen, n_rep)
    idx = chosen + lof + reps
    types = ([model_types[i] for i in chosen] if model_types else ["Modelo"] * len(chosen))
    types += ["Falta de ajuste"] * len(lof) + ["Réplica"] * len(reps)
    blocks = None
    if nb > 1:
        sizes = np.bincount(model_blocks, minlength=nb)
        extra = []
        for _ in range(len(lof) + len(reps)):
            b = int(np.argmin(sizes))
            extra.append(b)
            sizes[b] += 1
        blocks = np.concatenate([model_blocks, np.array(extra, int)]) + 1
    return idx, types, blocks, p


def design_notes(p: int, idx, types, n_cand: int, constraints, blocks) -> list[str]:
    n_model = sum(t not in ("Falta de ajuste", "Réplica") for t in types)
    n_lof, n_rep = types.count("Falta de ajuste"), types.count("Réplica")
    notes = [T(f"{p} coeficientes no modelo. {n_model} pontos do modelo, {n_lof} para falta de ajuste, "
               f"{n_rep} réplicas.",
               f"{p} model coefficients. {n_model} model points, {n_lof} lack-of-fit points, {n_rep} replicates."),
             T(f"{n_cand} pontos candidatos" + (" (dentro das restrições)." if constraints else "."),
               f"{n_cand} candidate points" + (" (inside the constraints)." if constraints else "."))]
    if blocks is not None:
        sizes = ", ".join(map(str, np.bincount(blocks)[1:]))
        nb = len(set(blocks))
        notes.append(T(f"{nb} blocos com {sizes} corridas. As corridas foram escolhidas considerando o efeito de "
                       "bloco no modelo (D-ótimo em blocos).",
                       f"{nb} blocks with {sizes} runs. The runs were chosen accounting for the block effect in "
                       "the model (blocked D-optimal)."))
    if len(idx) <= p + (0 if blocks is None else len(set(blocks)) - 1):
        notes.append(T("Sem graus de liberdade para o erro: adicione réplicas e pontos de falta de ajuste.",
                       "No degrees of freedom for error: add replicates and lack-of-fit points."))
    return notes


def build_d_optimal(
    factors: list[Factor],
    responses: list[str],
    *,
    order: str = "quadratic",
    n_model: int | None = None,
    n_lof: int = 0,
    n_rep: int = 0,
    n_blocks: int = 1,
    constraints: list[str] | None = None,
    randomize: bool = True,
    seed: int | None = None,
):
    C = process_candidates(factors, constraints)
    idx, types, blocks, p = select_design(C, factors, order, n_model=n_model, n_lof=n_lof, n_rep=n_rep,
                                          n_blocks=n_blocks, seed=seed)
    df = assemble_frame(C[idx], types, factors, responses, blocks, randomize, seed)
    model = tr(MODEL_ORDERS[order]).split(" (")[0].lower()
    notes = [T(f"Modelo {model}.", f"{model.capitalize()} model.")] + design_notes(p, idx, types, len(C),
                                                                                   constraints, blocks)
    return df, DesignInfo(kind="dopt", name=T(f"D-ótimo com {len(df)} corridas", f"D-optimal with {len(df)} runs"),
                          n_runs=len(df), notes=notes)
