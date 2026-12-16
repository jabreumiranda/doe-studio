"""Robustness and design-space analysis from fitted response-surface models.

Independence from desirability: acceptance is evaluated only against user-defined
analytical criteria. Overall desirability is never used as a robustness surrogate.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

import numpy as np
import pandas as pd

from .analysis import FitResult
from .designs import CATEGORICAL, Factor, coded_to_frame, is_mixture
from .i18n import register

# Acceptance modes (internal keys). Labels are shown in English.
register({
    "Confiabilidade": "Reliability",
    "Motivo": "Reason",
    "Elegível DS definitivo": "Definitive design-space eligible",
    "Exploratório": "Exploratory",
    "Transformação": "Transform",
    "N termos": "Terms",
    "p modelo": "Model p-value",
    "p falta de ajuste": "Lack-of-fit p-value",
    "Avaliação p modelo": "Model p assessment",
    "Avaliação R² predito": "Predicted R² assessment",
    "Avaliação falta de ajuste": "Lack-of-fit assessment",
    "Avaliação variância": "Variance assessment",
    "IP ok": "PI ok",
    "Falhas": "Failures",
    "% falhas": "% failures",
    "Mín. aceitável": "Acceptable minimum",
    "Máx. aceitável": "Acceptable maximum",
    "Mín. (codificado)": "Minimum (coded)",
    "Máx. (codificado)": "Maximum (coded)",
    "Limita no mín.": "Limiting at the minimum",
    "Limita no máx.": "Limiting at the maximum",
    "Nominal aceitável": "Nominal point acceptable",
    "Contém nominal": "Contains nominal point",
    "Status do intervalo": "Interval status",
    "Passa": "Passes",
    "Modo": "Mode",
    "Corrida": "Run",
    "Passa previsto": "Predicted pass",
    "Critério": "Criterion",
    "Status modelo": "Model status",
    "d individual": "Individual d",
    "Aceitação": "Acceptance",
    "Observado": "Observed",
    "Erro": "Error",
    "Erro relativo": "Relative error",
    "Passa observado": "Observed pass",
})
MODES = ("min", "max", "range", "target")
MODE_LABELS = {
    "min": "Minimum (≥)",
    "max": "Maximum (≤)",
    "range": "In range",
    "target": "Target ± tolerance",
}

# Analysis modes for simultaneous acceptance.
MEAN_MODE = "mean"
CONSERVATIVE_MODE = "conservative"

# User-facing descriptions of joint criterion acceptance. Not serialized keys.
MEAN_JOINT_NOTE = (
    "Predicted-mean mode: joint criterion acceptance is the intersection of the active "
    "criteria applied to the predicted means. This intersection is not a probability "
    "of joint coverage."
)
MARGINAL_PI_NOTE = (
    "Conservative mode: joint criterion acceptance is the intersection of the active "
    "criteria applied to each response's marginal prediction interval. "
    "It is not a simultaneous 95% prediction region and does not guarantee 95% "
    "joint coverage across responses."
)

# OFAT interval status. The grid search is unchanged; these labels describe it.
OFAT_CONTAINS_NOMINAL = "contains_nominal"
OFAT_DISPLACED = "displaced"
OFAT_NO_ACCEPTABLE_NODE = "no_acceptable_node"
OFAT_NOT_APPLICABLE = "not_applicable"
_OFAT_STATUS_LABEL = {
    OFAT_CONTAINS_NOMINAL: "Acceptable interval contains the nominal point",
    OFAT_DISPLACED: "Acceptable interval does not contain the nominal point",
    OFAT_NO_ACCEPTABLE_NODE: "No acceptable point on this factor",
    OFAT_NOT_APPLICABLE: "Continuous OFAT interval does not apply",
}

# Design-support flags for each evaluated point.
SUPPORT_OK = "supported"
SUPPORT_EDGE = "edge"
SUPPORT_EXTRAP = "extrapolation"
# Hull could not be computed. Not the same claim as "outside the hull".
SUPPORT_INDETERMINATE = "indeterminate"

# Model reliability for design-space use (not the same as ANOVA significance alone).
RELIABLE = "reliable"
MARGINAL = "marginal"
UNRELIABLE = "unreliable"
# Interpolating surface. Exploratory mean predictions only; not a definitive claim.
EXACT_FIT = "exact_fit"

# Per-check record. A missing statistic is not_assessed and is not a pass.
ASSESS_PASSED = "passed"
ASSESS_FAILED = "failed"
ASSESS_NOT_ASSESSED = "not_assessed"
CHECK_MODEL_P = "model_p"
CHECK_PREDICTED_R2 = "predicted_r2"
CHECK_LACK_OF_FIT = "lack_of_fit"
CHECK_VARIANCE = "variance"

# Per-criterion acceptance labels at a point / on the grid.
STATUS_ACCEPTABLE = "acceptable"
STATUS_UNACCEPTABLE = "unacceptable"
STATUS_NOT_EVALUABLE = "not_evaluable"

# Predictive-performance gates for design-space use of a fitted surface.
# These thresholds classify reliability only; they are not changed lightly.
_R2PRED_MIN_USABLE = 0.30   # below → UNRELIABLE (even if overall F is significant)
_R2PRED_STRONG = 0.70       # below (but ≥ min) → MARGINAL (weak prediction)
_R2_GAP_WARN = 0.20         # R²adj − R²pred; with R²pred < 0.50 → UNRELIABLE


@dataclass
class AcceptanceCriterion:
    """User-defined acceptance rule for one response (not a desirability goal)."""

    response: str
    mode: str = "min"
    low: float | None = None
    high: float | None = None
    target: float | None = None
    importance: float = 1.0  # ranking/visualization only — never used as global D
    active: bool = True

    def normalized(self) -> "AcceptanceCriterion":
        mode = self.mode if self.mode in MODES else "min"
        low, high, target = self.low, self.high, self.target
        if mode == "target" and target is not None and low is not None and high is None:
            # Interpret low as half-width when only one bound given.
            half = abs(float(low))
            low, high = float(target) - half, float(target) + half
        if mode == "target" and target is not None and high is not None and low is None:
            half = abs(float(high))
            low, high = float(target) - half, float(target) + half
        return AcceptanceCriterion(
            response=self.response, mode=mode, low=low, high=high, target=target,
            importance=float(self.importance), active=bool(self.active),
        )

    def is_complete(self) -> bool:
        """True when enough limits are present to evaluate the chosen mode."""
        c = self.normalized()
        if c.mode == "min":
            return c.low is not None and np.isfinite(c.low)
        if c.mode == "max":
            return c.high is not None and np.isfinite(c.high)
        if c.mode == "range":
            return (c.low is not None and c.high is not None
                    and np.isfinite(c.low) and np.isfinite(c.high) and c.high >= c.low)
        if c.mode == "target":
            if c.target is None or not np.isfinite(c.target):
                return False
            return (c.low is not None and c.high is not None
                    and np.isfinite(c.low) and np.isfinite(c.high) and c.high >= c.low)
        return False

    def to_dict(self) -> dict:
        d = asdict(self.normalized())
        for k in ("low", "high", "target", "importance"):
            v = d[k]
            if isinstance(v, float) and not np.isfinite(v):
                d[k] = None
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "AcceptanceCriterion":
        return cls(
            response=str(d["response"]),
            mode=str(d.get("mode", "min")),
            low=_opt_float(d.get("low")),
            high=_opt_float(d.get("high")),
            target=_opt_float(d.get("target")),
            importance=float(d.get("importance", 1.0) or 1.0),
            active=bool(d.get("active", True)),
        )


def _opt_float(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if np.isfinite(x) else None


def default_criteria_for_responses(responses: Iterable[str]) -> list[AcceptanceCriterion]:
    """Inactive criteria with no limits.

    No domain-specific example is preloaded. The user sets the mode, the limits,
    and whether each response participates in the acceptance rule.
    """
    return [
        AcceptanceCriterion(response=r, mode="min", active=False)
        for r in responses
    ]


def criteria_to_frame(criteria: list[AcceptanceCriterion]) -> pd.DataFrame:
    rows = []
    for c in criteria:
        c = c.normalized()
        rows.append({
            "Resposta": c.response,
            "Modo": c.mode,
            "Limite inferior": c.low if c.low is not None else np.nan,
            "Limite superior": c.high if c.high is not None else np.nan,
            "Alvo": c.target if c.target is not None else np.nan,
            "Importância": c.importance,
            "Ativo": c.active,
        })
    return pd.DataFrame(rows)


def criteria_from_frame(df: pd.DataFrame) -> list[AcceptanceCriterion]:
    out = []
    for _, row in df.iterrows():
        out.append(AcceptanceCriterion(
            response=str(row["Resposta"]),
            mode=str(row.get("Modo", "min")),
            low=_opt_float(row.get("Limite inferior")),
            high=_opt_float(row.get("Limite superior")),
            target=_opt_float(row.get("Alvo")),
            importance=float(row["Importância"]) if pd.notna(row.get("Importância")) else 1.0,
            active=bool(row["Ativo"]) if "Ativo" in row and pd.notna(row["Ativo"]) else True,
        ))
    return out


def _limit_tol(low: float | None, high: float | None) -> float:
    """Tiny absolute tolerance so a prediction sitting on a limit is not flipped by float noise."""
    vals = [abs(float(v)) for v in (low, high) if v is not None and np.isfinite(v)]
    span = abs(float(high) - float(low)) if (low is not None and high is not None
                                             and np.isfinite(low) and np.isfinite(high)) else 0.0
    return 1e-10 * max([1.0, span] + vals)


def evaluate_value(y: float, criterion: AcceptanceCriterion) -> bool:
    """Pass/fail for a scalar predicted (or observed) value."""
    c = criterion.normalized()
    if not c.is_complete() or not np.isfinite(y):
        return False
    tol = _limit_tol(c.low, c.high)
    if c.mode == "min":
        return float(y) >= float(c.low) - tol
    if c.mode == "max":
        return float(y) <= float(c.high) + tol
    # range and target (after normalization both use [low, high])
    return float(c.low) - tol <= float(y) <= float(c.high) + tol


def evaluate_array(y: np.ndarray, criterion: AcceptanceCriterion) -> np.ndarray:
    c = criterion.normalized()
    y = np.asarray(y, float)
    if not c.is_complete():
        return np.zeros(len(y), dtype=bool)
    tol = _limit_tol(c.low, c.high)
    if c.mode == "min":
        return np.isfinite(y) & (y >= float(c.low) - tol)
    if c.mode == "max":
        return np.isfinite(y) & (y <= float(c.high) + tol)
    return np.isfinite(y) & (y >= float(c.low) - tol) & (y <= float(c.high) + tol)


def evaluate_interval(lo: np.ndarray, hi: np.ndarray, criterion: AcceptanceCriterion) -> np.ndarray:
    """Conservative rule: the entire [lo, hi] interval must lie inside acceptance limits."""
    c = criterion.normalized()
    lo = np.asarray(lo, float)
    hi = np.asarray(hi, float)
    ok = np.isfinite(lo) & np.isfinite(hi)
    if not c.is_complete():
        return np.zeros(len(lo), dtype=bool)
    if c.mode == "min":
        return ok & (lo >= float(c.low))
    if c.mode == "max":
        return ok & (hi <= float(c.high))
    return ok & (lo >= float(c.low)) & (hi <= float(c.high))


def active_complete_criteria(criteria: list[AcceptanceCriterion]) -> list[AcceptanceCriterion]:
    return [c.normalized() for c in criteria if c.active and c.is_complete()]


@dataclass
class ModelAvailability:
    response: str
    available: bool
    reason: str = ""
    intervals_ok: bool = False
    warnings: list[str] = field(default_factory=list)
    reliability: str = UNRELIABLE
    reliability_reasons: list[str] = field(default_factory=list)
    assessments: dict[str, str] = field(default_factory=dict)

    @property
    def design_space_ok(self) -> bool:
        """Definitive Design Space eligibility: RELIABLE models only."""
        return self.available and self.reliability == RELIABLE

    @property
    def exploratory_ok(self) -> bool:
        """Exploratory maps/tables: RELIABLE, MARGINAL, or EXACT_FIT (never UNRELIABLE)."""
        return self.available and self.reliability in (RELIABLE, MARGINAL, EXACT_FIT)


def _anova_p(fit: FitResult, fonte: str) -> float:
    if fit.anova is None or "Fonte" not in fit.anova.columns:
        return float("nan")
    hit = fit.anova.loc[fit.anova["Fonte"] == fonte, "p-valor"]
    if len(hit) == 0:
        return float("nan")
    return float(hit.iloc[0])


def assess_fit_reliability(fit: FitResult) -> tuple[str, list[str]]:
    """Classify model reliability for Design Space use.

    Exact decision order (alpha = fit.alpha, default 0.05):

    UNRELIABLE if any of:
      1. df_resid < 0 (overspecified)
      2. df_resid == 0 and not exact_fit (cannot validate)
      3. overall model F p ≥ alpha (nonsignificant; skipped when exact_fit)
      4. R²pred < 0
      5. 0 ≤ R²pred < _R2PRED_MIN_USABLE (0.30)
      6. (R²adj − R²pred) > _R2_GAP_WARN (0.20) AND R²pred < 0.50

    Else MARGINAL if any of:
      7. lack-of-fit p < alpha
      8. Breusch–Pagan/Koenker p < alpha
      9. R²pred < _R2PRED_STRONG (0.70)

    Else RELIABLE.

    An exact fit returns EXACT_FIT before those gates. Point predictions remain
    available for exploration. The status is not definitive, and prediction
    intervals stay ineligible.

    A missing model p-value, predicted R², lack-of-fit p-value, or variance
    p-value does not by itself change this label. assess_check_status records
    that check as not_assessed.

    Not currently used in this classifier (reported elsewhere / recommended later):
      Cook's distance, normality tests, VIF, residual plots.
    """
    reasons: list[str] = []
    alpha = float(fit.alpha)
    st = fit.stats or {}
    r2adj = float(st.get("R² ajustado", np.nan))
    r2pred = float(st.get("R² predito", np.nan))
    bp = float(st.get("Breusch-Pagan (p)", np.nan))
    p_model = _anova_p(fit, "Modelo")
    p_lof = _anova_p(fit, "  Falta de ajuste")

    if fit.df_resid < 0:
        return UNRELIABLE, [("Negative residual df (overspecified model).")]

    if fit.exact_fit:
        # Deterministic surface on the training data. Mean maps stay exploratory.
        return EXACT_FIT, [("Exact fit on the training data (intervals unavailable; not a definitive claim).")]

    if fit.df_resid == 0:
        return UNRELIABLE, [("No residual degrees of freedom to validate the model.")]

    if np.isfinite(p_model) and p_model >= alpha:
        reasons.append((f"Model not significant (p = {p_model:.4f})."))
    if np.isfinite(r2pred) and r2pred < 0:
        reasons.append((f"Negative predicted R² ({r2pred:.3f}): the mean predicts better than the model."))
    if np.isfinite(r2pred) and 0 <= r2pred < _R2PRED_MIN_USABLE:
        reasons.append((f"Predicted R² too low ({r2pred:.3f}) for design-space use."))
    if (np.isfinite(r2adj) and np.isfinite(r2pred)
            and (r2adj - r2pred) > _R2_GAP_WARN and r2pred < 0.50):
        reasons.append((f"Predicted R² ({r2pred:.3f}) well below adjusted R² ({r2adj:.3f})."))
    if reasons:
        return UNRELIABLE, reasons

    marginal: list[str] = []
    if np.isfinite(p_lof) and p_lof < alpha:
        marginal.append((f"Significant lack of fit (p = {p_lof:.4g})."))
    if np.isfinite(bp) and bp < alpha:
        marginal.append((f"Heteroscedasticity (Breusch–Pagan/Koenker p = {bp:.4f})."))
    if np.isfinite(r2pred) and r2pred < _R2PRED_STRONG:
        marginal.append((f"Moderate predicted R² ({r2pred:.3f})."))
    if marginal:
        return MARGINAL, marginal
    return RELIABLE, []


def _assess_one(value: float, *, failed: bool) -> str:
    """passed or failed when value is finite; not_assessed when it was not computed."""
    if not np.isfinite(value):
        return ASSESS_NOT_ASSESSED
    return ASSESS_FAILED if failed else ASSESS_PASSED


def assess_check_status(fit: FitResult) -> dict[str, str]:
    """Passed, failed, or not assessed for the four reliability checks.

    This record does not change assess_fit_reliability. A missing statistic is
    not_assessed and is not described as passed.
    """
    alpha = float(fit.alpha)
    st = fit.stats or {}
    r2adj = float(st.get("R² ajustado", np.nan))
    r2pred = float(st.get("R² predito", np.nan))
    p_model = _anova_p(fit, "Modelo")
    p_lof = _anova_p(fit, "  Falta de ajuste")
    bp = float(st.get("Breusch-Pagan (p)", np.nan))
    r2_failed = r2pred < _R2PRED_STRONG or (
        np.isfinite(r2adj) and (r2adj - r2pred) > _R2_GAP_WARN and r2pred < 0.50
    )
    return {
        CHECK_MODEL_P: _assess_one(p_model, failed=p_model >= alpha),
        CHECK_PREDICTED_R2: _assess_one(r2pred, failed=r2_failed),
        CHECK_LACK_OF_FIT: _assess_one(p_lof, failed=p_lof < alpha),
        CHECK_VARIANCE: _assess_one(bp, failed=bp < alpha),
    }


def assess_prediction_interval_eligibility(
    fit: FitResult,
    reliability: str | None = None,
) -> tuple[bool, list[str]]:
    """Whether a prediction interval is eligible for conservative acceptance.

    Requires ALL of:
      - reliability == RELIABLE
      - df_resid > 0
      - not exact_fit
      - finite positive residual MSE

    RELIABLE means the finite classifier gates were passed. A check recorded as
    not_assessed was not run; this function does not treat that as proof that
    normality, independence, lack of fit, or homoscedasticity was established.
    The interval itself is a single-point Student-t interval on the estimation scale.

    A numerical interval from FitResult.intervals() can still be computed when this
    returns False; IP ok must stay False in that case.
    """
    reasons: list[str] = []
    if reliability is None:
        reliability, _ = assess_fit_reliability(fit)
    if reliability != RELIABLE:
        reasons.append((f"Model reliability = {reliability} (PI requires 'reliable')."))
    if fit.exact_fit:
        reasons.append(("Exact fit: residual MSE is zero, PI undefined."))
    if fit.df_resid <= 0:
        reasons.append(("No residual degrees of freedom to estimate σ."))
    mse = float(fit.mse) if fit.mse is not None else float("nan")
    if not (np.isfinite(mse) and mse > 0):
        reasons.append(("Residual MSE is not finite and positive."))
    return (len(reasons) == 0), reasons


def classify_models(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion],
) -> dict[str, ModelAvailability]:
    """Report which active criteria can be evaluated; never silently drop failures."""
    out: dict[str, ModelAvailability] = {}
    for c in active_complete_criteria(criteria):
        fit = fits.get(c.response)
        if fit is None:
            out[c.response] = ModelAvailability(
                c.response, False, ("Model not available."),
                reliability=UNRELIABLE,
                reliability_reasons=[("Model not available.")])
            continue
        warns = list(fit.warnings or [])
        reliability, rel_reasons = assess_fit_reliability(fit)
        checks = assess_check_status(fit)
        intervals_ok, ip_reasons = assess_prediction_interval_eligibility(fit, reliability)
        for r in ip_reasons:
            if r not in warns:
                warns.append(r)
        if fit.exact_fit:
            warns.append(("Exact fit: intervals unavailable."))
        elif fit.df_resid <= 0:
            warns.append(("No residual degrees of freedom: intervals unavailable."))
        for r in rel_reasons:
            if r not in warns:
                warns.append(r)
        # available = may appear in exploratory analysis (reliable, marginal, or exact fit)
        available = reliability in (RELIABLE, MARGINAL, EXACT_FIT)
        reason = ""
        if reliability == UNRELIABLE:
            reason = ("Model not reliable for prediction-based acceptance: ") + "; ".join(rel_reasons)
        elif reliability == MARGINAL:
            reason = ("Marginal model: useful for exploration, insufficient for definitive robustness. ") + "; ".join(rel_reasons)
        elif reliability == EXACT_FIT:
            reason = ("Exact fit: mean predictions are exploratory only. Definitive robustness and prediction intervals are not available.")
        out[c.response] = ModelAvailability(
            c.response, available, reason, intervals_ok=intervals_ok, warnings=warns,
            reliability=reliability, reliability_reasons=rel_reasons, assessments=checks)
    return out


def usable_fits(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion],
    *,
    require_intervals: bool = False,
    require_reliable: bool = True,
    allow_marginal: bool = False,
) -> tuple[dict[str, FitResult], list[ModelAvailability]]:
    """Return fits for Design Space work plus the full availability report.

    - require_reliable=True, allow_marginal=False (default): definitive claim → RELIABLE only.
    - allow_marginal=True: exploratory maps may include MARGINAL and EXACT_FIT models.
    - Unreliable models are never returned.
    - require_intervals=True: also requires intervals_ok (RELIABLE + valid MSE/df).
    """
    report = classify_models(fits, criteria)
    usable = {}
    for name, info in report.items():
        if info.reliability == UNRELIABLE or not info.available:
            continue
        if require_reliable and not allow_marginal and not info.design_space_ok:
            continue
        if require_reliable and allow_marginal and not info.exploratory_ok:
            continue
        if require_intervals and not info.intervals_ok:
            continue
        usable[name] = fits[name]
    return usable, list(report.values())


def leverage_reference_fit(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion],
) -> FitResult | None:
    """First eligible exploratory model, in active-criterion order.

    Eligible means the criterion is active and complete, a fit is present, and
    the model is reliable, marginal, or an exact fit. Unreliable models are
    skipped. The design-space percentage and the support map both use this fit
    for prediction leverage.
    """
    report = classify_models(fits, criteria)
    for c in active_complete_criteria(criteria):
        info = report.get(c.response)
        fit = fits.get(c.response)
        if info is None or fit is None or info.reliability == UNRELIABLE or not info.available:
            continue
        return fit
    return None


def model_status_table(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion] | None = None,
) -> pd.DataFrame:
    """Diagnostic table: model used, reliability, and key fit statistics for each criterion."""
    crit = criteria if criteria is not None else [
        AcceptanceCriterion(r, active=True, low=0.0) for r in fits
    ]
    # Force every named response into the report even if criterion incomplete.
    report = classify_models(fits, [
        c if c.is_complete() else AcceptanceCriterion(c.response, "min", low=0.0, active=True)
        for c in crit
    ])
    # Also include fits not in criteria (same IP eligibility rules).
    for name, fit in fits.items():
        if name not in report:
            rel, reasons = assess_fit_reliability(fit)
            ip_ok, _ = assess_prediction_interval_eligibility(fit, rel)
            report[name] = ModelAvailability(
                name, rel in (RELIABLE, MARGINAL, EXACT_FIT), "",
                intervals_ok=ip_ok,
                warnings=list(fit.warnings or []), reliability=rel,
                reliability_reasons=reasons, assessments=assess_check_status(fit))
    rows = []
    for name, info in report.items():
        fit = fits.get(name)
        st = fit.stats if fit is not None else {}
        rows.append({
            "Resposta": name,
            "Confiabilidade": info.reliability,
            "Motivo": "; ".join(info.reliability_reasons) if info.reliability_reasons else "",
            "Elegível DS definitivo": info.design_space_ok,
            "Exploratório": info.exploratory_ok,
            "Transformação": fit.transform if fit is not None else "",
            "N termos": len(fit.terms) if fit is not None else 0,
            "R²": st.get("R²", np.nan),
            "R² ajustado": st.get("R² ajustado", np.nan),
            "R² predito": st.get("R² predito", np.nan),
            "PRESS": st.get("PRESS", np.nan),
            "RMSE": st.get("Desvio padrão", np.nan),
            "p modelo": _anova_p(fit, "Modelo") if fit is not None else np.nan,
            "p falta de ajuste": _anova_p(fit, "  Falta de ajuste") if fit is not None else np.nan,
            "Breusch-Pagan (p)": st.get("Breusch-Pagan (p)", np.nan),
            "Avaliação p modelo": info.assessments.get(CHECK_MODEL_P, ASSESS_NOT_ASSESSED),
            "Avaliação R² predito": info.assessments.get(CHECK_PREDICTED_R2, ASSESS_NOT_ASSESSED),
            "Avaliação falta de ajuste": info.assessments.get(CHECK_LACK_OF_FIT, ASSESS_NOT_ASSESSED),
            "Avaliação variância": info.assessments.get(CHECK_VARIANCE, ASSESS_NOT_ASSESSED),
            "IP ok": info.intervals_ok,
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Factor region / prediction grid
# --------------------------------------------------------------------------- #
def experimental_bounds_coded(factors: list[Factor], Xc: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Coded lower/upper bounds from factor definitions (or observed min/max if provided)."""
    lo = np.zeros(len(factors))
    hi = np.zeros(len(factors))
    for i, f in enumerate(factors):
        if f.is_categorical:
            nlev = max(len(f.levels), 1)
            lo[i], hi[i] = 0.0, float(nlev - 1)
        else:
            lo[i], hi[i] = -1.0, 1.0
    if Xc is not None and len(Xc):
        # Never silently expand beyond the observed coded design region for continuous factors.
        for i, f in enumerate(factors):
            if f.is_categorical:
                continue
            lo[i] = max(lo[i], float(np.nanmin(Xc[:, i])))
            hi[i] = min(hi[i], float(np.nanmax(Xc[:, i])))
            if hi[i] < lo[i]:
                lo[i], hi[i] = hi[i], lo[i]
    return lo, hi


def clamp_coded_bounds(
    factors: list[Factor],
    lower: np.ndarray,
    upper: np.ndarray,
    design_lo: np.ndarray,
    design_hi: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Clamp user bounds to the experimental region; return notices for any clipping."""
    lower = np.asarray(lower, float).copy()
    upper = np.asarray(upper, float).copy()
    notices = []
    for i, f in enumerate(factors):
        if f.is_categorical:
            continue
        if lower[i] < design_lo[i] - 1e-12:
            notices.append((f"{f.name}: lower bound clipped to the experimental region."))
            lower[i] = design_lo[i]
        if upper[i] > design_hi[i] + 1e-12:
            notices.append((f"{f.name}: upper bound clipped to the experimental region."))
            upper[i] = design_hi[i]
        if upper[i] < lower[i]:
            lower[i], upper[i] = upper[i], lower[i]
    return lower, upper, notices


def auto_levels(n_numeric: int, requested: int, max_points: int = 40_000) -> int:
    """Choose grid levels per continuous factor so the Cartesian product stays tractable."""
    requested = int(max(3, min(int(requested), 50)))
    if n_numeric <= 0:
        return requested
    n = requested
    while n > 3 and n ** n_numeric > max_points:
        n -= 1
    return n


def build_prediction_grid(
    factors: list[Factor],
    lower: np.ndarray,
    upper: np.ndarray,
    *,
    n_levels: int = 11,
    cat_levels: dict[int, list[int]] | None = None,
    max_points: int = 40_000,
) -> np.ndarray:
    """Grid in coded units. Process: Cartesian product. Mixture: simplex lattice.

    Categorical factors use discrete level indices only (no interpolation).
    """
    if is_mixture(factors):
        return _mixture_simplex_grid(factors, lower, upper, n_levels=n_levels,
                                     cat_levels=cat_levels, max_points=max_points)

    axes = []
    n_num = sum(1 for f in factors if not f.is_categorical)
    n_use = auto_levels(n_num, n_levels, max_points)
    for i, f in enumerate(factors):
        if f.is_categorical:
            allowed = (cat_levels or {}).get(i)
            if allowed is None:
                allowed = list(range(len(f.levels)))
            axes.append(np.asarray(sorted(set(int(v) for v in allowed)), float))
        else:
            lo, hi = float(lower[i]), float(upper[i])
            if abs(hi - lo) < 1e-15:
                axes.append(np.array([lo]))
            else:
                axes.append(np.linspace(lo, hi, n_use))
    if not axes:
        return np.zeros((0, 0))
    mesh = np.meshgrid(*axes, indexing="ij")
    return np.column_stack([m.ravel() for m in mesh])


def _mixture_simplex_grid(
    factors: list[Factor],
    lower: np.ndarray,
    upper: np.ndarray,
    *,
    n_levels: int,
    cat_levels: dict[int, list[int]] | None,
    max_points: int,
) -> np.ndarray:
    """Simplex lattice for mixture components × discrete process/categorical levels."""
    from .designs import mixture_idx, process_idx

    mix = mixture_idx(factors)
    proc = process_idx(factors)
    m = len(mix)
    n_use = max(3, min(int(n_levels), 20))
    # Regular lattice in m components summing to 1 in coded pseudo-component space.
    pts = []
    # Number of divisions along each edge.
    for comb in np.ndindex(*(n_use,) * (m - 1)):
        vals = list(comb) + [0]
        s = sum(vals[: m - 1])
        if s > n_use - 1:
            continue
        vals[m - 1] = (n_use - 1) - s
        coded_mix = np.array(vals, float) / max(n_use - 1, 1)
        pts.append(coded_mix)
    mix_pts = np.unique(np.round(np.asarray(pts, float), 10), axis=0) if pts else np.zeros((0, m))

    # Process numeric axes
    proc_axes = []
    for i in proc:
        f = factors[i]
        if f.is_categorical:
            allowed = (cat_levels or {}).get(i, list(range(len(f.levels))))
            proc_axes.append(np.asarray(sorted(set(int(v) for v in allowed)), float))
        else:
            lo, hi = float(lower[i]), float(upper[i])
            n_p = auto_levels(max(1, len(proc)), n_use, max(1000, max_points // max(len(mix_pts), 1)))
            proc_axes.append(np.linspace(lo, hi, n_p) if hi > lo else np.array([lo]))

    if proc_axes:
        mesh = np.meshgrid(*proc_axes, indexing="ij")
        proc_pts = np.column_stack([a.ravel() for a in mesh])
    else:
        proc_pts = np.zeros((1, 0))

    rows = []
    for mp in mix_pts:
        for pp in proc_pts:
            x = np.zeros(len(factors))
            for a, j in enumerate(mix):
                x[j] = mp[a]
            for a, j in enumerate(proc):
                x[j] = pp[a]
            # Categorical non-process (should be none for mixtures typically)
            for i, f in enumerate(factors):
                if f.is_categorical and i not in proc:
                    allowed = (cat_levels or {}).get(i, [0])
                    x[i] = float(allowed[0])
            rows.append(x)
            if len(rows) >= max_points:
                return np.asarray(rows, float)
    return np.asarray(rows, float) if rows else np.zeros((0, len(factors)))


# --------------------------------------------------------------------------- #
# Design support (esp. Box–Behnken / non-full-factorial)
# --------------------------------------------------------------------------- #
@dataclass
class DesignSupport:
    """Indicators of experimental support for candidate coded points."""

    flag: np.ndarray          # SUPPORT_* per point
    in_hull: np.ndarray       # inside the convex hull. False when outside, and also when membership was not established (flag indeterminate)
    nn_distance: np.ndarray   # distance to nearest design point (numeric coded)
    leverage: np.ndarray      # prediction leverage h(x) using first available model
    max_train_leverage: float
    method_notes: list[str] = field(default_factory=list)


def _numeric_idx(factors: list[Factor]) -> list[int]:
    return [i for i, f in enumerate(factors) if not f.is_categorical]


def _convex_hull_mask(train: np.ndarray, query: np.ndarray) -> tuple[np.ndarray, str, bool]:
    """Return hull membership, a note, and whether the hull was actually established.

    A flat design (mixture components, or any collinear set) is tested in its affine span.
    Points off that flat are outside the hull. A bounding box is never used as a substitute.
    The third value is False when membership could not be decided.
    """
    n_q = len(query)
    none = np.zeros(n_q, dtype=bool)
    if train.size == 0 or query.size == 0:
        return none, "no points", False
    d = int(train.shape[1])
    if d == 0:
        return np.ones(n_q, dtype=bool), "no numeric factors", True
    if d == 1:
        lo, hi = float(train.min()), float(train.max())
        inside = (query[:, 0] >= lo - 1e-9) & (query[:, 0] <= hi + 1e-9)
        return inside, "1D interval", True

    origin = train.mean(axis=0)
    try:
        _u, s, vt = np.linalg.svd(train - origin, full_matrices=False)
    except np.linalg.LinAlgError:
        return none, "convex hull indeterminate (decomposition failed)", False
    smax = float(s[0]) if s.size else 0.0
    if smax == 0.0:
        dist = np.linalg.norm(query - origin, axis=1)
        return dist <= 1e-8, "convex hull (single point)", True
    rank = int(np.sum(s > smax * 1e-8))
    if rank < d:
        # The ambient ConvexHull is not reliable for a flat point set. Test the span instead,
        # and reject queries that do not lie in that flat.
        basis = vt[:rank]
        train_r = (train - origin) @ basis.T
        query_r = (query - origin) @ basis.T
        recon = query_r @ basis + origin
        span = float(np.max(np.ptp(train, axis=0))) if train.size else 1.0
        tol = 1e-8 * max(span, 1.0)
        on_flat = np.linalg.norm(query - recon, axis=1) <= tol
        sub_inside, sub_note, sub_ok = _convex_hull_mask(train_r, query_r)
        if not sub_ok:
            return none, "convex hull indeterminate (hull failed)", False
        return on_flat & sub_inside, f"affine hull (dimension {rank}; {sub_note})", True

    try:
        from scipy.spatial import ConvexHull, Delaunay
        # Delaunay of hull vertices is the in-hull test used for a full-dimensional design.
        hull = ConvexHull(train, qhull_options="QJ")
        delaunay = Delaunay(train[hull.vertices])
        return delaunay.find_simplex(query) >= 0, "convex hull (Delaunay)", True
    except Exception:  # noqa: BLE001
        return none, "convex hull indeterminate (hull failed)", False


def nearest_distances(train: np.ndarray, query: np.ndarray) -> np.ndarray:
    if len(train) == 0 or len(query) == 0:
        return np.full(len(query), np.inf)
    # Chunked to limit memory for large grids.
    out = np.empty(len(query))
    bs = 2000
    for start in range(0, len(query), bs):
        q = query[start:start + bs]
        # (n_q, n_train)
        d2 = np.sum((q[:, None, :] - train[None, :, :]) ** 2, axis=2)
        out[start:start + bs] = np.sqrt(d2.min(axis=1))
    return out


def prediction_leverage(fit: FitResult, Xc: np.ndarray) -> np.ndarray:
    X = fit.design_matrix(Xc)
    V = fit.xtx_inv[: fit.n_pred, : fit.n_pred]
    return np.einsum("ij,jk,ik->i", X, V, X)


def assess_design_support(
    factors: list[Factor],
    design_Xc: np.ndarray,
    query_Xc: np.ndarray,
    fit: FitResult | None = None,
    *,
    design_kind: str | None = None,
    edge_nn_factor: float = 1.25,
) -> DesignSupport:
    """Flag points outside the supported experimental region.

    Uses convex hull of design points in numeric coded space, nearest-neighbour
    distance relative to the design's own spacing, and (when a fit is given)
    block-averaged prediction leverage versus the maximum of that same leverage
    on the design. Box–Behnken corners of the hypercube typically fall outside
    the hull and are marked as extrapolation. If the hull cannot be computed,
    points are indeterminate and are not treated as inside a bounding box.
    """
    idx = _numeric_idx(factors)
    notes = []
    n = len(query_Xc)
    if not idx:
        flag = np.full(n, SUPPORT_OK, dtype=object)
        return DesignSupport(flag, np.ones(n, bool), np.zeros(n), np.zeros(n), 0.0,
                             ["no numeric factors"])
    train = np.asarray(design_Xc[:, idx], float)
    query = np.asarray(query_Xc[:, idx], float)
    # Unique rows help Qhull when replicates exist.
    train_u = np.unique(np.round(train, 10), axis=0)
    in_hull, hull_note, hull_ok = _convex_hull_mask(train_u, query)
    notes.append(hull_note)
    if design_kind == "bbd":
        notes.append(("Box–Behnken: simultaneous extreme combinations are generally outside the experimental region."))
    nn = nearest_distances(train_u, query)
    # Median nearest-neighbour spacing, self-distance excluded at every design size.
    # The direct matrix is kept for up to 80 rows; larger designs use the same statistic in chunks.
    if len(train_u) >= 2:
        if len(train_u) <= 80:
            dmat = np.sqrt(((train_u[:, None, :] - train_u[None, :, :]) ** 2).sum(axis=2))
            np.fill_diagonal(dmat, np.inf)
            typical = float(np.median(dmat.min(axis=1)))
        else:
            typical = _median_nn_excluding_self(train_u)
    else:
        typical = 1.0
    typical = max(typical, 1e-9)
    edge_cut = edge_nn_factor * typical
    far = nn > edge_cut

    lev = np.zeros(n)
    max_h = 0.0
    if fit is not None and fit.df_resid >= 0:
        lev = prediction_leverage(fit, query_Xc)
        train_lev = prediction_leverage(fit, design_Xc)
        if np.any(np.isfinite(train_lev)):
            max_h = float(np.nanmax(train_lev))
        elif len(lev):
            max_h = float(np.nanmax(lev))
        response_name = str(getattr(fit, "response", "") or "").strip()
        if response_name:
            notes.append((
                f"Prediction leverage uses the model for {response_name}, compared with the "
                "maximum block-averaged prediction leverage of that model on the design."
            ))
        else:
            notes.append(("Prediction leverage compared with the maximum block-averaged prediction leverage of the design."))
    high_lev = lev > max(max_h * 1.05, 1e-12) if max_h > 0 else np.zeros(n, bool)

    flag = np.full(n, SUPPORT_OK, dtype=object)
    if not hull_ok:
        flag[:] = SUPPORT_INDETERMINATE
    else:
        flag[~in_hull | high_lev] = SUPPORT_EXTRAP
        edge = in_hull & far & ~high_lev
        flag[edge] = SUPPORT_EDGE
    return DesignSupport(flag=flag, in_hull=in_hull, nn_distance=nn, leverage=lev,
                         max_train_leverage=max_h, method_notes=notes)


def _median_nn_excluding_self(train: np.ndarray) -> float:
    """Median distance from each row to a different row. Self-matches are not neighbours."""
    n = len(train)
    mins = np.empty(n)
    bs = 2000
    for start in range(0, n, bs):
        q = train[start:start + bs]
        d2 = np.sum((q[:, None, :] - train[None, :, :]) ** 2, axis=2)
        rows = np.arange(len(q))
        d2[rows, start + rows] = np.inf
        mins[start:start + bs] = np.sqrt(d2.min(axis=1))
    return float(np.median(mins))


# --------------------------------------------------------------------------- #
# Predictions + simultaneous acceptance
# --------------------------------------------------------------------------- #
@dataclass
class DesignSpaceResult:
    Xc: np.ndarray
    predictions: dict[str, np.ndarray]
    ci_lo: dict[str, np.ndarray]
    ci_hi: dict[str, np.ndarray]
    pi_lo: dict[str, np.ndarray]
    pi_hi: dict[str, np.ndarray]
    pass_mean: dict[str, np.ndarray]
    pass_conservative: dict[str, np.ndarray]
    status: dict[str, np.ndarray]  # acceptable | unacceptable | not_evaluable per response
    overall_mean: np.ndarray
    overall_conservative: np.ndarray
    support: DesignSupport
    mode_used: str
    overall: np.ndarray
    confidently_robust: np.ndarray  # overall AND (supported or edge). Extrapolation and indeterminate are both excluded.
    unavailable: list[ModelAvailability]
    model_report: list[ModelAvailability] = field(default_factory=list)
    evaluable: bool = True
    n_levels_used: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def n_points(self) -> int:
        return len(self.Xc)

    def acceptance_fraction(self, *, confident_only: bool = True) -> float:
        """Fraction of evaluated grid points — NOT a probability of robustness.

        confident_only=True counts confidently_robust (criteria and experimental support).
        confident_only=False counts overall: response criteria, without confirming support.
        """
        if self.n_points == 0 or not self.evaluable:
            return float("nan")
        mask = self.confidently_robust if confident_only else self.overall
        return float(np.mean(mask))


def _empty_arr(n: int) -> np.ndarray:
    return np.full(n, np.nan)


def evaluate_design_space(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion],
    Xc: np.ndarray,
    design_Xc: np.ndarray,
    factors: list[Factor],
    *,
    mode: str = MEAN_MODE,
    level: float = 0.95,
    design_kind: str | None = None,
    n_levels_used: int = 0,
) -> DesignSpaceResult:
    """Predict and evaluate simultaneous acceptance on a coded grid.

    Definitive robustness (`evaluable` / `overall` / `confidently_robust`):
      every active mandatory criterion must have a RELIABLE model
      (and intervals_ok in conservative mode). Marginal, exact-fit, or unreliable
      mandatory models block any robust classification.

    Exploratory:
      MARGINAL and EXACT_FIT models still receive predictions and per-criterion
      acceptable/unacceptable flags for inspection, but never make the
      design space definitively robust. Exact-fit prediction intervals stay ineligible.

    Unreliable models: status = not_evaluable; never used for acceptance.
    """
    Xc = np.atleast_2d(np.asarray(Xc, float))
    n = len(Xc)
    require_pi = mode == CONSERVATIVE_MODE
    _, report = usable_fits(fits, criteria, require_intervals=False, require_reliable=True,
                            allow_marginal=True)
    report_by = {r.response: r for r in report}
    mandatory = active_complete_criteria(criteria)
    notes = []

    # Definitive blockers: anything that is not RELIABLE (+ PI rules in conservative mode).
    unavailable: list[ModelAvailability] = []
    for r in report:
        if r.reliability != RELIABLE:
            unavailable.append(r)
        elif require_pi and not r.intervals_ok:
            unavailable.append(r)

    evaluable = len(mandatory) > 0 and len(unavailable) == 0

    for u in unavailable:
        if u.reliability == MARGINAL:
            notes.append((f"{u.response}: MARGINAL model — exploration allowed, definitive robustness blocked. "
                f"{u.reason}"))
        elif u.reliability == EXACT_FIT:
            notes.append((f"{u.response}: EXACT FIT — mean predictions are exploratory only. "
                "Definitive robustness and prediction intervals are not available."))
        elif require_pi and u.reliability == RELIABLE and not u.intervals_ok:
            notes.append((f"{u.response}: excluded from conservative mode (PI not eligible)."))
        else:
            notes.append((f"{u.response}: {u.reason or 'unreliable model'}"))

    if not evaluable:
        if len(mandatory) == 0:
            notes.append(("No complete active criterion."))
        else:
            notes.append(("Design space WITHOUT a definitive robust classification: one or more mandatory "
                "criteria use a marginal or unreliable model."))

    predictions: dict[str, np.ndarray] = {}
    ci_lo: dict[str, np.ndarray] = {}
    ci_hi: dict[str, np.ndarray] = {}
    pi_lo: dict[str, np.ndarray] = {}
    pi_hi: dict[str, np.ndarray] = {}
    pass_mean: dict[str, np.ndarray] = {}
    pass_cons: dict[str, np.ndarray] = {}
    status: dict[str, np.ndarray] = {}

    exploratory_fits: dict[str, FitResult] = {}
    for c in mandatory:
        info = report_by.get(c.response)
        fit = fits.get(c.response)
        if info is None or fit is None or info.reliability == UNRELIABLE or not info.available:
            status[c.response] = np.full(n, STATUS_NOT_EVALUABLE, dtype=object)
            continue
        # RELIABLE, MARGINAL, or EXACT_FIT → exploratory predictions (mean mode always; PI only if eligible).
        exploratory_fits[c.response] = fit
        pred = fit.predict(Xc)
        predictions[c.response] = pred
        pass_mean[c.response] = evaluate_array(pred, c)
        if info.intervals_ok:
            tab = fit.intervals(Xc, level=level)
            ci_lo[c.response] = tab[f"IC {level:.0%} inf"].to_numpy(float)
            ci_hi[c.response] = tab[f"IC {level:.0%} sup"].to_numpy(float)
            pi_lo[c.response] = tab[f"IP {level:.0%} inf"].to_numpy(float)
            pi_hi[c.response] = tab[f"IP {level:.0%} sup"].to_numpy(float)
            pass_cons[c.response] = evaluate_interval(pi_lo[c.response], pi_hi[c.response], c)
        else:
            ci_lo[c.response] = _empty_arr(n)
            ci_hi[c.response] = _empty_arr(n)
            pi_lo[c.response] = _empty_arr(n)
            pi_hi[c.response] = _empty_arr(n)
            pass_cons[c.response] = np.zeros(n, dtype=bool)
            # Still expose numerical intervals for inspection when df allows, but not for acceptance.
            if fit.df_resid > 0 and not fit.exact_fit:
                tab = fit.intervals(Xc, level=level)
                ci_lo[c.response] = tab[f"IC {level:.0%} inf"].to_numpy(float)
                ci_hi[c.response] = tab[f"IC {level:.0%} sup"].to_numpy(float)
                pi_lo[c.response] = tab[f"IP {level:.0%} inf"].to_numpy(float)
                pi_hi[c.response] = tab[f"IP {level:.0%} sup"].to_numpy(float)
        if require_pi and not info.intervals_ok:
            status[c.response] = np.full(n, STATUS_NOT_EVALUABLE, dtype=object)
        else:
            ok = pass_cons[c.response] if require_pi else pass_mean[c.response]
            status[c.response] = np.where(ok, STATUS_ACCEPTABLE, STATUS_UNACCEPTABLE)

    # Definitive AND only over RELIABLE (+ PI-eligible) mandatory criteria.
    definitive_criteria = [
        c for c in mandatory
        if report_by.get(c.response) is not None
        and report_by[c.response].reliability == RELIABLE
        and (not require_pi or report_by[c.response].intervals_ok)
    ]
    if evaluable and definitive_criteria:
        overall_mean = np.ones(n, dtype=bool)
        overall_cons = np.ones(n, dtype=bool)
        for c in definitive_criteria:
            overall_mean &= pass_mean[c.response]
            overall_cons &= pass_cons[c.response]
    else:
        overall_mean = np.zeros(n, dtype=bool)
        overall_cons = np.zeros(n, dtype=bool)

    ref_fit = leverage_reference_fit(fits, criteria)
    support = assess_design_support(factors, design_Xc, Xc, ref_fit, design_kind=design_kind)
    notes.extend(support.method_notes)

    overall = overall_cons if mode == CONSERVATIVE_MODE else overall_mean
    # Edge remains inside the mask. Extrapolation and an indeterminate hull do not.
    on_support = (support.flag == SUPPORT_OK) | (support.flag == SUPPORT_EDGE)
    confidently = overall & on_support if evaluable else np.zeros(n, dtype=bool)
    if not evaluable:
        overall = np.zeros(n, dtype=bool)
        confidently = np.zeros(n, dtype=bool)

    if mode == CONSERVATIVE_MODE:
        notes.append(("The 95% prediction interval must lie within acceptance limits "
            "(PI-eligible models only). " + MARGINAL_PI_NOTE))
    else:
        notes.append((MEAN_JOINT_NOTE + " Definitive robustness requires 'reliable' models."))
    notes.append(("The fraction of acceptable points describes the evaluated grid — not a robustness probability."))
    notes.append(("Predictions are block-averaged (block treated as a nuisance effect in the fit)."))

    return DesignSpaceResult(
        Xc=Xc, predictions=predictions, ci_lo=ci_lo, ci_hi=ci_hi, pi_lo=pi_lo, pi_hi=pi_hi,
        pass_mean=pass_mean, pass_conservative=pass_cons, status=status,
        overall_mean=overall_mean, overall_conservative=overall_cons,
        support=support, mode_used=mode, overall=overall, confidently_robust=confidently,
        unavailable=unavailable, model_report=report, evaluable=evaluable,
        n_levels_used=n_levels_used, notes=notes,
    )


def failure_attribution(result: DesignSpaceResult, criteria: list[AcceptanceCriterion]) -> pd.DataFrame:
    """Per-response failure counts among evaluated points (mean-mode pass map)."""
    rows = []
    n = result.n_points
    active = [c.response for c in active_complete_criteria(criteria) if c.response in result.pass_mean]
    for name in active:
        fail = int(np.sum(~result.pass_mean[name]))
        rows.append({
            "Resposta": name,
            "Falhas": fail,
            "% falhas": 100.0 * fail / n if n else np.nan,
        })
    df = pd.DataFrame(rows)
    if len(df):
        df = df.sort_values("Falhas", ascending=False).reset_index(drop=True)
    return df


def summary_at_point(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion],
    x: np.ndarray,
    design_Xc: np.ndarray,
    factors: list[Factor],
    *,
    mode: str = MEAN_MODE,
    level: float = 0.95,
    design_kind: str | None = None,
) -> dict[str, Any]:
    """Robustness summary for a single coded condition."""
    X = np.atleast_2d(np.asarray(x, float))
    ds = evaluate_design_space(fits, criteria, X, design_Xc, factors, mode=mode, level=level,
                               design_kind=design_kind, n_levels_used=1)
    rows = []
    limiting = None
    rel_by = {r.response: r for r in ds.model_report}
    for c in active_complete_criteria(criteria):
        st = str(ds.status.get(c.response, np.array([STATUS_NOT_EVALUABLE]))[0])
        info = rel_by.get(c.response)
        if st == STATUS_NOT_EVALUABLE or c.response not in ds.predictions:
            rows.append({
                "Resposta": c.response,
                "Status": ("Not evaluable"),
                "Confiabilidade": info.reliability if info else UNRELIABLE,
                "Previsto": np.nan, "Passa": False,
                "Modo": c.mode, "Limite inferior": c.low, "Limite superior": c.high,
            })
            if limiting is None:
                limiting = c.response
            continue
        y = float(ds.predictions[c.response][0])
        if mode == MEAN_MODE:
            ok = bool(ds.pass_mean[c.response][0])
        else:
            ok = bool(ds.pass_conservative[c.response][0])
        if not ok and limiting is None:
            limiting = c.response
        status_label = (("Acceptable") if st == STATUS_ACCEPTABLE
                        else ("Unacceptable"))
        rows.append({
            "Resposta": c.response,
            "Status": status_label,
            "Confiabilidade": info.reliability if info else "",
            "Previsto": y,
            f"IC {level:.0%} inf": float(ds.ci_lo[c.response][0]),
            f"IC {level:.0%} sup": float(ds.ci_hi[c.response][0]),
            f"IP {level:.0%} inf": float(ds.pi_lo[c.response][0]),
            f"IP {level:.0%} sup": float(ds.pi_hi[c.response][0]),
            "Passa": ok,
            "Modo": c.mode,
            "Limite inferior": c.low,
            "Limite superior": c.high,
        })
    return {
        "overall": bool(ds.overall[0]) if ds.n_points and ds.evaluable else False,
        "confident": bool(ds.confidently_robust[0]) if ds.n_points and ds.evaluable else False,
        "evaluable": ds.evaluable,
        "support": str(ds.support.flag[0]) if ds.n_points else SUPPORT_EXTRAP,
        "limiting": limiting,
        "table": pd.DataFrame(rows),
        "notes": ds.notes,
        "real": coded_to_frame(X, factors).iloc[0].to_dict(),
    }


# --------------------------------------------------------------------------- #
# Boundary (OFAT) exploration
# --------------------------------------------------------------------------- #
@dataclass
class BoundaryInterval:
    factor_index: int
    factor_name: str
    low_coded: float
    high_coded: float
    low_real: float
    high_real: float
    limiting_at_low: str | None
    limiting_at_high: str | None
    note: str
    # True only when the original reference node itself passes.
    reference_acceptable: bool = False
    # True only when that passing node lies in the reported run.
    # A collapsed failure at the reference coordinate is not containment.
    contains_reference: bool = False
    interval_status: str = OFAT_NO_ACCEPTABLE_NODE


def _ofat_ok_mask(res: "DesignSpaceResult", *, mode: str, strict: bool) -> np.ndarray:
    """Point-wise OFAT acceptance mask.

    - ``strict=True`` (design-space gate): ``confidently_robust`` — needs RELIABLE models
      and experimental support (``supported`` or ``edge``). Extrapolation and indeterminate
      are different statuses, and both fail this gate.
    - ``strict=False`` (method robustness around a nominal point): AND of mean/PI pass for
      every criterion that produced predictions (RELIABLE, MARGINAL, or EXACT_FIT). This
      checks response criteria and does not confirm experimental support. Unreliable
      criteria are omitted from the AND (they appear as not_evaluable in the report).
    """
    n = res.n_points
    if strict:
        return np.asarray(res.confidently_robust, dtype=bool)
    if mode == CONSERVATIVE_MODE:
        maps = res.pass_conservative
    else:
        maps = res.pass_mean
    if not maps:
        return np.zeros(n, dtype=bool)
    ok = np.ones(n, dtype=bool)
    for arr in maps.values():
        ok &= np.asarray(arr, dtype=bool)
    return ok


def ofat_acceptance_interval(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion],
    ref: np.ndarray,
    factors: list[Factor],
    factor_index: int,
    *,
    lo: float,
    hi: float,
    mode: str = MEAN_MODE,
    n: int = 81,
    level: float = 0.95,
    design_Xc: np.ndarray | None = None,
    design_kind: str | None = None,
    strict: bool = False,
) -> BoundaryInterval:
    """Largest contiguous acceptable interval along one factor (others fixed).

    Conditional OFAT interval — not a universal independent range. The ends are the
    first and last passing nodes of the built grid. They are not an interpolated root.

    When the reference node passes, the run contains it. When it fails and another
    node passes, the run is the contiguous acceptable segment around the nearest
    passing node and does not contain the reference. When nothing passes, the
    coordinates collapse to the reference and ``interval_status`` says so.

    Default ``strict=False`` matches analytical method robustness: start at the nominal
    (e.g. optimized) method, vary one factor, and keep predicted responses inside acceptance
    criteria. That default does not confirm experimental support. Set ``strict=True`` to
    require the definitive design-space gate (RELIABLE models, and a support flag of
    ``supported`` or ``edge``).
    """
    f = factors[factor_index]
    if f.is_categorical:
        return BoundaryInterval(
            factor_index, f.name, ref[factor_index], ref[factor_index],
            f.to_real(ref[factor_index]), f.to_real(ref[factor_index]),
            None, None,
            ("Categorical factor: continuous OFAT interval does not apply."),
            reference_acceptable=False,
            contains_reference=False,
            interval_status=OFAT_NOT_APPLICABLE,
        )
    ref_c = float(ref[factor_index])
    # Always include the nominal coded level so the OFAT window is anchored at the method.
    # np.unique can lengthen the grid (reference off the linspace nodes) or shorten it
    # (lo == hi collapses every node to one value). Walk the grid that was actually built.
    grid = np.unique(np.sort(np.concatenate([np.linspace(lo, hi, n), [ref_c]])))
    n_grid = len(grid)
    X = np.tile(np.asarray(ref, float), (n_grid, 1))
    X[:, factor_index] = grid
    dXc = design_Xc if design_Xc is not None else X[:1]
    res = evaluate_design_space(fits, criteria, X, dXc, factors, mode=mode, level=level,
                                design_kind=design_kind, n_levels_used=n_grid)
    ok = _ofat_ok_mask(res, mode=mode, strict=strict)
    # Contiguous interval containing the reference, or the nearest acceptable run.
    # The node walk itself is unchanged: it uses every node of the built grid.
    ref_i = int(np.argmin(np.abs(grid - ref_c)))
    reference_acceptable = bool(ok[ref_i])
    if not reference_acceptable:
        # Expand search to nearest acceptable index.
        if not np.any(ok):
            why = (
                ("The nominal point does not meet the acceptance criteria, and no acceptable "
                  "node exists on this factor. ")
                + (
                    ("No acceptable point on the OFAT segment (definitive gate: reliable models + support).")
                    if strict else
                    ("No acceptable point on the OFAT segment: at the nominal point or along the factor, "
                      "a predicted response leaves the criterion (or only unreliable models exist).")
                )
            )
            if mode == CONSERVATIVE_MODE:
                why += " " + MARGINAL_PI_NOTE
            return BoundaryInterval(
                factor_index, f.name, ref_c, ref_c, f.to_real(ref_c), f.to_real(ref_c),
                None, None, why,
                reference_acceptable=False,
                contains_reference=False,
                interval_status=OFAT_NO_ACCEPTABLE_NODE,
            )
        ref_i = int(np.argmin(np.where(ok, np.abs(grid - ref_c), np.inf)))
    left = ref_i
    while left > 0 and ok[left - 1]:
        left -= 1
    right = ref_i
    while right < n_grid - 1 and ok[right + 1]:
        right += 1

    def _limiting(i: int) -> str | None:
        for c in active_complete_criteria(criteria):
            if c.response not in res.pass_mean:
                continue
            passed = res.pass_conservative[c.response][i] if mode == CONSERVATIVE_MODE \
                else res.pass_mean[c.response][i]
            if not passed:
                return c.response
        return None

    lim_lo = _limiting(left - 1) if left > 0 else None
    lim_hi = _limiting(right + 1) if right < n_grid - 1 else None
    note = (
        ("Definitive OFAT interval (reliable models + experimental support). One factor at a time; "
          "the product of intervals is not a guaranteed region.")
        if strict else
        ("Method-robustness OFAT interval: other factors fixed at the nominal point (e.g. optimum). "
          "Uses predictions from reliable/marginal models; criteria with unreliable models are omitted. "
          "One factor at a time — the product of intervals is not a guaranteed multivariate region.")
    )
    if reference_acceptable:
        note += (" The nominal point meets the acceptance criteria, and this interval contains it.")
        interval_status = OFAT_CONTAINS_NOMINAL
    else:
        note += (" The nominal point does not meet the acceptance criteria. "
                 "This acceptable interval does not contain the nominal point. "
                 "It is not a two-sided tolerance around that point.")
        interval_status = OFAT_DISPLACED
    if mode == CONSERVATIVE_MODE:
        note += " " + MARGINAL_PI_NOTE
    return BoundaryInterval(
        factor_index, f.name,
        float(grid[left]), float(grid[right]),
        float(f.to_real(grid[left])), float(f.to_real(grid[right])),
        lim_lo, lim_hi, note,
        reference_acceptable=reference_acceptable,
        contains_reference=reference_acceptable,
        interval_status=interval_status,
    )


def boundary_table(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion],
    ref: np.ndarray,
    factors: list[Factor],
    lower: np.ndarray,
    upper: np.ndarray,
    *,
    strict: bool = False,
    **kw,
) -> pd.DataFrame:
    """OFAT acceptance windows around ``ref`` (default: method-robustness / exploratory)."""
    rows = []
    for i, f in enumerate(factors):
        if f.is_categorical:
            continue
        b = ofat_acceptance_interval(fits, criteria, ref, factors, i,
                                     lo=float(lower[i]), hi=float(upper[i]),
                                     strict=strict, **kw)
        nominal = float(f.to_real(ref[i]))
        # Deltas are a two-sided tolerance about the nominal only when that point
        # itself lies in the acceptable run. Otherwise they are left unavailable.
        if b.contains_reference:
            delta_low = b.low_real - nominal
            delta_high = b.high_real - nominal
        else:
            delta_low = np.nan
            delta_high = np.nan
        rows.append({
            "Fator": b.factor_name,
            "Mín. aceitável": b.low_real,
            "Máx. aceitável": b.high_real,
            "Mín. (codificado)": b.low_coded,
            "Máx. (codificado)": b.high_coded,
            "Δ− (vs nominal)": delta_low,
            "Δ+ (vs nominal)": delta_high,
            "Limita no mín.": b.limiting_at_low or "",
            "Limita no máx.": b.limiting_at_high or "",
            "Nominal aceitável": b.reference_acceptable,
            "Contém nominal": b.contains_reference,
            "Status do intervalo": _OFAT_STATUS_LABEL.get(b.interval_status, b.interval_status),
            "Nota": b.note,
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Confirmation runs
# --------------------------------------------------------------------------- #
def confirmation_predictions(
    fits: dict[str, FitResult],
    criteria: list[AcceptanceCriterion],
    Xc: np.ndarray,
    factors: list[Factor],
    *,
    level: float = 0.95,
    mode: str = MEAN_MODE,
) -> pd.DataFrame:
    """Predicted confirmation table for candidate conditions.

    Mean mode judges the point prediction for reliable, marginal, and exact-fit models.
    An exact fit stays exploratory: it is not a definitive robustness claim.
    Conservative mode uses the same definitive gate as ``evaluate_design_space``:
    a pass requires reliability ``reliable`` and an eligible prediction interval
    (``assess_prediction_interval_eligibility``). A finite numerical interval from
    a marginal or exact-fit model is reported for exploration and is not a definitive pass.
    """
    Xc = np.atleast_2d(np.asarray(Xc, float))
    real = coded_to_frame(Xc, factors)
    rows = []
    active = active_complete_criteria(criteria)
    for i in range(len(Xc)):
        base = {f"Factor: {c}": real.iloc[i][c] for c in real.columns}
        base["Corrida"] = i + 1
        for c in active:
            fit = fits.get(c.response)
            if fit is None:
                rows.append({**base, "Resposta": c.response,
                             "Previsto": np.nan, "Passa previsto": False,
                             "Critério": c.mode,
                             "Status modelo": ("Unavailable"),
                             "Confiabilidade": UNRELIABLE})
                continue
            rel, _ = assess_fit_reliability(fit)
            intervals_ok, _ = assess_prediction_interval_eligibility(fit, rel)
            tab = fit.prediction_table(Xc[i:i + 1], level=level).iloc[0]
            y = float(tab["Previsto"])
            pi_a = tab.get(f"IP {level:.0%} inf", np.nan)
            pi_b = tab.get(f"IP {level:.0%} sup", np.nan)
            if rel == UNRELIABLE:
                ok = False
                status = ("Unreliable")
            elif mode == CONSERVATIVE_MODE:
                # Same gate as definitive design-space evaluation: PI eligibility, not
                # merely a finite numerical interval.
                if intervals_ok and np.isfinite(pi_a) and np.isfinite(pi_b):
                    ok = bool(evaluate_interval(np.array([pi_a]), np.array([pi_b]), c)[0])
                    status = ("OK")
                else:
                    ok = False
                    status = ("Exploratory")
            else:
                ok = evaluate_value(y, c)
                status = ("OK") if rel in (RELIABLE, MARGINAL, EXACT_FIT) else ("Unreliable")
            rows.append({
                **base,
                "Resposta": c.response,
                "Previsto": y if rel != UNRELIABLE else np.nan,
                f"IC {level:.0%} inf": tab.get(f"IC {level:.0%} inf", np.nan),
                f"IC {level:.0%} sup": tab.get(f"IC {level:.0%} sup", np.nan),
                f"IP {level:.0%} inf": pi_a,
                f"IP {level:.0%} sup": pi_b,
                "Modo": c.mode,
                "Limite inferior": c.low,
                "Limite superior": c.high,
                "Passa previsto": ok,
                "Status modelo": status,
                "Confiabilidade": rel,
            })
    return pd.DataFrame(rows)


def compare_observed(
    predicted: pd.DataFrame,
    observed: dict[tuple[int, str], float],
) -> pd.DataFrame:
    """Merge observed confirmation values; do not refit models."""
    rows = []
    for _, row in predicted.iterrows():
        key = (int(row["Corrida"]), str(row["Resposta"]))
        out = dict(row)
        if key in observed and observed[key] is not None and np.isfinite(observed[key]):
            yobs = float(observed[key])
            yhat = float(row["Previsto"]) if np.isfinite(row["Previsto"]) else np.nan
            err = yobs - yhat if np.isfinite(yhat) else np.nan
            rel = err / yobs if np.isfinite(err) and abs(yobs) > 1e-12 else np.nan
            out["Observado"] = yobs
            out["Erro"] = err
            out["Erro relativo"] = rel
            # Re-check acceptance on the observation if limits are present.
            crit = AcceptanceCriterion(
                response=str(row["Resposta"]), mode=str(row.get("Modo", "min")),
                low=_opt_float(row.get("Limite inferior")),
                high=_opt_float(row.get("Limite superior")),
            )
            out["Passa observado"] = evaluate_value(yobs, crit) if crit.is_complete() else False
        else:
            out["Observado"] = np.nan
            out["Erro"] = np.nan
            out["Erro relativo"] = np.nan
            out["Passa observado"] = False
        rows.append(out)
    return pd.DataFrame(rows)


def acceptance_center(result: DesignSpaceResult) -> np.ndarray | None:
    """Centroid of confidently acceptable grid points (coded), or None."""
    m = result.confidently_robust
    if not np.any(m):
        return None
    return result.Xc[m].mean(axis=0)


def near_boundary_points(result: DesignSpaceResult, n: int = 5) -> np.ndarray:
    """Acceptable points with the most failing neighbours (discrete boundary)."""
    ok = result.confidently_robust
    if result.n_points == 0 or not np.any(ok):
        return np.zeros((0, result.Xc.shape[1] if result.n_points else 0))
    # Use nn distance among acceptable vs all failing as a simple edge score.
    fail = result.Xc[~ok]
    acc = result.Xc[ok]
    if len(fail) == 0:
        return acc[:n]
    d = nearest_distances(fail, acc)
    order = np.argsort(d)  # closest to a failing point first
    return acc[order[:n]]
