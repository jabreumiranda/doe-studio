# Robustness Analysis — methodology as implemented

**Status: not validated.** This document records the calculations in `doe/robustness.py` and `doe/analysis.py` as of version 1.0.0. It separates published definitions from rules that exist only in this software. It does not add equations that the code does not compute.

Robustness Analysis is optional. Desirability optimization (`doe/optimize.py`) does not call it, and this module does not use overall desirability as a robustness score. That separation is a design decision in the module docstring, not a published identity between the two procedures.

## 1. Theoretical definition used here

Two published definitions are relevant, and neither is implemented as a regulatory protocol.

**Analytical robustness.** ICH Q2(R1) (2005), glossary, defines the robustness of an analytical procedure as its capacity to remain unaffected by small, but deliberate, variations in method parameters, and as an indication of reliability during normal use. The one-factor-at-a-time (OFAT) interval in this module is a computational exploration in that direction. It is not an ICH Q2 validation package.

**Design space.** ICH Q8(R2) (2009) describes a design space as the multidimensional combination and interaction of input variables and process parameters that has been demonstrated to provide assurance of quality. The screen in this software that classifies a grid as acceptable is a model-based map. A map from an unvalidated regression is not, by itself, a demonstrated design space.

No primary paper has been matched, equation by equation, to the reliability thresholds, the grid fraction, or the OFAT window. Those items are marked **software rule** below. Where a classical linear-model formula is used, the matching reference is the one already recorded in `docs/SCIENTIFIC_AUDIT.md`. Montgomery’s textbook is cited there without a recorded edition.

## 2. Operating point

**Role.** The operating point is the coded vector \(x_0\) at which a summary is requested, and the point about which each OFAT slice is taken. It may be typed by the user or copied from a row of the desirability search. The robustness module does not re-optimize.

**Notation.** \(x_0 \in \mathbb{R}^{k}\) is in the same coded units as the design matrix. For a numeric factor with natural limits \(L_j\) and \(U_j\), the coded coordinate used by the design generators is the usual affine map between \([L_j, U_j]\) and \([-1, 1]\), implemented by `Factor.to_real` / `frame_to_coded` in `doe/designs.py`. Categorical factors are not given a continuous OFAT interval.

**Inputs.** \(x_0\), the factor list, and the fitted models.

**Implementation.** `summary_at_point` and `ofat_acceptance_interval(..., ref=x_0)`.

**Interpretation.** A statement at \(x_0\) is a statement about the fitted surfaces at that coordinate. It is not a measured confirmation unless the user later enters an observation through `compare_observed`.

**Assumptions.** \(x_0\) is expressed in the coded coordinates of the fitted model. Block columns are effect-coded (`block_matrix`) and are omitted from `predict`, which is the prediction at the effect-coding origin. The design-space note calls that a block average. The code does not estimate a block-specific operating point.

**Reference.** The coding convention is the standard one used by the design generators. No separate robustness paper is claimed for the choice of \(x_0\).

## 3. Response models

**Equation.** For an active response, the fitted mean on the estimation scale is

\[
m(x) = z(x)^\top \hat\beta,
\]

where \(z(x)\) is the model row from `FitResult.design_matrix` (intercept, selected main effects, interactions, and polynomial terms) and

\[
\hat\beta = (Z^\top Z)^{+} Z^\top y_t, \qquad (Z^\top Z)^{+} = \mathrm{pinv}(Z^\top Z).
\]

\(y_t\) is the response after the selected transform (`Nenhuma`, natural log, log10, or square root). The reported prediction `predict(x)` is \(\mathrm{inv}(m(x))\). With no transform this is the fitted mean. With a monotone transform the code documents it as the conditional **median** on the original scale, not the mean. The conditional mean is a separate function, `predict_mean` (Duan smearing or a normal approximation). Robustness acceptance uses `predict` and `intervals`, not `predict_mean`.

**Variables.** \(Z\) is the \(n \times p\) model matrix on the estimation scale. \(y_t\) is \(n \times 1\). \(\hat\beta\) is \(p \times 1\). \(({\cdot})^{+}\) is the Moore–Penrose pseudoinverse (`numpy.linalg.pinv`).

**Inputs.** Coded design, observed responses, the term list chosen in Analysis, optional block labels, and the transform.

**Implementation.** `doe/analysis.py`, `fit_model` and `FitResult.predict`.

**Interpretation.** Coefficients are on the coded, possibly transformed scale. `equation_coded` prints that equation. Do not read a coefficient as a natural-unit slope unless the factor span and the transform are taken into account.

**Assumptions and limitations.** Classical ordinary least squares. The pseudoinverse is defined for a rank-deficient \(Z\), but then standard errors and tests are not ordinary full-rank OLS. Diagnostics warn. They do not replace the covariance with a sandwich estimator. A numerically perfect fit (`exact_fit`, residual degrees of freedom still positive) and a saturated fit (residual degrees of freedom zero) both leave \(t\) intervals undefined. The reliability classifier keeps those cases separate. These limits are already listed in `docs/SCIENTIFIC_AUDIT.md`, section 10.

**References.** Ordinary least squares and the associated \(t\) intervals are the textbook calculations cross-checked against `statsmodels` in `tests/test_crosscheck.py`. The edition of Montgomery used for the textbook examples was not recorded. Duan (1983), https://doi.org/10.1080/01621459.1983.10478017, is the reference recorded for smearing, which this module does not use for acceptance.

## 4. Acceptable operating region

**Definition in this software.** A coded point \(x\) on the evaluated set is acceptable in a given mode when every mandatory criterion passes at \(x\). The acceptable set is that subset of the evaluated grid. It is not a continuous geometric region, and the fraction of acceptable grid points is not a probability. The interface states that explicitly.

**Mandatory criterion.** An `AcceptanceCriterion` is mandatory when it is active and complete:

| Mode | Complete when | Point \(y\) passes |
| --- | --- | --- |
| `min` | finite lower limit \(L\) | \(y \ge L - \tau\) |
| `max` | finite upper limit \(U\) | \(y \le U + \tau\) |
| `range` | finite \(L \le U\) | \(L - \tau \le y \le U + \tau\) |
| `target` | finite target and finite \(L \le U\) after the half-width normalization in `AcceptanceCriterion.normalized` | same as `range` |

The tolerance is a floating-point guard, not a scientific specification limit:

\[
\tau = 10^{-10} \max\{1,\ |U-L|,\ |L|,\ |U|\}.
\]

**Mean mode.** \(y\) is `predict(x)`.

**Conservative mode.** The whole prediction interval must lie inside the limits. There is **no** \(\tau\) in `evaluate_interval`:

| Mode | Passes when |
| --- | --- |
| `min` | lower endpoint \(\ge L\) |
| `max` | upper endpoint \(\le U\) |
| `range` or `target` | lower endpoint \(\ge L\) and upper endpoint \(\le U\) |

**Definitive label.** `evaluable` is true only when every mandatory criterion has reliability `reliable`, and, in conservative mode, an eligible prediction interval. Otherwise `overall` and `confidently_robust` are entirely false, even if some exploratory predictions exist. `confidently_robust` further requires experimental support: the flag must be `supported` or `edge`. `extrapolation` means the point is outside the hull or has high leverage. `indeterminate` means the hull could not be computed. Those are different statuses, and both are excluded from `confidently_robust`. `overall` is the criteria-only mask: it evaluates response limits and does not confirm experimental support.

**Marginal models** still receive exploratory pass/fail flags. They cannot turn the definitive mask on.

**Unreliable models** are `not_evaluable`. They are omitted from the non-strict OFAT intersection. They block a definitive design-space claim if the criterion is mandatory.

**Implementation.** `evaluate_value`, `evaluate_array`, `evaluate_interval`, `evaluate_design_space`.

**Assumptions.** Limits are chosen by the user in the response’s reported units. The software does not know whether a limit is a specification, a goal, or a placeholder. Simultaneous acceptance is a logical AND, not a desirability product.

**This is a software rule.** The AND-of-limits construction is a direct reading of user limits. It is not claimed to be Derringer–Suich desirability, a Bayesian design space, or an ICH demonstration.

## 5. Robustness ranges (OFAT)

**What is computed.** For one numeric factor \(j\), with the other coded coordinates fixed at \(x_0\), the code builds `linspace(lo, hi, n)` (default \(n = 81\)), inserts \(x_{0j}\) if it is not already a node, and keeps the contiguous run of acceptable nodes that contains the anchor. The anchor is \(x_{0j}\) when that node passes. Otherwise it is the acceptable node closest to \(x_{0j}\). If no node passes, the reported interval collapses to \(x_{0j}\) and a note says that nothing on the segment passed. Disjoint acceptable stretches elsewhere on the line are not reported.

The walk that grows the run is bounded by the requested count \(n\), not by the length of the grid after the reference is inserted. When the inserted reference makes the grid longer than \(n\), the last node can be left out. When the requested interval collapses (`lo` equal to `hi`), `numpy.unique` shortens the grid and the same bound can read past the end. That behavior is recorded as a defect in `docs/AUDIT_AND_PLAN.md`. It was not changed in this separation.

The returned ends are converted with `Factor.to_real`. The table also reports the natural difference from the nominal value.

**The product of these intervals is not a joint region.** The note in `ofat_acceptance_interval` says so. A corner formed by two OFAT ends is not tested by this routine.

**Strict flag.** `strict=False` (the method-robustness default, and the Boundary button) accepts a node when the response criteria pass. That check does not confirm experimental support, so an `extrapolation` or `indeterminate` location can still be accepted. It includes marginal models and ignores unreliable criteria. `strict=True` requires `confidently_robust` (reliable models, and a flag of `supported` or `edge`).

**Implementation.** `ofat_acceptance_interval`, `boundary_table`.

**Interpretation.** The interval is conditional on the other factors staying at \(x_0\), on the grid resolution, and on the acceptance mode. A limiting response is the first mandatory criterion that fails on the node just outside the run. “First” follows the order of active criteria, not a severity ranking.

**Assumptions and limitations.** The search is one-dimensional and discrete. Endpoints can move by about one grid step. Categorical factors are reported as a degenerate interval with an explanatory note. No closed-form root of \( \hat y(x) = L \) is solved.

**Reference status.** **Software rule.** It is an automated reading of a one-factor slice. A published OFAT or interval-halving algorithm has not been matched to this grid rule. Do not cite a paper for it until that match exists.

## 6. Factor perturbations

The OFAT grid is the only deliberate perturbation the module applies: one coded coordinate moves across `[lo, hi]` while the others stay at the operating point. The design-space screen perturbs all numeric factors together on a rectangular coded grid (`build_prediction_grid`), or on a mixture simplex grid (`_mixture_simplex_grid`) when the factors are mixture components.

There is no random perturbation, no Monte Carlo sample of factor error, and no measurement-error model. A factor move is a change of the coordinate passed to the regression.

**Support of a perturbed point** (`assess_design_support`), in the numeric coded subspace:

1. Inside the convex hull of the unique design points, tested with a Delaunay triangulation of the hull vertices (`scipy.spatial`). In one dimension this is the design’s min–max interval. A design that lies in a lower-dimensional flat, including mixture components, is tested in that flat; a point off the flat is outside the hull. If the hull cannot be computed, the status is `indeterminate`. A bounding box is not used as a substitute, and an indeterminate point is not `confidently_robust`.
2. Nearest-neighbor distance compared with \(1.25\) times the median nearest-neighbor spacing of the design. The distance from a point to itself is excluded at every design size. A point inside the hull but farther than that cut is labeled `edge`.
3. Block-averaged prediction leverage \(h(x) = z(x)^\top C_{11} z(x)\) compared with \(1.05\) times the maximum of that same leverage on the design points. \(C_{11}\) is the covariance block of the coefficients that omit the block columns. A larger value is labeled `extrapolation`.

Points outside the hull, or with high leverage, are `extrapolation` and are excluded from `confidently_robust`. `indeterminate` is a different status: the hull was not established, which is not a claim that the point lies outside it. An indeterminate point is excluded from `confidently_robust` as well. An `edge` point stays inside that mask.

**Reference status.** Convex-hull membership and leverage are standard geometric and linear-model summaries. The factors \(1.25\) and \(1.05\), and the use of the median nearest-neighbor spacing, are **software rules** without a recorded primary citation. Box–Behnken corners are expected to fall outside the hull. The code warns about that. It does not invent a special Box–Behnken formula.

## 7. Several responses

Each response keeps its own fit, its own criterion, and its own pass map. The joint decision is the element-wise AND of those maps, restricted as in sections 4 and 5.

`importance` on a criterion is stored and shown. The robustness module does not multiply by it. The field docstring says it is for ranking and display only.

`failure_attribution` counts, on the mean-mode map, how many evaluated points fail each response. That count is descriptive. It is not a probability and it is not a Pareto ranking of scientific importance.

Block-averaged predictions are shared by every response that was fitted with the same block coding. Responses are not given a covariance across equations. A simultaneous prediction region for the vector of responses is **not** computed. The conservative mode intersects marginal prediction intervals. That is narrower than ignoring uncertainty, and it is not a joint interval.

## 8. Model uncertainty and prediction uncertainty

**Coefficient covariance used for intervals.** With residual mean square \(s^2\) and residual degrees of freedom \(\nu > 0\),

\[
\widehat{\mathrm{Var}}(m(x)) = s^2\, z(x)^\top (Z^\top Z)^{+} z(x),
\]

\[
\mathrm{se}_{\mathrm{mean}}(x) = \sqrt{\widehat{\mathrm{Var}}(m(x))}, \qquad
\mathrm{se}_{\mathrm{pred}}(x) = \sqrt{\widehat{\mathrm{Var}}(m(x)) + s^2}.
\]

The critical value is the Student \(t\) quantile

\[
t = F^{-1}_{t_\nu}\!\left(\tfrac{1}{2} + \tfrac{\mathrm{level}}{2}\right),
\]

with the default level \(0.95\). The mean interval and the prediction interval are formed on the estimation scale and then passed through the inverse transform. If the inverse reverses order, the stored endpoints are swapped so that “low” is the smaller original-scale number. A square-root interval is withheld when its estimation-scale lower bound is below zero; a lower bound of exactly zero stays valid. A reciprocal interval is withheld when it contains or touches zero. Withheld limits are NaN. The point prediction is unchanged.

**Eligibility.** A prediction interval may be computed numerically and still be ineligible for acceptance. `assess_prediction_interval_eligibility` requires all of: reliability `reliable`, residual degrees of freedom greater than zero, not an exact fit, and a finite positive \(s^2\). `reliable` means the finite gates below were passed. It does not mean that normality, independence, lack of fit, or homoscedasticity was tested when the corresponding statistic is missing. The eligible interval is a single-point Student \(t\) interval on the estimation scale. Conservative acceptance uses only eligible intervals.

**Reliability classifier** (`assess_fit_reliability`), in this order, with \(\alpha\) equal to the fit’s \(\alpha\) (default 0.05). These cutoffs are **software rules**. They are not a published model-selection theorem.

Unreliable if any of:

1. \(\nu < 0\)
2. \(\nu = 0\) and the fit is not an exact fit
3. overall model \(p \ge \alpha\), when that p-value is finite
4. \(R^2_{\mathrm{pred}} < 0\), when predicted \(R^2\) is finite
5. \(0 \le R^2_{\mathrm{pred}} < 0.30\)
6. \(R^2_{\mathrm{adj}} - R^2_{\mathrm{pred}} > 0.20\) and \(R^2_{\mathrm{pred}} < 0.50\)

The Analysis warning uses this same gap conjunction. A gap above 0.20 does not by itself change the reliability label when predicted \(R^2\) is at least 0.50.

An exact fit (residual degrees of freedom still positive and residuals at round-off) returns `exact_fit`. The mean prediction stays available for exploratory display. That status is excluded from definitive robustness, and prediction intervals stay ineligible. Residual degrees of freedom of zero are `unreliable`, not an exact fit.

Otherwise marginal if any of: lack-of-fit \(p < \alpha\), Breusch–Pagan/Koenker \(p < \alpha\), or \(R^2_{\mathrm{pred}} < 0.70\), when the statistic is finite. Else `reliable`.

Model p, predicted \(R^2\), lack of fit, and the variance test are each recorded as `passed`, `failed`, or `not_assessed`. A missing statistic is `not_assessed`. It is not described as passed, and a missing statistic does not by itself change the reliability label. A positive lack-of-fit sum of squares with a zero pure-error mean square is a failed lack-of-fit test. Both sums of squares equal to zero do not produce a passed lack-of-fit result.

Predicted \(R^2\) is leave-one-out PRESS on the estimation scale. The hat diagonal belongs to the full fitted row, including its block. With a transform, the score is on the transformed response. It is not the squared error of the inverse-transformed, block-averaged design-space prediction. The PRESS formula is unchanged.

Cook’s distance, the Shapiro–Wilk test, and VIF are not inputs to this classifier. They remain available in Analysis. `docs/SCIENTIFIC_AUDIT.md` already marks the VIF \(> 10\) and Cook \(> 1\) warnings as heuristics whose citations are incomplete.

**What is not done.** No bootstrap, no Bayesian posterior, no simultaneous band over the whole grid, and no propagation of factor-measurement error into \(y\).

**References already recorded for the pieces, not for the classifier.** Breusch and Pagan (1979), https://doi.org/10.2307/1911963, and Koenker (1981), https://doi.org/10.1016/0304-4076(81)90062-2, for the heteroscedasticity statistic. Student \(t\) mean and prediction intervals are the ordinary least-squares formulas cross-checked in `tests/test_crosscheck.py`. Predicted \(R^2\) is the PRESS form checked on a synthetic plane in `tests/test_press.py`.

## 9. Assumptions and limitations, by calculation

| Calculation | Assumption that can fail | What the code does |
| --- | --- | --- |
| OLS mean | Linearity of the chosen terms, independent homoscedastic errors on the estimation scale | Fits anyway; lack of fit and Breusch–Pagan can mark the model marginal |
| Inverse-transform prediction | The reported number is a median under a monotone transform | Does not switch acceptance to the smearing mean |
| AND of criteria | Every active limit is a real requirement | A blank or inactive row is not a requirement |
| Grid fraction | The grid represents the region the user cares about | The fraction is only the share of nodes. The criteria-only share does not confirm experimental support. The supported share uses `confidently_robust` |
| OFAT interval | Other factors stay at \(x_0\); the grid is fine enough | Does not claim a rectangle or a ball. The default (`strict=False`) accepts nodes by response criteria and does not confirm experimental support |
| Conservative interval | A marginal \(t\) interval is the uncertainty the user wants; responses are treated separately | No joint region |
| Hull / leverage | The experimental design’s convex hull is the region where prediction is supported | Box–Behnken corners are outside that hull by construction. A hull that cannot be computed is `indeterminate`, a separate status from `extrapolation` |
| Definitive mask | `reliable` is a sufficient gate for a robustness claim | The thresholds are not externally validated; significant lack of fit blocks the claim even when \(R^2_{\mathrm{pred}}\) is high |

Known numerical detail, left unchanged: point acceptance uses \(\tau\), and interval acceptance does not. Changing that would be a statistical change and needs a separate, justified edit.

## 10. References

Cited because the code or the existing audit already identifies them, or because they are the guideline definitions named in section 1:

- ICH Q2(R1). *Validation of Analytical Procedures: Text and Methodology.* 2005. Glossary definition of robustness.
- ICH Q8(R2). *Pharmaceutical Development.* 2009. Definition of design space.
- Duan, N. (1983). Smearing estimate. *JASA*, 78, 605–610. https://doi.org/10.1080/01621459.1983.10478017. Used by `predict_mean`, not by robustness acceptance.
- Breusch, T. S., & Pagan, A. R. (1979). A simple test for heteroscedasticity and random coefficient variation. *Econometrica*, 47, 1287–1294. https://doi.org/10.2307/1911963.
- Koenker, R. (1981). A note on studentizing a test for heteroscedasticity. *Journal of Econometrics*, 17, 107–112. https://doi.org/10.1016/0304-4076(81)90062-2.
- Ordinary least squares, PRESS, \(t\) intervals, and lack of fit: `docs/SCIENTIFIC_AUDIT.md`, including the statement that the Montgomery edition was not recorded. Derringer and Suich (1980) apply to optimization, not to this module.

Not claimed as the source of the robustness classifier, the OFAT grid, or the factors 0.30, 0.70, 0.20, 1.25, and 1.05.

## Confirmation

`confirmation_predictions` is a separate path from `evaluate_design_space`. For each active criterion it predicts the point, and:

- an unreliable fit is reported as not passing, with a missing prediction;
- in conservative mode, a finite numerical prediction interval is compared with `evaluate_interval` even when the fit is only marginal;
- otherwise the point prediction is compared with `evaluate_value`.

A marginal model can therefore be marked as passing on this table while the design-space screen refuses a definitive claim. `compare_observed` subtracts the prediction from a user-supplied observation. That difference is not a statistical test.
