# Contributing

DoE Studio is private. Changes should keep the conventional Design of Experiments workflow working, and should keep Robustness Analysis optional.

## Tests

From the repository root, with the development environment installed:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt -c constraints.txt
.venv/bin/python tests/run_all.py
```

On Windows the virtual environment is `.venv` and the launcher creates it. On macOS the launcher uses `.venv-mac`.

`DOE_SLOW=1` also runs the slow portability tests, which download the pinned packages. Leave it unset for the ordinary suite.

A test that cannot run must be reported as `SKIP` or `N/A`. It must not return early and then be printed as `ok`.

## Scientific changes

Do not change a statistical formula, acceptance rule, or reliability threshold only to match a document. If a discrepancy is found:

1. Record the implemented equation in `docs/ROBUSTNESS_METHODOLOGY.md` or `docs/SCIENTIFIC_AUDIT.md`.
2. State whether the source is a published method, an adaptation, or an original computational rule.
3. Add or update a numerical test against an independent implementation or a published example.
4. Only then change the code, in a separate commit that names the equation.

Do not add a citation that is not in the source you checked. `doe/about.py` keeps the allow-list of verified DOIs.

## Data

Do not commit experimental projects, spreadsheets, chromatograms, reports, or absolute paths to a personal machine. `.gitignore` excludes `.doestudio`, Excel, and PDF files for that reason. Examples must be synthetic or explicitly public.
