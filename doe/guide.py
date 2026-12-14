"""Help texts shown next to each result ("What does this mean?") and the full user guide."""
from __future__ import annotations

EXPLAIN: dict[str, str] = {
    "factors": """
**Factors** are the variables you control in the experiment.
- **Numeric** (temperature, time, concentration): type the **low (-1)** and **high (+1)** of the range to study.
  Pick a range wide enough for the effect to show up, but safe for the process.
- **Categorical** (supplier, catalyst type): type the levels separated by semicolons, e.g. `A; B; C`.
- **Unit** is optional and is shown on the charts.
- Use the **+** at the end of the table to add factors; select a row + Delete to remove it.
""",
    "design_choice": """
- **Many factors (5 or more), find out which matter (screening):** Plackett-Burman or a resolution III/IV
  fractional factorial.
- **Few factors (2 to 5), effects and interactions:** 2^k full factorial. Add center points to test curvature and
  estimate pure error.
- **Optimization / curvature (response surface):**
  - **CCD**: the most robust, 5 levels per factor. Use *Face-centered* if you cannot go beyond the limits, or
    *Inscribed* to keep the axial points at the limits.
  - **Box-Behnken**: 3 levels, fewer runs for 3-4 factors and never runs all factors at their extremes at once.
- **Factors with specific levels (e.g. 3 temperatures, 4 times):** multilevel factorial.
- **D-optimal:** when the region has constraints (e.g. high temperature only with short time), categorical
  factors with many levels, or a fixed number of runs.
- **Categorical factors:** in two-level designs they must have 2 levels; in Box-Behnken/CCD the design is
  repeated for each level.
- **Blocks:** when the runs cannot be made under homogeneous conditions (days, raw-material lots, equipment). The
  block enters the model as a categorical factor (effect coding), with a coefficient and test in the ANOVA /
  coefficient table; R², adjusted R² and predicted R² measure the model after adjusting for the block.

**Recommended sequential strategy:** screening → factorial with center points → (if there is curvature) augment
to a CCD → optimization → confirmation runs.
""",
    "mixture_choice": """
- **Simplex-lattice {q, m}:** points with proportions 0, 1/m, 2/m... Degree 2 for a quadratic model, degree 3 for
  a cubic one.
- **Simplex-centroid:** pure components, 50:50 binary blends, 1/3 ternary blends... Good for the special cubic
  model.
- **Augmented:** adds axial points and the centroid, which test lack of fit.
- **D-optimal / extreme vertices:** required when there are upper bounds (constrained region); also lets you set
  the number of runs, blocks and constraints.
- **With process factors:** the lattice/centroid is crossed with a process factorial (every blend at every
  condition). The full cross grows fast: the D-optimal design picks a subset that estimates the desired model with
  far fewer runs.
""",
    "design_table": """
- **Std Order:** the "logical" order of the design (useful to check it and compare with textbooks).
- **Run Order:** the order in which you should **run** the experiments. It is randomized so that time effects
  (equipment warm-up, wear, the day's humidity) are not confused with the factor effects.
- **Point Type:** factorial (corners), axial (CCD star), center (repeated to measure pure error), edge
  (Box-Behnken), vertex/edge/centroid (mixtures), model/lack of fit/replicate (D-optimal).
- **Block:** group of runs made under homogeneous conditions (same day, same lot).
- The **response** columns are empty: fill them in after running the experiments.
""",
    "alias": """
In a **fractional** factorial some columns are identical: their effects **cannot be separated** (they are
aliased). `A = BCD` means that the effect estimated for A is actually A + BCD. Since three-factor interactions are
usually negligible, the effect is attributed to A. The **resolution** sums this up: III = main effects aliased
with two-factor interactions; IV = main effects clear, two-factor interactions aliased with each other; V = main
effects and two-factor interactions clear. A **fold-over** (Data tab → Augment) breaks the aliasing.
""",
    "evaluation": """
Evaluate the design **before** spending time and material. Everything is in units of the error standard
deviation (σ), which is still unknown.
- **Residual df:** degrees of freedom to estimate the error. At least 3-5 is recommended; 0 = no tests.
- **Pure error / lack-of-fit df:** pure error comes from replicates; lack of fit tests whether the model is adequate.
- **Std. error (σ):** uncertainty of each coefficient. Smaller = more precise estimates.
- **VIF:** 1 is ideal (independent terms); above 10 the terms get confounded.
- **Power (%):** probability of detecting an effect of the chosen size (signal/noise = response change caused by
  the term across the factor region, divided by σ; for main effects, from the factor low to high; for A², from the
  centre to the edge). Aim for ≥ 80%. If it is low, add runs/replicates.
- **Max leverage:** close to 1 = a single run dominates the model at that point (losing it is serious).
- **FDS (fraction of design space):** shows what fraction of the region has a prediction standard error below each
  value. A low, flat curve = precise predictions everywhere (ideal for response surfaces).
- **D-efficiency:** compares with an ideal orthogonal design of the same size (100% = optimal).
""",
    "data": """
1. Run the experiments in **Run Order**.
2. Type or **paste (Ctrl+V)** the results into the response columns (you can copy straight from Excel).
3. Runs with an empty response are skipped in the analysis; you can analyse partial results.
4. If a run deviated from the plan (e.g. actual temperature 82 instead of 80), **correct the factor value**: the
   analysis uses the actual values.
5. Save the Excel file (sidebar) so you don't lose the data.
""",
    "augment": """
**Sequential experimentation**: instead of one huge experiment, start small and add runs according to what the
results show.
- **D-optimal:** chooses the runs that, together with the existing ones, best estimate a larger model (e.g.
  factorial → quadratic when there is curvature).
- **Axial points:** turns a 2^k factorial into a central composite design (CCD).
- **Fold-over:** mirrors the signs of a fraction to separate aliased effects.
- **Center points/centroid:** estimate pure error and test curvature.
- **Replicates:** repeat everything, improving precision and the power of the tests.
Put the new runs in a **new block**: differences between the two stages (day, lot) do not contaminate the effects.
""",
    "anova": """
**ANOVA** splits the total variation of the response into parts: what the model explains and what is left (noise).
- **Sum of squares:** how much variation each source explains.
- **df (degrees of freedom):** number of independent pieces of information used by each source.
- **Mean square = SS/df:** average variation per degree of freedom.
- **F = mean square of the source / residual mean square:** how many times the effect is larger than the noise.
  Large F = real effect.
- **p-value:** probability of an F this large happening **just by chance**. Below α (e.g. 0.05) = significant
  (in red).
- **Rows:** *Model* (all terms together), each term (A, B, AB, A²...), *Blocks* (removed first, not tested),
  *Residual* (error), *Lack of fit* (is the model adequate? it should be **not** significant), *Pure error*
  (variation between replicates), *Total*.
- **Type III SS:** each term is tested as if it were the last one entering the model.
""",
    "coef": """
- **Coefficient** (coded units): how much the response changes when the factor goes from the center (0) to the
  high level (+1). The **effect** (low to high) is 2 × coefficient. Positive sign = increases the response.
- Since all factors are on the same scale (-1 to +1), **coefficients are comparable**: the largest in absolute
  value is the most important factor.
- **AB terms:** interaction (the effect of A depends on the level of B). **A²:** curvature.
- **Std. error and 95% CI:** uncertainty of the coefficient. If the interval contains 0, the term may be zero.
- **t = coefficient / std. error** and its **p-value**.
- **VIF:** 1 = term independent of the others; > 10 = multicollinearity.
- **Categorical factors** use effect coding: each coefficient is the difference of a level from the average of
  the levels.
- **Mixtures:** coefficients in pseudo-components; a linear coefficient is the predicted response of the pure
  component (within the region), and binary terms show synergy (+) or antagonism (−).
""",
    "fit_stats": """
| Statistic | What it is | Good value |
|---|---|---|
| **R²** | fraction of the variation explained by the model | close to 1 |
| **Adjusted R²** | R² penalized for the number of terms | close to R² |
| **Predicted R²** | how well the model predicts **new** runs (PRESS cross-validation) | within 0.2 of adjusted |
| **Adequate precision** | signal-to-noise ratio (predicted range / average prediction error) | > 4 |
| **Std. dev.** | typical error of one measurement (√ residual mean square) | small vs the response |
| **C.V. %** | std. dev. / mean | usually < 10% |
| **PRESS** | sum of "leave one run out" prediction errors | the smaller the better |
""",
    "equations": """
- **Coded equation:** factors from -1 to +1. Use it to **compare** the importance of the terms (coefficients are
  directly comparable). Do not use it with actual values.
- **Actual-units equation:** use it to **compute predictions** from the actual factor values (e.g. in a
  spreadsheet). Its coefficients depend on the units, so they do not show importance.
- With **categorical factors**, there is one equation per level (or combination of levels).
- With a **transform** (ln, sqrt...), the equation gives the transformed response: apply the inverse to go back.
""",
    "pareto": """
Each bar is a model term, sorted by its **standardized effect** (|t| = effect / standard error). The dashed line
is the **critical value** of the t test for the chosen α: bars that cross it ("significant" color) have a real
effect; the others may be just noise. Use it to quickly decide which factors and interactions matter. Customize
the color of each bar in **✏️ Edit chart**.
""",
    "half_normal": """
The effects are sorted by size and compared with what pure **noise** would give (dashed line). Small effects
(noise) lie on the line; **real effects move away to the right**. Very useful in unreplicated factorials, where
there is no error for t tests.
""",
    "main_effects": """
Shows how the predicted response changes when **one** factor goes from low to high, with the others held at the
reference point (center). **Sloped** line = influential factor; **curved** = quadratic effect; **flat** = no
effect. The shaded band is the 95% confidence interval of the predicted mean. Note: if there are interactions,
one factor's effect depends on the others (see *Interactions*).
""",
    "interaction": """
Each line shows the effect of the X-axis factor with the other factor at one level. **Parallel lines = no
interaction** (the effect of X is the same at any level of the other factor). **Lines that diverge, cross or have
different slopes = interaction**: the best setting of one factor depends on the other.
""",
    "surface": """
The **3D surface** and the **contour** show the predicted response as a function of two factors (the others held
at the chosen values). In the contour, each line joins points with the **same response** (like elevation lines on
a map). Use them to find maxima, minima, saddles or plateaus and to see trade-offs between factors. The points are
the runs made on that "slice". Change the color palette in **🎨 Appearance** or **✏️ Edit chart**.
""",
    "perturbation": """
Compares all factors on the same chart: each curve moves one factor away from the reference point (0) with the
others fixed. **Steep** curves = sensitive factors; **curved** = quadratic effect; **flat** = little influence.
Great to see quickly which factors move the response most around the point of interest.
""",
    "residuals": """
The **residuals** (actual − predicted) check whether the assumptions of the analysis hold:
1. **Normal probability:** points on the line = normal residuals. "S" shape = heavy tails; isolated points =
   possible outliers.
2. **Residuals vs predicted:** patternless cloud = constant variance. **Funnel** (widening with the response) = use
   a transform (ln, sqrt; see Box-Cox).
3. **Residuals vs run order:** no trend = no time effect. Trends/steps = equipment drift or an uncontrolled
   variable (consider blocks).
4. **Predicted vs actual:** points near the diagonal = good fit.
**Studentized** residuals beyond ±3 (dotted lines) suggest outliers: check them before excluding.
""",
    "residual_table": """
- **Studentized residual:** residual divided by its standard error; |value| > 3 = suspicious.
- **Leverage:** how much the run "pulls" the model towards itself (0 to 1). High = isolated point in the region.
- **Cook's distance:** total influence of the run on the model. > 1 = the model changes a lot without it.
""",
    "boxcox": """
**Box-Cox** looks for the best power λ to transform the response (y^λ) so that the residuals have constant
variance and are normal. The curve shows ln(SSE) for each λ: the **minimum** is the best λ and the dotted lines
mark the **95% confidence interval**. If the λ of the current transform (diamond) is inside the interval, no
change is needed. Usual values: λ = 1 (none), 0.5 (sqrt), 0 (ln), −1 (1/y).
""",
    "prediction": """
Type the conditions and see the predicted response.
- **CI (confidence interval):** where the **mean** response at these conditions lies (95% confidence).
- **PI (prediction interval):** where **a single new run** should fall. It is wider because it includes the noise.
Use the PI for **confirmation runs**: if the result falls inside it, the model is confirmed.
""",
    "significance_heatmap": """
The **significance map** crosses **model terms** (columns) with **responses** (rows).
- Each colored cell is a term with a p-value (by default only p < α).
- Color is **−log₁₀(p)**: more intense means smaller p (stronger evidence against the null).
- Cells without a significant term are coded as **0** on the scale (the colorbar starts at 0).
- Works for any DoE (factorial, RSM, mixture, with/without blocks) as long as **≥2 responses** are fitted.
- Use the map α and the «significant only» / «include block» options to refine the view — models are unchanged.
""",
    "ternary": """
In the **ternary plot** each vertex is a pure component (within its limits), each edge is a binary blend and the
interior holds three-component blends. Colors/contour lines show the predicted response. Blank areas lie outside
the component limits. The numbers at the vertices are the actual amount of the component at that vertex. With
more than 3 components, the others are held at the chosen values.
""",
    "cox": """
The **Cox trace plot** shows the effect of each component: starting from the reference blend, one component is
increased (or decreased) while keeping the **ratio** between the others. **Sloped** curves = influential
components; **flat** curves = the component can be swapped for the others without changing the response. Useful
with 4+ components, when a ternary plot cannot show everything.
""",
    "process_tab": """
In **mixture + process** experiments, the effect of the process factors may depend on the formulation (mixture ×
process interaction). Pick a fixed blend and look at the process effects and surfaces; switch blends to compare.
""",
    "desirability": """
**Desirability** (Derringer-Suich) turns each response into a score **d between 0 and 1**:
- **Maximize:** d = 0 below the lower limit, rising to 1 at the upper limit ("good enough").
- **Minimize:** the opposite.
- **Target:** d = 1 at the target, dropping to 0 at the limits.
- **In range:** d = 1 between the limits, 0 outside.
- **Weight:** shape of the curve (1 = linear; > 1 demands getting closer to the ideal; < 1 is more lenient).
- **Importance (1-5):** how much this response counts in the trade-off between responses.
The **overall desirability D** is the weighted geometric mean of the d's: if **any** response is unacceptable
(d = 0), D = 0. The optimizer looks for the settings with the highest D.
""",
    "solutions": """
The optimizer lists **up to 100 solutions** (or as many as the search can find), **ranked by overall desirability
D** — the geometric mean weighted by each response's **Importance**. Solution 1 = best trade-off. Columns show
factors, predicted responses, individual **d** and D. Solutions with similar D are near-equivalent alternatives:
pick the cheapest, safest or most robust. **Always confirm** with 2–3 runs at the chosen setting and compare with
the prediction interval.
""",
    "chart_edit": """
- **Directly on the chart:** click the title, axis titles, legend or texts to edit them; drag the legend. Great for
  fine-tuning before downloading the image (📷 icon on the chart toolbar). These edits are lost when the chart is
  recomputed.
- **✏️ Edit chart** (below each chart): titles, texts, color of each bar/series, palette, width, height and
  font sizes (title, axis titles, tick labels, other text). Full width is the default. Kept during the session.
- **🎨 Chart appearance** (sidebar): fonts, sizes, colors of titles and axes, grid, background, palettes and
  format/resolution of the exported image, for **all** charts.
""",
}


GUIDE = """
## DoE Studio complete guide

### 1. What is design of experiments (DoE)?
Instead of changing **one factor at a time**, DoE changes **several factors at once** following a plan. With
fewer experiments you find out **which factors matter**, **how they interact** and **which setting is best**,
with an equation (model) that predicts the response throughout the studied region.

### 2. Step by step
1. **Design:** choose *Process* (independent factors such as temperature and time) or *Mixture* (components of a
   formulation that add up to 100%). Type the factors, choose the design, check the **evaluation** (power, FDS)
   and click **Use this design**. Download the spreadsheet for the lab.
2. **Run** the experiments in the order of the **Run Order** column (randomized).
3. **Data:** type/paste the results or import the completed spreadsheet. If needed, **augment** the design.
4. **Analysis:** for each response, start with the suggested model. Read the **automatic interpretation**, the
   ANOVA, the Pareto chart and the residuals; remove non-significant terms; check Box-Cox.
5. **Optimization:** set the goal of each response and click **Optimize**.
6. **Confirm:** make 2-3 runs at the optimum and compare with the prediction interval (Prediction tab).

### 3. Glossary
| Term | Meaning |
|---|---|
| Factor | controlled variable (temperature, time...) |
| Level | value of a factor used in the experiment (e.g. 60 and 90 °C) |
| Response | measured result (yield, hardness...) |
| Run | one experiment (one row of the table) |
| Main effect | average change of the response when a factor goes from low to high |
| Interaction | when the effect of one factor depends on the level of another |
| Curvature | response that does not change linearly (A² terms, center points) |
| Coded units | scale -1 (low) to +1 (high); makes effects comparable |
| Replicate | full repetition of a setting; measures pure error |
| Block | group of homogeneous runs (same day/lot); its effect is removed |
| Randomization | random run order so effects are not confused with time |
| Alias | two effects that cannot be separated in the design |
| Resolution | degree of aliasing of a fraction (III, IV, V) |
| p-value | chance that the observed effect is just noise |
| α (alpha) | p-value threshold for calling something significant (usually 0.05) |
| Lack of fit | test of whether the model describes the data well |
| Desirability | 0-1 score used to combine several responses in optimization |
| Pseudo-component | 0-1 scale of mixture components that respects the minimums |

### 4. Reading the results (summary)
| Item | What to look for |
|---|---|
| Model p-value | < α (significant model) |
| p-value of each term | < α: the term has a real effect |
| Lack of fit | p > α (the model fits the data) |
| Adjusted vs predicted R² | difference < 0.2 |
| Adequate precision | > 4 |
| Residuals | normal, patternless, no points beyond ±3 |
| Box-Cox | current transform inside the λ CI |

### 5. Features
- **Process designs:** 2^k factorial, multilevel, fractional (with alias structure), Plackett-Burman,
  Box-Behnken, CCD (circumscribed, inscribed, face-centered), D-optimal with constraints and blocks.
- **Mixtures:** simplex-lattice, simplex-centroid, augmented, extreme vertices/D-optimal with bounds and
  constraints; Scheffé models; ternary plots, 3D surface and Cox trace.
- **Mixture + process:** crossed or reduced models, crossed or D-optimal designs.
- **Categorical factors** with effect coding and **blocks** in every design type.
- **Design evaluation:** degrees of freedom, standard errors, VIF, power, leverage, FDS, D-efficiency.
- **Sequential augmentation:** D-optimal, axial, fold-over, center points, replicates.
- **Analysis:** type III ANOVA, lack of fit, coefficients with CI and VIF, predicted R², adequate precision,
  Lenth for saturated factorials, transforms, Box-Cox, automatic hierarchical term removal, residual diagnostics
  (studentized, leverage, Cook), automatic interpretation.
- **Charts:** Pareto, half-normal, main effects, interactions, 3D surface, contour, perturbation, ternary, Cox
  trace, residuals, Box-Cox, FDS, desirability. All editable.
- **Optimization:** multi-response desirability with goals, weights and importances, constrained regions and
  fixed factors.
- **Excel:** lab spreadsheet, import, per-response report and optimization results.
- **Language:** English.

### 6. Customizing charts
- **Click** the title, axes or legend of any chart to edit the text in place; the 📷 icon downloads the image with
  your edits.
- **✏️ Edit chart** (below each chart): axis titles, legends, color of each bar/series/point, palette and height.
  Kept for the session.
- **🎨 Chart appearance** (sidebar): font, size and color of titles and axes, axis lines and grid, background,
  theme, contour and series palettes, significant/non-significant colors, image format (PNG, SVG...) and
  resolution.

### 7. Tips and FAQ
- **How many center points?** 3 to 6 are usually enough to estimate pure error and test curvature.
- **The model is not significant.** Ranges too narrow, large measurement error or factors without effect. Widen
  the ranges, replicate or review the measurement.
- **Significant lack of fit.** Try a higher-order model (you may need to augment the design), a transform, or
  check outliers.
- **High R² but low predicted R².** Too many terms or very influential runs: simplify the model.
- **Funnel-shaped residuals.** Use ln or sqrt (see Box-Cox).
- **I can't go beyond the limits.** Use a face-centered CCD, Box-Behnken or D-optimal.
- **Hard-to-change factors** (e.g. oven temperature): group the runs into blocks and declare them in the analysis.
- **Coded vs actual units:** the coded equation compares effects; the actual one is for calculations.
"""


def text(key: str) -> str:
    return EXPLAIN[key]


def guide() -> str:
    return GUIDE
