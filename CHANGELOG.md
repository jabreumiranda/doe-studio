# Changelog

## Unreleased

- The acceptance map colorbar shows both classes: red is “Does not meet criteria” and green is “Meets criteria”.
- The documentation suggests Python 3.14. Python 3.12 and 3.13 remain able to install the pinned packages.
- The process example sets the Design tab to the loaded Box-Behnken matrix, and it starts Optimization with Yield maximized and Impurity minimized.
- Optimization no longer reports a changed search domain after an unchanged search that includes a categorical factor.
- The robustness criteria column is labeled Active. Saved projects still store the column key `Ativo`.
- The D-optimal uniqueness test checks the determinant instead of one numeric-library index list. Test suites report a failed test and continue, and `run_all.py` counts an interrupted suite as a failure.
- The opening recovery prompt stacks Recover work and Discard draft, and the sidebar stays hidden until that choice is made. The README describes the prompt and the `python3` environment command.
- The application, launchers, and distributed documentation are English only. Portuguese is no longer a selectable interface language. The version number is unchanged.
- Launcher and association scripts use English filenames: `Start_DoE`, `Open_Doestudio`, `Associate_Doestudio`, `Unregister_Doestudio`, and `Build_Package.bat`. `tools/build_package.py` replaces `tools/gerar_pacote.py`.

## 1.0.0 — 2026-12-13

First public release of DoE Studio.

- The application, tests, launchers, and the 19 October 2026 scientific audit were carried over.
- Personal experimental projects, spreadsheets, reports, and research-specific scripts were not transferred.
- Default robustness criteria no longer preload a domain-specific example. Criteria start inactive, with blank limits.
- Statistical formulas were not changed.
- Robustness Analysis is documented in `docs/ROBUSTNESS_METHODOLOGY.md` and is not claimed to be scientifically validated.

The backup repository was not modified.
