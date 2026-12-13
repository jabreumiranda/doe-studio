"""Factors, unit conversion and classical process designs.

Coded units: numeric factors use -1 / +1 for the low / high values typed by the user, categorical
factors are stored as the level index (0, 1, ...), and mixture components use L-pseudo-components
(0 = lower bound, 1 = whole free proportion).
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .i18n import T, register

# "I" is skipped because it denotes the identity in defining relations.
LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"

NUMERIC, CATEGORICAL, MIXTURE = "numeric", "categorical", "mixture"
KIND_LABELS = {NUMERIC: "Numérico", CATEGORICAL: "Categórico"}

DESIGN_TYPES = {
    "full2": "Fatorial completo 2 níveis (2^k)",
    "fullgen": "Fatorial completo multinível",
    "frac": "Fatorial fracionado 2^(k-p)",
    "pb": "Plackett-Burman (triagem)",
    "bbd": "Box-Behnken",
    "ccd": "Composto central (CCD)",
    "dopt": "D-ótimo (região restrita / modelo sob medida)",
}

CCD_TYPES = {
    "CCC": "Circunscrito (CCC) - rotacionável, pontos axiais além dos limites",
    "CCI": "Inscrito (CCI) - pontos axiais nos limites digitados",
    "CCF": "Face centrada (CCF) - alpha = 1, apenas 3 níveis por fator",
}

register(dict(zip(DESIGN_TYPES.values(), [
    "Two-level full factorial (2^k)", "General (multilevel) full factorial", "Fractional factorial 2^(k-p)",
    "Plackett-Burman (screening)", "Box-Behnken", "Central composite (CCD)",
    "D-optimal (constrained region / custom model)"])))
register(dict(zip(CCD_TYPES.values(), [
    "Circumscribed (CCC) - rotatable, axial points beyond the limits",
    "Inscribed (CCI) - axial points at the typed limits",
    "Face-centered (CCF) - alpha = 1, only 3 levels per factor"])))

# Minimum-aberration generators (Montgomery, Design and Analysis of Experiments).
# Letters refer to the base factors of the 2^(k-p) design.
FRACTIONAL_GENERATORS: dict[tuple[int, int], list[str]] = {
    (3, 1): ["AB"],
    (4, 1): ["ABC"],
    (5, 1): ["ABCD"],
    (5, 2): ["AB", "AC"],
    (6, 1): ["ABCDE"],
    (6, 2): ["ABC", "BCD"],
    (6, 3): ["AB", "AC", "BC"],
    (7, 1): ["ABCDEF"],
    (7, 2): ["ABCD", "ABDE"],
    (7, 3): ["ABC", "BCD", "ACD"],
    (7, 4): ["AB", "AC", "BC", "ABC"],
    (8, 2): ["ABCD", "ABEF"],
    (8, 3): ["ABC", "ABD", "BCDE"],
    (8, 4): ["BCD", "ACD", "ABC", "ABD"],
    (9, 3): ["ABCD", "ACEF", "CDEF"],
    (9, 4): ["BCDE", "ACDE", "ABDE", "ABCE"],
    (10, 4): ["ABCD", "ABCE", "ABDF", "ACDEF"],
    (10, 5): ["ABCD", "ABCE", "ABDE", "ACDE", "BCDE"],
}

PB_GENERATORS = {
    12: "++-+++---+-",
    20: "++--++++-+-+----++-",
    24: "+++++-+-++--++--+-+----",
}


@dataclass
class Factor:
    name: str
    low: float = -1.0
    high: float = 1.0
    unit: str = ""
    kind: str = NUMERIC
    levels: list[str] = field(default_factory=list)
    mix_scale: float = 1.0

    @property
    def is_categorical(self) -> bool:
        return self.kind == CATEGORICAL

    @property
    def center(self) -> float:
        if self.kind == CATEGORICAL:
            return 0.0
        if self.kind == MIXTURE:
            return self.low
        return (self.low + self.high) / 2.0

    @property
    def half_range(self) -> float:
        if self.kind == CATEGORICAL:
            return 1.0
        if self.kind == MIXTURE:
            return self.mix_scale
        return (self.high - self.low) / 2.0

    def to_real(self, coded):
        return np.asarray(coded, float) * self.half_range + self.center

    def to_coded(self, real):
        return (np.asarray(real, float) - self.center) / self.half_range


@dataclass
class DesignInfo:
    kind: str
    name: str
    n_runs: int
    notes: list[str] = field(default_factory=list)
    alias: list[str] = field(default_factory=list)


def label_str(v) -> str:
    if isinstance(v, (float, np.floating)) and np.isfinite(v) and float(v).is_integer():
        return str(int(v))
    return str(v).strip()


def mixture_idx(factors: list[Factor]) -> list[int]:
    return [i for i, f in enumerate(factors) if f.kind == MIXTURE]


def process_idx(factors: list[Factor]) -> list[int]:
    return [i for i, f in enumerate(factors) if f.kind != MIXTURE]


def is_mixture(factors: list[Factor]) -> bool:
    """True when the experiment has mixture components (alone or combined with process factors)."""
    return len(mixture_idx(factors)) >= 2


def is_combined(factors: list[Factor]) -> bool:
    return is_mixture(factors) and bool(process_idx(factors))


def mixture_factors(names, lows, highs, total: float, unit: str = "") -> list[Factor]:
    lows = [float(v) for v in lows]
    highs = [float(v) for v in highs]
    if len(names) < 2:
        raise ValueError(T("Uma mistura precisa de pelo menos 2 componentes.",
                           "A mixture needs at least 2 components."))
    if any(h < lo for lo, h in zip(lows, highs)) or any(lo < 0 for lo in lows):
        raise ValueError(T("Em cada componente: 0 <= mínimo <= máximo.", "For each component: 0 <= min <= max."))
    scale = total - sum(lows)
    if scale <= 0:
        raise ValueError(T("A soma dos mínimos deve ser menor que o total da mistura.",
                           "The sum of the minimums must be smaller than the mixture total."))
    if sum(highs) < total - 1e-9:
        raise ValueError(T("A soma dos máximos deve ser maior ou igual ao total da mistura.",
                           "The sum of the maximums must be at least the mixture total."))
    highs = [min(h, lo + scale) for lo, h in zip(lows, highs)]
    return [Factor(n, lo, h, unit, MIXTURE, mix_scale=scale) for n, lo, h in zip(names, lows, highs)]


def mixture_total(factors: list[Factor]) -> float:
    mix = [f for f in factors if f.kind == MIXTURE]
    return sum(f.low for f in mix) + mix[0].mix_scale


def coded_to_real(coded: np.ndarray, factors: list[Factor]) -> np.ndarray:
    """Numeric conversion (categorical columns stay as level indices)."""
    c = np.array([f.center for f in factors])
    h = np.array([f.half_range for f in factors])
    return np.asarray(coded, float) * h + c


def real_to_coded(real: np.ndarray, factors: list[Factor]) -> np.ndarray:
    c = np.array([f.center for f in factors])
    h = np.array([f.half_range for f in factors])
    return (np.asarray(real, float) - c) / h


def coded_to_frame(coded: np.ndarray, factors: list[Factor]) -> pd.DataFrame:
    out = {}
    for j, f in enumerate(factors):
        if f.is_categorical:
            out[f.name] = [f.levels[int(round(v))] for v in coded[:, j]]
        else:
            out[f.name] = _round_sig(f.to_real(coded[:, j]))
    return pd.DataFrame(out)


def frame_to_coded(df: pd.DataFrame, factors: list[Factor]) -> np.ndarray:
    cols = []
    for f in factors:
        if f.is_categorical:
            lut = {lv: i for i, lv in enumerate(f.levels)}
            labels = df[f.name].map(label_str)
            bad = sorted(set(labels) - set(lut))
            if bad:
                raise ValueError(T(f"Fator {f.name}: níveis não cadastrados {bad}.",
                                   f"Factor {f.name}: unknown levels {bad}."))
            cols.append(labels.map(lut).to_numpy(float))
        else:
            cols.append(f.to_coded(pd.to_numeric(df[f.name], errors="coerce").to_numpy(float)))
    return np.column_stack(cols) if cols else np.zeros((len(df), 0))


# --------------------------------------------------------------------------- #
# Basic building blocks
# --------------------------------------------------------------------------- #
def two_level_full(k: int) -> np.ndarray:
    """2^k design in standard (Yates) order: first factor alternates fastest."""
    m = np.array(list(itertools.product([-1.0, 1.0], repeat=k)))
    return m[:, ::-1].copy()


def general_full_factorial(levels: list[int]) -> np.ndarray:
    grids = [np.linspace(-1.0, 1.0, n) for n in levels]
    m = np.array(list(itertools.product(*grids[::-1])))
    return m[:, ::-1].copy()


def _letter_index(ch: str) -> int:
    return "ABCDEFGHJKLMNOPQRSTUVWXYZ".index(ch)


def _word(w) -> str:
    return "".join(LETTERS[i] for i in sorted(w)) or "I"


def defining_relation(k: int, p: int) -> list[frozenset[int]]:
    if p == 0:
        return []
    gens = FRACTIONAL_GENERATORS[(k, p)]
    base = k - p
    gen_words = [frozenset(_letter_index(ch) for ch in g) | {base + i} for i, g in enumerate(gens)]
    words: set[frozenset[int]] = set()
    for r in range(1, len(gen_words) + 1):
        for combo in itertools.combinations(gen_words, r):
            w: frozenset[int] = frozenset()
            for x in combo:
                w = w ^ x
            words.add(w)
    return sorted(words, key=lambda w: (len(w), sorted(w)))


def fractional_factorial(k: int, p: int) -> tuple[np.ndarray, int, list[str]]:
    """Returns (coded matrix, resolution, alias lines)."""
    gens = FRACTIONAL_GENERATORS[(k, p)]
    base = two_level_full(k - p)
    cols = [base[:, i] for i in range(k - p)]
    for g in gens:
        cols.append(np.prod([base[:, _letter_index(ch)] for ch in g], axis=0))
    m = np.column_stack(cols)
    words = defining_relation(k, p)
    resolution = min(len(w) for w in words)
    return m, resolution, alias_structure(k, words)


def alias_structure(k: int, words: list[frozenset[int]], max_len: int = 3) -> list[str]:
    lines = ["I = " + " = ".join(_word(w) for w in words)]
    effects = [frozenset([i]) for i in range(k)] + [frozenset(c) for c in itertools.combinations(range(k), 2)]
    seen: set[frozenset[int]] = set()
    for e in effects:
        if e in seen:
            continue
        aliases = sorted({e ^ w for w in words}, key=lambda a: (len(a), sorted(a)))
        aliases = [a for a in aliases if len(a) <= max_len]
        seen.add(e)
        seen.update(aliases)
        lines.append(" = ".join([_word(e)] + [_word(a) for a in aliases]))
    return lines


def fractional_options(k: int) -> list[tuple[int, int, int]]:
    """Available (p, runs, resolution) for k factors."""
    out = []
    for (kk, p) in sorted(FRACTIONAL_GENERATORS):
        if kk == k:
            words = defining_relation(k, p)
            out.append((p, 2 ** (k - p), min(len(w) for w in words)))
    return out


def _sylvester(n: int) -> np.ndarray:
    h = np.array([[1.0]])
    while h.shape[0] < n:
        h = np.block([[h, h], [h, -h]])
    return h


def plackett_burman(k: int) -> np.ndarray:
    for n in (8, 12, 16, 20, 24):
        if n - 1 >= k:
            break
    else:
        raise ValueError(T("Plackett-Burman disponível para até 23 fatores.",
                           "Plackett-Burman is available for up to 23 factors."))
    if n in (8, 16):
        m = _sylvester(n)[:, 1:]
    else:
        g = np.array([1.0 if c == "+" else -1.0 for c in PB_GENERATORS[n]])
        rows = [np.roll(g, i) for i in range(n - 1)]
        rows.append(-np.ones(n - 1))
        m = np.array(rows)
    return m[:, :k]


def box_behnken(k: int) -> np.ndarray:
    if k < 3:
        raise ValueError(T("Box-Behnken requer pelo menos 3 fatores numéricos.",
                           "Box-Behnken needs at least 3 numeric factors."))
    rows = []
    for i, j in itertools.combinations(range(k), 2):
        for a, b in itertools.product([-1.0, 1.0], repeat=2):
            r = np.zeros(k)
            r[i], r[j] = a, b
            rows.append(r)
    return np.array(rows)


def _bbd_pair_list(k: int) -> list[tuple[int, int]]:
    return list(itertools.combinations(range(k), 2))


def bbd_orthogonal_block_map(k: int, n_blocks: int) -> dict[tuple[int, int], int]:
    """Map each edge-pair of an all-pairs Box-Behnken to a block (1..n_blocks).

    Orthogonal schemes (Box & Behnken 1960; same choices as Minitab for these k):
    - k = 4 → 3 blocks (three perfect matchings of K4);
    - k = 5 → 2 blocks (two complementary 5-cycles).

    For other k the all-pairs construction used here has no equal-sized orthogonal
    partition of the pairs (k = 3 cannot be orthogonally blocked). Use replicates as
    blocks instead.
    """
    pairs = _bbd_pair_list(k)
    if n_blocks == 1:
        return {p: 1 for p in pairs}
    if k == 4 and n_blocks == 3:
        # Perfect matchings: AB|CD, AC|BD, AD|BC
        groups = [
            [(0, 1), (2, 3)],
            [(0, 2), (1, 3)],
            [(0, 3), (1, 2)],
        ]
    elif k == 5 and n_blocks == 2:
        # Two 5-cycles covering every edge of K5 once
        groups = [
            [(0, 1), (1, 2), (2, 3), (3, 4), (0, 4)],
            [(0, 2), (2, 4), (1, 4), (1, 3), (0, 3)],
        ]
    else:
        raise ValueError(T(f"Box-Behnken com {k} fatores não admite {n_blocks} blocos ortogonais "
                           "(use 1 bloco, ou réplicas como blocos).",
                           f"Box-Behnken with {k} factors does not allow {n_blocks} orthogonal "
                           "blocks (use 1 block, or replicates as blocks)."))
    out: dict[tuple[int, int], int] = {}
    for b, group in enumerate(groups, start=1):
        for p in group:
            key = tuple(sorted(p))
            if key in out:
                raise ValueError("Internal error: overlapping BBD block groups")
            out[key] = b
    if set(out) != set(pairs):
        raise ValueError("Internal error: BBD block map does not cover all pairs")
    return out


def box_behnken_blocks(k: int, n_blocks: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Box-Behnken edge points and their block labels (1..n_blocks). Centers are separate."""
    mapping = bbd_orthogonal_block_map(k, n_blocks)
    rows, blk = [], []
    for (i, j), b in mapping.items():
        for a, c in itertools.product([-1.0, 1.0], repeat=2):
            r = np.zeros(k)
            r[i], r[j] = a, c
            rows.append(r)
            blk.append(b)
    return np.array(rows), np.array(blk, int)


def _ccd_factorial_p(k: int) -> int:
    return 0 if k <= 5 else {6: 1, 7: 1, 8: 2}[k]


def ccd_alpha(k: int) -> float:
    return float((2 ** (k - _ccd_factorial_p(k))) ** 0.25)


def central_composite(k: int, ccd_type: str = "CCC") -> tuple[np.ndarray, np.ndarray, float]:
    """Returns (factorial portion, axial portion, alpha)."""
    if not 2 <= k <= 8:
        raise ValueError(T("CCD disponível para 2 a 8 fatores numéricos.",
                           "CCD is available for 2 to 8 numeric factors."))
    p = _ccd_factorial_p(k)
    fact = two_level_full(k) if p == 0 else fractional_factorial(k, p)[0]
    alpha = 1.0 if ccd_type == "CCF" else len(fact) ** 0.25
    axial = []
    for i in range(k):
        for s in (-1.0, 1.0):
            r = np.zeros(k)
            r[i] = s * alpha
            axial.append(r)
    axial = np.array(axial)
    if ccd_type == "CCI":
        fact, axial = fact / alpha, axial / alpha
    return fact, axial, alpha


# --------------------------------------------------------------------------- #
# Blocking of two-level designs by confounding
# --------------------------------------------------------------------------- #
def _effect_len_table(m: int, k: int, words: list[frozenset[int]]) -> dict[frozenset[int], int]:
    """For every base word, the length of the shortest effect aliased with it."""
    table = {}
    for r in range(1, m + 1):
        for c in itertools.combinations(range(m), r):
            w = frozenset(c)
            table[w] = min([len(w)] + [len(w ^ d) for d in words])
    return table


def block_generators(k: int, p: int, n_blocks: int) -> tuple[list[frozenset[int]], int]:
    """Chooses block generators (words in the base factors) that confound the highest-order effects.

    Returns the generators and the order of the lowest-order effect confounded with blocks.
    """
    b = int(round(np.log2(n_blocks)))
    m = k - p
    if 2 ** b != n_blocks or b < 1 or b >= m:
        raise ValueError(T("Número de blocos inválido para este planejamento.",
                           "Invalid number of blocks for this design."))
    words = defining_relation(k, p)
    lens = _effect_len_table(m, k, words)
    cands = sorted(lens, key=lambda w: (-lens[w], sorted(w)))

    def score(gens):
        group = []
        for r in range(1, len(gens) + 1):
            for sub in itertools.combinations(gens, r):
                w: frozenset[int] = frozenset()
                for x in sub:
                    w = w ^ x
                if not w:
                    return None
                group.append(lens[w])
        return (min(group), -group.count(min(group)))

    n_combos = 1
    for i in range(b):
        n_combos = n_combos * (len(cands) - i) // (i + 1)
    best, best_s = None, None
    if n_combos <= 60000:
        for gens in itertools.combinations(cands, b):
            s = score(gens)
            if s is not None and (best_s is None or s > best_s):
                best, best_s = list(gens), s
    else:
        chosen: list[frozenset[int]] = []
        for _ in range(b):
            opts = [(score(chosen + [c]), c) for c in cands if c not in chosen]
            opts = [o for o in opts if o[0] is not None]
            chosen.append(max(opts, key=lambda o: o[0])[1])
        best, best_s = chosen, score(chosen)
    return best, best_s[0]


def block_labels(base_part: np.ndarray, gens: list[frozenset[int]]) -> np.ndarray:
    """Block number (1..2^b) of each run of a two-level design, from its base columns."""
    out = np.zeros(len(base_part), int)
    for i, g in enumerate(gens):
        sign = np.prod(base_part[:, sorted(g)], axis=1)
        out += (sign > 0).astype(int) * (2 ** i)
    return out + 1


def block_options(kind: str, k: int, p: int = 0) -> list[int]:
    """Block counts available for each design family.

    - full2 / frac: confounding of high-order interactions (powers of 2);
    - ccd: factorial / axial split (2, 3 or 5 blocks);
    - bbd: orthogonal pair-grouping where the all-pairs construction allows it
      (k=4 → 3 blocks; k=5 → 2 blocks; k=3 and others → only 1, use replicates as blocks);
    - pb / fullgen: no intrinsic blocking here (use ``blocks_by_replicate``).

    ``k`` = number of factors of the two-level base (or numeric factors for CCD/BBD).
    """
    opts = [1]
    if kind in ("full2", "frac"):
        m = k - p
        opts += [2 ** b for b in range(1, 4) if b < m]
    elif kind == "ccd" and 2 <= k <= 8:
        opts += [2]
        if k >= 3:
            opts += [3]
        if k >= 4:
            opts += [5]
    elif kind == "bbd":
        if k == 4:
            opts += [3]
        elif k == 5:
            opts += [2]
    return opts


# --------------------------------------------------------------------------- #
# Public entry point for process designs
# --------------------------------------------------------------------------- #
def _round_sig(x: np.ndarray, sig: int = 6) -> np.ndarray:
    f = np.vectorize(lambda v: float(f"{v:.{sig}g}"))
    return f(np.asarray(x, float))


def assemble_frame(
    coded: np.ndarray,
    types: list[str],
    factors: list[Factor],
    responses: list[str],
    blocks: np.ndarray | None = None,
    randomize: bool = True,
    seed: int | None = None,
) -> pd.DataFrame:
    n = len(coded)
    df = pd.DataFrame({"Ordem Padrão": np.arange(1, n + 1), "Tipo de Ponto": types})
    if blocks is not None and len(np.unique(blocks)) > 1:
        df["Bloco"] = np.asarray(blocks, int)
    real = coded_to_frame(coded, factors)
    for c in real.columns:
        df[c] = real[c].to_numpy()
    for r in responses:
        df[r] = np.nan
    rng = np.random.default_rng(seed)
    key = rng.random(n) if randomize else np.arange(n, dtype=float)
    if "Bloco" in df:
        order = np.lexsort((key, df["Bloco"].to_numpy()))
    else:
        order = np.argsort(key, kind="stable")
    df = df.iloc[order].reset_index(drop=True)
    df.insert(1, "Ordem Execução", np.arange(1, n + 1))
    return df


def build_design(
    kind: str,
    factors: list[Factor],
    responses: list[str],
    *,
    center_points: int = 0,
    replicates: int = 1,
    randomize: bool = True,
    seed: int | None = None,
    levels: list[int] | None = None,
    fraction_p: int = 1,
    ccd_type: str = "CCC",
    n_blocks: int = 1,
    blocks_by_replicate: bool = False,
) -> tuple[pd.DataFrame, DesignInfo]:
    """n_blocks > 1 applies design-specific orthogonal blocking (factorial confounding,
    CCD factorial/axial split, or Box-Behnken pair groups). blocks_by_replicate makes each
    replicate a block instead (any design)."""
    k = len(factors)
    num = [i for i, f in enumerate(factors) if not f.is_categorical]
    cat = [i for i, f in enumerate(factors) if f.is_categorical]
    notes: list[str] = []
    alias: list[str] = []
    replicates = max(1, int(replicates))
    blocks_by_rep = blocks_by_replicate and replicates > 1
    if blocks_by_rep:
        n_blocks = 1
    blocked = blocks_by_rep or n_blocks > 1

    def cat_combos():
        return list(itertools.product(*[range(len(factors[i].levels)) for i in cat])) or [()]

    def place(num_part: np.ndarray, combo=()) -> np.ndarray:
        out = np.zeros((len(num_part), k))
        out[:, num] = num_part
        for i, lv in zip(cat, combo):
            out[:, i] = lv
        return out

    rows: list[np.ndarray] = []
    types: list[str] = []
    blk: list[int] = []

    if kind in ("full2", "frac", "pb"):
        for i in cat:
            if len(factors[i].levels) != 2:
                raise ValueError(T(f"O fator categórico {factors[i].name} precisa ter exatamente 2 níveis "
                                   "neste planejamento (use fatorial multinível ou D-ótimo).",
                                   f"Categorical factor {factors[i].name} must have exactly 2 levels in this "
                                   "design (use a multilevel factorial or D-optimal)."))
        p = 0
        if kind == "full2":
            base = two_level_full(k)
            name = T(f"Fatorial completo 2^{k}", f"2^{k} full factorial")
        elif kind == "frac":
            p = fraction_p
            base, res, alias = fractional_factorial(k, p)
            roman = {3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII"}.get(res, str(res))
            name = T(f"Fatorial fracionado 2^({k}-{p}) resolução {roman}",
                     f"2^({k}-{p}) fractional factorial, resolution {roman}")
            if res == 3:
                notes.append(T("Resolução III: efeitos principais confundidos com interações de 2 fatores.",
                               "Resolution III: main effects aliased with two-factor interactions."))
            elif res == 4:
                notes.append(T("Resolução IV: interações de 2 fatores confundidas entre si.",
                               "Resolution IV: two-factor interactions aliased with each other."))
        else:
            base = plackett_burman(k)
            name = T(f"Plackett-Burman com {len(base)} corridas", f"Plackett-Burman with {len(base)} runs")
            notes.append(T("Plackett-Burman estima apenas efeitos principais (triagem).",
                           "Plackett-Burman estimates main effects only (screening)."))
        bl = np.ones(len(base), int)
        if n_blocks > 1:
            if kind == "pb":
                raise ValueError(T("Blocos em Plackett-Burman: use réplicas como blocos.",
                                   "Blocks in Plackett-Burman: use replicates as blocks."))
            gens, order = block_generators(k, p, n_blocks)
            bl = block_labels(base[:, : k - p], gens)
            conf = []
            for r in range(1, len(gens) + 1):
                for sub in itertools.combinations(gens, r):
                    w: frozenset[int] = frozenset()
                    for x in sub:
                        w = w ^ x
                    conf.append(_word(w))
            notes.append(T(f"{n_blocks} blocos. Efeitos confundidos com blocos: {', '.join(conf)}.",
                           f"{n_blocks} blocks. Effects confounded with blocks: {', '.join(conf)}."))
            if order <= 2:
                notes.append(T("Atenção: há efeitos de ordem <= 2 confundidos com blocos.",
                               "Warning: effects of order <= 2 are confounded with blocks."))
        coded = base.copy()
        for i in cat:
            coded[:, i] = (base[:, i] > 0).astype(float)
        nb = int(bl.max())
        for rep in range(replicates):
            rows.append(coded)
            types += ["Fatorial"] * len(coded)
            if blocks_by_rep:
                blk += [rep + 1] * len(coded)
            else:
                blk += list(bl + rep * nb)
        if center_points > 0:
            if not num:
                raise ValueError(T("Pontos centrais exigem pelo menos um fator numérico.",
                                   "Center points need at least one numeric factor."))
            n_blk = sorted(set(blk)) if blocked else [1]
            for b in n_blk:
                for combo in cat_combos():
                    rows.append(place(np.zeros((center_points, len(num))), combo))
                    types += ["Central"] * center_points
                    blk += [b] * center_points
            if cat:
                notes.append(T("Pontos centrais repetidos em cada combinação dos fatores categóricos.",
                               "Center points repeated for every combination of the categorical factors."))
            if len(n_blk) > 1:
                notes.append(T(f"{center_points} ponto(s) central(is) em cada bloco.",
                               f"{center_points} center point(s) in each block."))
    elif kind == "fullgen":
        lv = levels or [3] * k
        grids = []
        for i, f in enumerate(factors):
            grids.append(np.arange(len(f.levels), dtype=float) if f.is_categorical else np.linspace(-1, 1, lv[i]))
        base = np.array(list(itertools.product(*grids[::-1])))[:, ::-1]
        name = T("Fatorial completo ", "Full factorial ") + " x ".join(
            str(len(f.levels) if f.is_categorical else lv[i]) for i, f in enumerate(factors))
        for rep in range(replicates):
            rows.append(base)
            types += ["Fatorial"] * len(base)
            blk += [rep + 1] * len(base)
        if center_points > 0 and num:
            for b in (sorted(set(blk)) if blocked else [1]):
                for combo in cat_combos():
                    rows.append(place(np.zeros((center_points, len(num))), combo))
                    types += ["Central"] * center_points
                    blk += [b] * center_points
    elif kind in ("bbd", "ccd"):
        kn = len(num)
        combos = cat_combos()
        if kind == "bbd":
            name = T(f"Box-Behnken com {kn} fatores numéricos", f"Box-Behnken with {kn} numeric factors")
            if n_blocks > 1 and n_blocks not in block_options("bbd", kn):
                raise ValueError(T(f"Box-Behnken com {kn} fatores não admite {n_blocks} blocos ortogonais.",
                                   f"Box-Behnken with {kn} factors does not allow {n_blocks} orthogonal blocks."))
            edge, edge_blk = box_behnken_blocks(kn, 1 if blocks_by_rep else n_blocks)
            parts = [(edge[edge_blk == b], "Aresta", int(b)) for b in sorted(set(edge_blk))]
            if n_blocks > 1 and not blocks_by_rep:
                notes.append(T(f"{n_blocks} blocos ortogonais (pares de fatores agrupados; "
                               "pontos centrais em cada bloco).",
                               f"{n_blocks} orthogonal blocks (factor pairs grouped; "
                               "center points in every block)."))
        else:
            fact, axial, alpha = central_composite(kn, ccd_type)
            name = T(f"Composto central {ccd_type} com {kn} fatores numéricos",
                     f"Central composite {ccd_type} with {kn} numeric factors")
            if ccd_type == "CCC":
                notes.append(T(f"alpha = {alpha:.4f}: os pontos axiais ficam FORA dos limites digitados.",
                               f"alpha = {alpha:.4f}: the axial points lie OUTSIDE the typed limits."))
            elif ccd_type == "CCI":
                notes.append(T(f"alpha = {alpha:.4f}: os pontos fatoriais foram encolhidos para caber nos limites.",
                               f"alpha = {alpha:.4f}: the factorial points were shrunk to fit inside the limits."))
            if n_blocks > 1:
                nf = n_blocks - 1
                if nf == 1:
                    fb = np.ones(len(fact), int)
                else:
                    pf = _ccd_factorial_p(kn)
                    gens, _ = block_generators(kn, pf, nf)
                    fb = block_labels(np.sign(fact[:, : kn - pf]), gens)
                parts = [(fact[fb == b], "Fatorial", b) for b in range(1, nf + 1)] + [(axial, "Axial", n_blocks)]
                notes.append(T(f"{n_blocks} blocos: parte fatorial em {nf} bloco(s) e pontos axiais no último. "
                               "Pontos centrais em cada bloco.",
                               f"{n_blocks} blocks: factorial part in {nf} block(s) and axial points in the last "
                               "one. Center points in every block."))
            else:
                parts = [(fact, "Fatorial", 1), (axial, "Axial", 1)]
        if cat:
            notes.append(T(f"Planejamento repetido para cada uma das {len(combos)} combinações dos fatores "
                           "categóricos.",
                           f"Design repeated for each of the {len(combos)} combinations of the categorical factors."))
        for rep in range(replicates):
            for combo in combos:
                for part, typ, b in parts:
                    rows.append(place(part, combo))
                    types += [typ] * len(part)
                    blk += [rep + 1 if blocks_by_rep else b] * len(part)
        block_ids = sorted(set(blk))
        if center_points > 0:
            # Same number of centers in every block (needed for orthogonal blocking).
            for b in block_ids:
                for combo in combos:
                    rows.append(place(np.zeros((center_points, kn)), combo))
                    types += ["Central"] * center_points
                    blk += [b] * center_points
            if len(block_ids) > 1:
                notes.append(T(f"{center_points} ponto(s) central(is) em cada bloco.",
                               f"{center_points} center point(s) in each block."))
    else:
        raise ValueError(T(f"Tipo de planejamento desconhecido: {kind}", f"Unknown design type: {kind}"))

    if blocks_by_rep:
        notes.append(T(f"Cada réplica forma um bloco ({replicates} blocos).",
                       f"Each replicate is a block ({replicates} blocks)."))
    coded = np.vstack(rows)
    df = assemble_frame(coded, types, factors, responses, np.array(blk) if blocked else None,
                        randomize, seed)
    return df, DesignInfo(kind=kind, name=name, n_runs=len(df), notes=notes, alias=alias)


# --------------------------------------------------------------------------- #
# Factor tables (UI / Excel)
# --------------------------------------------------------------------------- #
def factors_to_frame(factors: list[Factor]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Nome": [f.name for f in factors],
            "Unidade": [f.unit for f in factors],
            "Tipo": [KIND_LABELS.get(f.kind, "Mistura") for f in factors],
            "Mínimo (-1)": [np.nan if f.is_categorical else f.low for f in factors],
            "Máximo (+1)": [np.nan if f.is_categorical else f.high for f in factors],
            "Níveis (categóricos)": ["; ".join(f.levels) for f in factors],
        }
    )


def parse_levels(text) -> list[str]:
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return []
    sep = ";" if ";" in str(text) else ","
    return [s.strip() for s in str(text).split(sep) if s.strip()]


def frame_to_factors(df: pd.DataFrame) -> list[Factor]:
    """Reads a process factor table. Raises ValueError with a readable message on bad input."""
    out = []
    for _, r in df.iterrows():
        name = str(r.get("Nome", "") or "").strip()
        if not name or name.lower() == "nan":
            continue
        unit = "" if pd.isna(r.get("Unidade")) else str(r.get("Unidade"))
        kind_label = str(r.get("Tipo", "Numérico") or "Numérico")
        if kind_label.startswith("Cat"):
            levels = parse_levels(r.get("Níveis (categóricos)"))
            if len(levels) < 2 or len(set(levels)) != len(levels):
                raise ValueError(T(f"Fator categórico {name}: informe 2 ou mais níveis diferentes "
                                   "separados por ponto e vírgula (ex.: A; B; C).",
                                   f"Categorical factor {name}: type 2 or more different levels separated by "
                                   "semicolons (e.g. A; B; C)."))
            out.append(Factor(name=name, unit=unit, kind=CATEGORICAL, levels=levels))
        else:
            lo, hi = r.get("Mínimo (-1)"), r.get("Máximo (+1)")
            if pd.isna(lo) or pd.isna(hi):
                raise ValueError(T(f"Fator {name}: informe mínimo e máximo.", f"Factor {name}: type low and high."))
            if float(hi) <= float(lo):
                raise ValueError(T(f"Fator {name}: o máximo deve ser maior que o mínimo.",
                                   f"Factor {name}: high must be greater than low."))
            out.append(Factor(name=name, low=float(lo), high=float(hi), unit=unit))
    return out


def frame_to_all_factors(df: pd.DataFrame, total: float | None = None) -> list[Factor]:
    """Factor table that may mix 'Mistura' rows with process rows. Mixture components come first."""
    df = df[df["Nome"].notna() & (df["Nome"].astype(str).str.strip() != "")]
    is_mix = df["Tipo"].astype(str).str.startswith(("Mist", "Mix"))
    mix = df[is_mix]
    out: list[Factor] = []
    if len(mix):
        if total is None:
            raise ValueError(T("Informe o total da mistura.", "Type the mixture total."))
        unit = mix["Unidade"].iloc[0] if "Unidade" in mix else ""
        out = mixture_factors(list(mix["Nome"].astype(str).str.strip()), mix["Mínimo (-1)"].fillna(0),
                              mix["Máximo (+1)"].fillna(total), total, "" if pd.isna(unit) else str(unit))
    return out + frame_to_factors(df[~is_mix])
