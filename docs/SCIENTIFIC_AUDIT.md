> Carried into this repository on 13 December 2026 without changing the statistical claims below.
> The audit date remains 19 October 2026. Personal experimental results are not part of this repository.
> This audit does not establish regulatory or peer-reviewed validation of the software.

# DoE Studio — Internal Scientific Audit Report

**Application version:** 1.0.0  
**Audit date:** 2026-10-19  
**Scope:** Map every implemented design, model, diagnostic, optimization and interpretation rule to code, equations (as implemented), references, validation evidence and limitations.  
**Integrity rule:** No invented DOIs, editions, validation claims or “validated because NumPy was used” assertions. Items that cannot be confidently matched to a source are marked **technical review** or **citation needed**.

User-facing summary: application tab **ℹ️ Sobre / About** (`doe/about.py`). This file is the detailed internal record.

---

## 1. Architecture (facts from the codebase)

| Layer | Role |
|-------|------|
| `doe/designs.py`, `mixture.py`, `optimal.py`, `augment.py` | Experimental designs and matrices |
| `doe/model.py` | Term lists, coding, model matrix |
| `doe/analysis.py` | OLS, ANOVA, LOF, Lenth, diagnostics, transforms |
| `doe/evaluate.py` | Power, VIF, FDS (pre-experiment) |
| `doe/optimize.py` | Derringer–Suich desirability + search |
| `doe/interpret.py` | Automatic textual interpretation heuristics |
| `app.py` | Streamlit UI only (no alternate estimators) |
| Runtime deps | NumPy, SciPy, pandas, Plotly, Streamlit, openpyxl |
| Test-only deps | statsmodels, patsy, formulaic (`requirements-dev.txt`) |

**statsmodels is not imported from `doe/`.** It is used only in `tests/test_crosscheck.py`, `tests/test_audit.py` and `tests/test_integration.py` as an independent numerical reference (patsy builds its own design matrices).

---

## 2. Separation of foundations

| Kind | Examples in this project |
|------|--------------------------|
| **Theoretical references** | Lenth 1989; Duan 1983; Scheffé 1958; Plackett–Burman 1946; Box–Behnken 1960; Box–Cox 1964; Breusch–Pagan 1979; Koenker 1981; Derringer–Suich 1980; Cook 1977; McLean–Anderson 1966; Kowalski–Cornell–Vining 2000; Fedorov 1972 (book); Montgomery / Cornell textbooks (edition not recorded) |
| **Handbooks (background)** | NIST/SEMATECH e-Handbook, Process Improvement ch. 5 — https://www.itl.nist.gov/div898/handbook/pri/pri.htm — cited as background, **not** as proof that formulas were copied from NIST |
| **Computational implementations** | `numpy.linalg.pinv`, SciPy distributions / Shapiro–Wilk, pandas tabular I/O |
| **Runtime dependencies** | `requirements.txt` |
| **Development / validation tools** | statsmodels (+ patsy/formulaic) |
| **Validation datasets / benchmarks** | Montgomery/Cornell numerical examples hard-coded in `tests/test_core.py`; Monte Carlo power/coverage in `tests/test_audit.py` and `tests/test_crosscheck.py` |

---

## 3. Verified methods and references

DOIs below were checked against publisher records in this audit and are listed in `doe.about.VERIFIED_DOIS`.

| Method id | Code | Reference (verified) | What was matched | Validation evidence |
|-----------|------|----------------------|------------------|---------------------|
| `lenth` | `analysis._lenth` | Lenth (1989), Technometrics 31:469–473, https://doi.org/10.1080/00401706.1989.10488595 | PSE = 1.5·median{|e_i| : \|e_i\| < 2.5 s₀}, s₀ = 1.5·median\|e\|; df = m/3 | Hand calculation + Montgomery Ex. 6.2 (`test_lenth_matches_hand_calculation`, `test_filtration_rate_2_4`) |
| `transforms_mean` (smearing) | `FitResult.predict_mean` | Duan (1983), JASA 78:605–610, https://doi.org/10.1080/01621459.1983.10478017 | Average of inverse-transformed (fitted + residual) | vs statsmodels / simulation (`test_audit`) |
| `desirability` | `optimize.*` | Derringer & Suich (1980), JQT 12:214–219, https://doi.org/10.1080/00224065.1980.11980968 | Individual d and geometric-mean D | Analytical D + feasibility tests (`test_audit`) |
| `pb` | `designs.plackett_burman` | Plackett & Burman (1946), Biometrika 33:305–325, https://doi.org/10.1093/biomet/33.4.305 | Screening / Hadamard-type two-level designs | Orthogonality X′X = nI for k = 2…23 |
| `bbd` | `designs.box_behnken` | Box & Behnken (1960), Technometrics 2:455–475, https://doi.org/10.1080/00401706.1960.10489912 | Pairwise edge construction | Run counts + RSM crosscheck (BBD used in UI example / crosscheck path) |
| `scheffe_models` | `model._mixture_terms` | Scheffé (1958), JRSS-B 20:344–360, https://doi.org/10.1111/j.2517-6161.1958.tb00299.x | Canonical polynomials, no intercept under ∑xᵢ=1 | Yarn elongation coeffs + statsmodels Scheffé fit |
| `extreme_vertices` | `mixture.extreme_vertices` | McLean & Anderson (1966), Technometrics 8:447–454, https://doi.org/10.1080/00401706.1966.10490377 | Constrained mixture vertices (named in docstring) | Feasibility / sum / bounds tests |
| `breusch_pagan` | `analysis.breusch_pagan` | Breusch & Pagan (1979) https://doi.org/10.2307/1911963 + Koenker (1981) https://doi.org/10.1016/0304-4076(81)90062-2 | Studentized LM = n R² of e² on X | Matches `het_breuschpagan(..., robust=True)` |
| `cook_leverage` | `FitResult.residual_table` | Cook (1977), Technometrics 19:15–18, https://doi.org/10.1080/00401706.1977.10489493 | Cook’s distance formula | vs statsmodels `get_influence()` |
| `box_cox` | `analysis.box_cox` | Box & Cox (1964), JRSS-B 26:211–243, https://doi.org/10.1111/j.2517-6161.1964.tb00553.x | Power family / scaled transform | ln SSE grid vs statsmodels (**CI construction: technical review**) |
| `combined_reduced` | `model.candidate_terms` | Kowalski, Cornell & Vining (2000), Comm. Stat. 29:2255–2280, https://doi.org/10.1080/03610920008832606 | Named for reduced mixture×process model | Simulation recovery tests (**term-list line match: technical review**) |
| `dopt_process` / `mixture_dopt` | `optimal.d_optimal` | Fedorov (1972), *Theory of Optimal Experiments*, Academic Press, ISBN 0-12-250750-9 (no DOI in this audit) | Named exchange / D-criterion foundation | Orthogonal factorial recovery tests (**exact algorithm equivalence: technical review**) |

### Textbook attributions (edition/year **not** recorded in-repo)

| Method | Attribution in code/tests | Evidence |
|--------|---------------------------|----------|
| `full2`, `frac`, blocking, `ccd`, OLS/ANOVA examples | Montgomery, *Design and Analysis of Experiments* | Ex. 6.2 filtration effects; Ex. 7.2 blocks; Ex. 11.2 CCD yield (`test_core`) |
| `mixture_lattice`, yarn example | Cornell / Montgomery Ex. 11.5 | Coefficients [11.7, 9.4, 16.4, 19.0, 11.4, −9.6] |

**Recommendation:** record the exact print edition used by the project (ISBN + year) before claiming page-level correspondence.

---

## 4. Validation evidence (by suite)

| Suite | Nature | Independence |
|-------|--------|--------------|
| `tests/test_core.py` | Published textbook numbers | Same implementation under test, but expected values come from literature comments |
| `tests/test_crosscheck.py` | statsmodels OLS/ANOVA/influence/VIF/Box–Cox/Lenth hand calc | **Independent** design matrix via patsy formulas |
| `tests/test_audit.py` | Simulation power/coverage; BP; desirability analytics; edge cases | Independent SciPy/statsmodels where noted |
| `tests/test_integration.py` | End-to-end Excel + statsmodels | Independent reference fit |
| `tests/test_about.py` | Inventory ↔ code; DOI allowlist; About UI text | Meta-audit |

**What this is not:** regulatory IQ/OQ/PQ, accredited method validation, or peer-reviewed publication of the software itself.

---

## 5. Crosscheck summary (statsmodels / SciPy)

When these tests pass, the following quantities agree within the tolerances coded in the tests:

- Coefficients, SE, t, p, confidence intervals  
- Type III / term tests (where comparable)  
- Lack-of-fit vs cell-means construction  
- Studentized residuals, leverage, Cook’s distance  
- VIF  
- Box–Cox ln SSE on a λ grid  
- Lenth PSE vs hand calculation  
- Breusch–Pagan/Koenker LM and p  
- Power formulas vs noncentral distributions and Monte Carlo  

Any future change to `fit_model` must keep `test_crosscheck` and `test_audit` green before claiming numerical continuity.

---

## 6. Items under technical review / citation needed

### 6.1 Citation needed (`citation_needed=True` in `doe/about.py`)

| id | Issue | Recommended next step |
|----|-------|------------------------|
| `augment` | Axial / fold-over / replicate / conditional D-augment implemented; no complete original citation recorded beyond generic Montgomery | Cite Box–Wilson / fold-over literature after matching algorithms; add published augmentation example |
| `vif` | Computation matches statsmodels; **source for warn-if-VIF>10** not verified | Document as software heuristic or cite a textbook rule with edition/page |
| `power_fds` | t/F power crosschecked; FDS sampling and D-efficiency formula lack a verified primary citation | Cite FDS / fraction of design space literature after formula match; clarify mixture sampling |
| `interpretation` | Heuristic thresholds (R² gap 0.2, R²p>0.5, Cook>1, \|r\|>3, AP>4, Shapiro α=0.05) | Treat as UX rules; optionally align wording with NIST analysis guidance without claiming NIST endorsement |

### 6.2 Technical review (source cited; detailed formula↔code match incomplete)

| id | Issue |
|----|-------|
| `fullgen` | Multilevel full factorial sizes tested; no published matrix example |
| `dopt_process`, `mixture_dopt` | Multi-start exchange + ridge; not proven identical to a published Fedorov listing |
| `combined_reduced` | Named KCV 2000; term expansion not line-checked against the paper |
| `box_cox` | Family cited; discrete grid + SSE CI vs full 1964 likelihood profile |
| `ccd` fractions for k>5 | Rotatability α = n_f^{1/4} tested for k=3; higher-k fractions need edition-specific check |

### 6.3 Known software discrepancy (fixed in this audit)

- **Adequate precision messaging:** `interpret.py` used success iff `adeq > 4` but previously printed “< 4” for the failure branch, which was wrong when `adeq == 4`. Message text now says **≤ 4**, matching `analysis.py` (`warning` only if strictly `< 4` for the analysis banner; interpretation treats equality as warning). No statistical formula was changed.

---

## 7. Interpretation rules (executable heuristics)

From `doe/interpret.py` and related warnings in `doe/analysis.py`:

| Rule | Threshold / behavior |
|------|----------------------|
| Model / term significance | p < α (user-chosen) |
| Lack of fit | warning if p < α |
| R² agreement | “good” if R²_adj − R²_pred ≤ 0.2; stronger success if also R²_pred > 0.5 |
| Adequate precision | success only if > 4 |
| Shapiro–Wilk | on studentized residuals, n∈[3,5000]; warn if p < 0.05 |
| Outlier flag | \|studentized residual\| > 3 |
| Influence flag | Cook > 1 |
| Numeric main effect wording | Δy ≈ 2β for coded −1→+1 |
| Heteroscedasticity (analysis) | Koenker BP p < α |
| Multicollinearity (analysis) | any VIF > 10 |

These are **not** peer-reviewed decision rules of the software; they assist reading of outputs.

---

## 8. Validation plan (forward)

For each method still in technical review or citation needed:

1. **Identify** a primary source (paper or specific textbook edition/pages).  
2. **Extract** the formula or algorithm as published.  
3. **Diff** against the implementation; record any intentional deviation.  
4. **Add** a test with published numbers or an independent reference implementation.  
5. **Only then** clear `citation_needed` / `technical_review` and update About.

Priority order recommended:

1. Record Montgomery & Cornell editions used for existing textbook tests.  
2. Fedorov exchange: document algorithm steps vs Fedorov (1972) / AS 295 and add a published D-optimal example.  
3. Box–Cox CI: decide SSE-based vs profile-likelihood and cite accordingly.  
4. KCV reduced model: term-by-term checklist vs Kowalski et al. (2000).  
5. FDS / D-efficiency primary citation.  
6. Direct unit tests for `interpret()` thresholds (including AP = 4).  
7. Published Plackett–Burman / Box–Behnken numerical tables (beyond orthogonality / size).

---

## 9. Unresolved questions

1. Which exact edition of Montgomery supplied `FRACTIONAL_GENERATORS` and Examples 6.2 / 7.2 / 11.2?  
2. Is LOF cell definition that includes block identity the intended protocol for all blocked designs?  
3. When should Lenth activate beyond classical unreplicated 2-level factorials?  
4. Should VIF>10 and Cook>1 remain hardcoded, or become user settings with citations?  
5. Does mixture FDS sampling (Dirichlet of vertices) match any published FDS definition for constrained regions?

---

## 10. Limitations (software + science)

- Classical OLS inference assumptions; diagnostics warn, do not sandwich-correct SE.  
- Exact fit / constant response → undefined t/p/SE.  
- D-optimal and desirability searches are heuristic (local / multi-start).  
- Categorical optimization: exhaustive only ≤ 256 combinations.  
- Retransformation without smearing targets the conditional **median**.  
- No claim of regulatory validation or NIST compliance.  
- Numerical bit-identity across library versions is not guaranteed; `.doestudio` stores versions when available.

---

## 11. Recommended next steps (summary)

1. Freeze textbook editions in README / About.  
2. Close technical-review items in §6 with formula diffs + tests.  
3. Add `interpret()` threshold tests.  
4. Keep DOI allowlist discipline (`VERIFIED_DOIS`) for any new citation.  
5. Do **not** change statistical formulas solely to “match documentation”; if a discrepancy appears, document it here and propose a correction with evidence (as done for the AP = 4 message wording).

---

## 12. Test execution (this audit)

Executed on 2026-10-19 with `DOE_SLOW=0`:

```text
.venv\Scripts\python.exe tests\run_all.py
→ TOTAL ok 99, FAIL 0, SKIP 4, N/A 0 ; run_all exit=0
```

Including `test_about.py` (7 ok), `test_core.py` (18 ok), `test_crosscheck.py` (8 ok), `test_audit.py`, `test_integration.py`, UI and portability suites. Slow portability install tests skipped by design.
