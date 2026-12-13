# DoE Studio

DoE Studio is a local application for Design of Experiments. It builds experimental designs, fits regression models, reports ANOVA and diagnostics, searches for a numerical optimum, and can optionally study the region around an operating point.

Robustness Analysis is optional. A factorial, response-surface, mixture, or D-optimal study can be completed without it.

The application is Streamlit. It runs on your computer and opens in a browser. Project files use the `.doestudio` extension, a versioned zip archive. The interface is available in Portuguese and English.

This repository is the independent software project. It does not contain personal experimental datasets. The statistical implementation is **not** claimed to be scientifically validated. See `docs/SCIENTIFIC_AUDIT.md` and `docs/ROBUSTNESS_METHODOLOGY.md`.

Version 1.0.0. No open-source license has been selected (`LICENSE`). The intended private GitHub repository is [jabreumiranda/doe-studio](https://github.com/jabreumiranda/doe-studio).

## What the application covers

- Factorial and fractional factorial designs, including blocking
- Plackett–Burman designs
- Box–Behnken and central composite designs
- Mixture designs and mixture–process designs
- D-optimal designs and design augmentation
- Ordinary least squares, ANOVA, lack of fit, and residual diagnostics
- Power, variance inflation factors, and fraction of design space, before the experiment
- Derringer–Suich desirability for numerical optimization
- Optional Robustness Analysis around a chosen operating point

A small chromatography helper (`doe/chromatography.py`) computes resolution and theoretical plates from retention time and peak width at half-height. It is not required for a DoE study.

## Run the application

Python 3.12 or newer is required. Python 3.11 cannot install the pinned NumPy, pandas, and SciPy builds.

**Windows.** Double-click `Iniciar_DoE.bat`. The first run creates `.venv` and installs the pinned packages. Details: `README Windows.md`.

**macOS.** In Terminal, from this folder:

```bash
chmod +x Iniciar_DoE.command
./Iniciar_DoE.command
```

Details: `README MacOS.md`.

From an existing environment:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt -c constraints.txt
.venv/bin/streamlit run app.py
```

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt -c constraints.txt
.venv/bin/python tests/run_all.py
```

`statsmodels` is used only as an independent numerical reference in the tests. The application does not import it.

## Documentation

| Document | Role |
| --- | --- |
| `docs/ROBUSTNESS_METHODOLOGY.md` | Equations actually implemented for Robustness Analysis, with assumptions and open questions |
| `docs/SCIENTIFIC_AUDIT.md` | 19 October 2026 audit of designs, models, diagnostics, and optimization |
| `docs/AUDIT_AND_PLAN.md` | Defects, unresolved methods, and the next implementation steps |
| `examples/` | One synthetic factorial table |

## Provenance

The code was separated from the private backup `jabreumiranda/doe-cursor` (branch `main`, commit `747ea2f`, 20 November 2026). That repository was not modified. Personal experimental files that lived there were not copied here.
