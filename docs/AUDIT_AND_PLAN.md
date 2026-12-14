# Audit notes and next steps

This file is a maintainer record. It is not part of the distributed documentation and it is not a validation claim.

Date of this separation: 13 December 2026. Source inspected: `jabreumiranda/doe-cursor`, branch `main`, commit `747ea2f` (20 November 2026), plus the single earlier commit `9a8769d`. One branch. One release tag, `v2026-11-20`, which is a portable zip of that backup. No pull requests.

The original repository was not modified.

Two behavior changes were made, both to match behavior the code or its tests already stated:

- New robustness criteria no longer preload a domain-specific example. They start inactive, with blank limits.
- A constant response was stored with R² = 1. The warning in `fit_model` already says that R² is undefined when every run is equal, and `test_constant_response_is_explicitly_undefined` already requires NaN. The value 1 came from a round-off gap between the null-model and full-model sums of squares. R², adjusted R², predicted R², and PRESS are now NaN in that case. The coefficient vector is unchanged.
- **Generate new runs** cleared its button key before the widget was created, so the click never ran. The key is already excluded from saved projects. The early clear was removed. The augmentation formulas were not changed.

## Confirmed defects

1. **Tests that passed by returning.** `tests/test_model_reliability_hplc.py` in the backup, and the project-file tests in `test_opt_search_domain.py` and `test_manual_candidate.py`, returned immediately when a personal `.doestudio` file was absent. The runner then printed success. Those tests were not transferred. The same pattern in `test_heteroscedasticity_blocks_definitive_and_pi` now raises if the synthetic series does not produce a significant Breusch–Pagan result.

2. **OFAT note assertion did not match the note.** `test_ofat_boundary_interval_known_plane` required the words “conditional” or “condicional”. The implemented note says that the slice moves one factor at a time. The assertion was aligned with the note. The interval calculation was not changed.

3. **Point acceptance uses a float tolerance; interval acceptance does not.** `evaluate_value` allows \(\tau\). `evaluate_interval` does not. Recorded in `docs/ROBUSTNESS_METHODOLOGY.md`. Left as implemented.

4. **`ModelAvailability.available` is true for marginal models.** The name reads like “usable for a claim”. Definitive use is `design_space_ok`. Callers that check only `available` can over-read a marginal fit. Not changed.

5. **OFAT walk bound uses the requested grid count.** In `ofat_acceptance_interval`, the contiguous run is grown with `while right < n - 1`, where `n` is the requested number of nodes (default 81), not the length of the grid after the reference level is inserted. If that insertion makes the grid longer than `n`, the last node can be omitted. If `lo == hi`, `numpy.unique` shortens the grid and the same comparison can index past the end. The interval formula was not changed. A later edit should bound the walk by the grid length, with a test for an off-grid reference and for a zero-width window.

6. **Confirmation does not use the design-space gate.** `confirmation_predictions` can mark a marginal model as passing in conservative mode whenever the numerical prediction interval is finite. `evaluate_design_space` withholds a definitive claim for that same model. Both behaviors were left as written.

## Unresolved methodological questions

Carried forward from `docs/SCIENTIFIC_AUDIT.md`, still open:

- Montgomery and Cornell editions behind the textbook tests and the fractional-factorial generators are not recorded.
- D-optimal exchange is not shown to be identical to a published Fedorov listing.
- The Box–Cox interval is a grid of log residual sums of squares, not the 1964 profile likelihood.
- The reduced mixture–process term list is named for Kowalski, Cornell, and Vining (2000) without a line-by-line check.
- Fraction of design space and D-efficiency still need a primary citation matched to the formulas.
- VIF \(> 10\), Cook \(> 1\), adequate precision \(> 4\), and the interpretation thresholds are heuristics.

Specific to Robustness Analysis, and **not** cleared by this document:

- The gates \(R^2_{\mathrm{pred}} < 0.30\), \(< 0.70\), and the \(0.20\) gap are software rules.
- The OFAT window is a discrete one-factor scan. It is not a published range formula.
- Intersecting separate prediction intervals is not a joint region for several responses.
- Hull membership uses factors \(1.25\) (neighbor distance) and \(1.05\) (leverage) with no recorded source.
- Exact fits are labeled `reliable` for the mean map and have no prediction interval. Whether that label should be a third state is undecided.
- Lack of fit that is significant only because pure error is tiny still blocks a definitive claim. That may be the right scientific caution. It needs an explicit policy, not a silent change.

## Dependencies on personal files

Removed from this repository rather than patched in place:

- Every `.doestudio` project, spreadsheet, PDF, HTML report, audit JSON, and figure under the backup root and `report_figs/`.
- `build_hplc_responses.py`, `patch_doestudio_12_responses.py`, `gerar_relatorio_doe.py`, `_gen_focus_canvas.py`, `_gen_opt_canvas.py`.
- `scripts/` (`hplc_candidate_selection.py`, `save_hplc_treated_project.py`, `make_gradiente_categorical.py`, `audit_hplc_analysis_treatment.py`).
- `tests/test_model_reliability_hplc.py` and `tests/_probe_robustness.py`.
- The project-file tests inside `test_opt_search_domain.py`, `test_manual_candidate.py`, and `test_chromatography.py`.

`tests/test_press.py` keeps the synthetic PRESS check that had been sitting in the excluded HPLC file.

Windows and macOS user-profile paths are not in this tree. A portability test fails the suite if one is introduced.

## Features kept

The DoE workflow in `doe/` and `app.py` is the backup’s workflow: designs, models, ANOVA, diagnostics, desirability, project files, Excel import/export, bilingual interface, and the optional robustness screen. `doe/chromatography.py` remains a small helper for resolution and plate count. It is not an HPLC application.

## Prioritized next steps

Do these before any public release and before describing Robustness Analysis as validated.

1. **Choose a license** and replace `LICENSE`. The file is all-rights-reserved on purpose.
2. **Create the private GitHub repository** `jabreumiranda/doe-studio` if it does not already exist, and push this history. Do not make it public until that is an explicit decision.
3. **Record the textbook editions** used for `tests/test_core.py`, then attach ISBN and year in the audit.
4. **Write the reliability policy** for lack of fit versus predicted \(R^2\), as a decision. Do not retune 0.30 / 0.70 until a source or a simulation study is in the repository.
5. **Add a direct test** that `interpret()` treats adequate precision of exactly 4 as the audit describes.
6. **Match or relabel** the D-optimal exchange, the Box–Cox interval, and the mixture–process term list. Relabeling is preferable to a citation that has not been checked.
7. **Decide the float-tolerance inconsistency** in acceptance, with a test that locks the chosen rule.
8. **Keep personal experimental files out.** New examples stay synthetic or public, as in `examples/`.

## What this pass did not do

No redesign of the interface, no translation of stored Portuguese column names, and no change to OLS, ANOVA, PRESS, desirability, or the robustness masks beyond the removal of the preloaded example.
