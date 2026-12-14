# DoE Studio

DoE Studio is a local application for Design of Experiments. It builds experimental designs, fits regression models, reports ANOVA and residual diagnostics, and searches for a numerical optimum. Robustness Analysis is an optional module for the region around a chosen operating point. Factorial, response-surface, mixture, and D-optimal studies use the design, model, diagnostic, and optimization tools on their own.

The application is written in Python and Streamlit. It runs on the user’s computer and opens in a browser. The interface is available in Portuguese and English, on Windows and macOS. Saved projects use the `.doestudio` extension, a versioned zip archive.

**Version 1.0.0.** Author and developer: Julio Abreu Miranda. Repository: [jabreumiranda/doe-studio](https://github.com/jabreumiranda/doe-studio).

The statistical implementation has no formally demonstrated scientific or regulatory validation. `docs/SCIENTIFIC_AUDIT.md` records the designs, models, diagnostics, and optimization as implemented, including assumptions and open questions (audit date 19 October 2026). `docs/ROBUSTNESS_METHODOLOGY.md` records the equations used by the optional Robustness Analysis module. Those documents describe the code. Shipped data are limited to the synthetic example in `examples/`.

## Experimental designs

- Full and fractional factorial designs, including blocking
- Plackett–Burman designs
- Box–Behnken and central composite designs
- Mixture designs and mixture–process designs, including simplex lattice, simplex centroid, and extreme-vertices constructions
- D-optimal designs and design augmentation

## Analysis, diagnostics, and optimization

- Ordinary least squares, ANOVA, and lack of fit
- Residual diagnostics
- Power, variance inflation factors, and fraction of design space, computed before the experiment
- Numerical optimization with the Derringer–Suich desirability function

A chromatography helper (`doe/chromatography.py`) computes resolution and theoretical plates from retention time and peak width at half-height. It stands apart from a DoE study.

## Robustness Analysis

Robustness Analysis is optional. It evaluates user-defined acceptance criteria around a chosen operating point and can report a model-based map of the studied region together with one-factor intervals. Desirability optimization and this module are separate: the search does not call the module, and the module does not use overall desirability as a robustness score.

`docs/ROBUSTNESS_METHODOLOGY.md` states the equations that the code computes, the assumptions attached to them, and the points that remain open. The module has no formally demonstrated scientific or regulatory validation.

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
| `examples/README.md` | Description of the synthetic factorial table |

## Example

`examples/synthetic_factorial.csv` is a synthetic two-factor, three-level factorial. The responses were generated from a known polynomial and then rounded. They are an illustration, not a laboratory result. Factor ranges, the generating equations, and how to load the table are in `examples/README.md`.

## Author

Julio Abreu Miranda is the author and developer of DoE Studio.

Version 1.0.0. Source repository: https://github.com/jabreumiranda/doe-studio

## License

DoE Studio is distributed under the MIT License. The full text is in [LICENSE](LICENSE).
