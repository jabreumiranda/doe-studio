# DoE Studio

DoE Studio is a local application for Design of Experiments. It builds an experimental design, fits regression models, reports analysis of variance and residual diagnostics, and searches for a numerical optimum with the Derringer–Suich desirability function. Robustness Analysis is an optional module for the region around a chosen operating point.

The application is written in Python and Streamlit. It runs on the user’s computer and opens in a browser. The interface is English. Windows and macOS are supported. Saved projects use the `.doestudio` extension, a versioned zip archive.

**Version 1.0.0.** Author and developer: Julio Abreu Miranda. Repository: [jabreumiranda/doe-studio](https://github.com/jabreumiranda/doe-studio).

## Main capabilities

- Experimental design for process factors, mixture components, and mixture–process studies
- Ordinary least squares, analysis of variance, lack of fit, and residual diagnostics
- Numerical optimization by desirability
- Optional Robustness Analysis around an operating point
- Excel import and export, and a saved project file

## Experimental design methods

- Full factorial designs and fractional factorial designs, including blocking
- Plackett–Burman designs
- Box–Behnken and central composite designs (response surface methodology)
- Mixture designs and mixture–process designs, including simplex lattice, simplex centroid, and extreme-vertices constructions
- D-optimal designs and design augmentation

## Statistical analysis and optimization

- Ordinary least squares, analysis of variance, and lack of fit
- Residual diagnostics
- Power, variance inflation factors, and fraction of design space, computed before the experiment
- Prediction intervals and confidence intervals
- Numerical optimization with the Derringer–Suich desirability function

## Robustness Analysis

Robustness Analysis is optional. It evaluates user-defined acceptance criteria around a chosen operating point and can report a model-based map of the studied region together with one-factor intervals. Desirability optimization and this module are separate: the search does not call the module, and the module does not use overall desirability as a robustness score.

`docs/ROBUSTNESS_METHODOLOGY.md` states the equations that the code computes, the assumptions attached to them, and the points that remain open.

## Installation requirements

Python 3.14 is suggested. Python 3.12 and 3.13 also run the pinned packages. Python 3.11 cannot install the pinned NumPy, pandas, and SciPy builds. The first run needs a network connection to install those packages. Later runs stay on the computer.

## Windows and macOS

**Windows.** Double-click `Start_DoE.bat`. The first run creates `.venv` and installs the pinned packages. Details: `README Windows.md`.

**macOS.** In Terminal, from this folder:

```bash
chmod +x Start_DoE.command
./Start_DoE.command
```

Details: `README MacOS.md`.

From an existing environment:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -c constraints.txt
.venv/bin/streamlit run app.py
```

On Windows the same steps use `python` when that is the installed command. The launchers remain the supported start on Windows and macOS.

## Quick start

1. Start the application with the launcher for your system.
2. If a previous session left an unsaved draft, the opening page asks to **Recover work** or **Discard draft** before the tabs appear. Discard the draft to start from the empty project.
3. In the sidebar, open **Examples** and choose **Example: process (Box-Behnken + catalyst)**. The built-in examples are synthetic. After this example loads, **1. Design** shows the same Box-Behnken matrix, and **4. Optimization** starts with Yield maximized and Impurity minimized.
4. Walk through **2. Data**, **3. Analysis**, and **4. Optimization**.
5. Use **5. Robustness & Design Space** only when you want that optional module.
6. Save a `.doestudio` project, or export the design and reports to Excel.

## Synthetic example

`examples/synthetic_factorial.csv` is a synthetic two-factor, three-level factorial. The responses were generated from a known polynomial and then rounded. They are an illustration, not a laboratory result. Factor ranges, the generating equations, and how to load the table are in `examples/README.md`.

## Documentation

| Document | Role |
| --- | --- |
| `docs/ROBUSTNESS_METHODOLOGY.md` | Equations implemented for Robustness Analysis, with assumptions and open questions |
| `docs/SCIENTIFIC_AUDIT.md` | 19 October 2026 audit of designs, models, diagnostics, and optimization |
| `examples/README.md` | Description of the synthetic factorial table |
| `README Windows.md`, `README MacOS.md` | Installation and a first session on each system |

## Testing

```bash
.venv/bin/pip install -r requirements-dev.txt -c constraints.txt
.venv/bin/python tests/run_all.py
```

`statsmodels` is used only as an independent numerical reference in the tests. The application does not import it.

## Scientific limitations

The statistical implementation has no formally demonstrated scientific or regulatory validation. `docs/SCIENTIFIC_AUDIT.md` records the designs, models, diagnostics, and optimization as implemented, including assumptions and open questions (audit date 19 October 2026). `docs/ROBUSTNESS_METHODOLOGY.md` records the Robustness Analysis equations. Those documents describe the code. They are not a peer-reviewed validation and they are not a regulatory qualification.

## Citation

If you use this software, cite it with the metadata in `CITATION.cff`. That citation does not establish scientific or regulatory validation of the implementation.

## License

DoE Studio is distributed under the MIT License. The full text is in [LICENSE](LICENSE).

## Author

Julio Abreu Miranda is the author and developer of DoE Studio.

Version 1.0.0. Source repository: https://github.com/jabreumiranda/doe-studio
