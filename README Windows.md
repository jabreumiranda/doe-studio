# DoE Studio: Windows

Software for **design and analysis of experiments (DoE)**: factorials, Plackett-Burman, Box-Behnken, central composite (CCD), D-optimal, mixtures (simplex and extreme vertices), mixture + process, blocking, ANOVA, equations, Pareto charts, response surfaces, residual diagnostics, Box-Cox and desirability optimization.

It runs on your computer and opens in your web browser (Edge, Chrome, Firefox). Once installed it needs no internet connection, and your data never leave your machine.

> On a Mac? See the **README MacOS.md** file.

### 1. What you need

- **Windows 10 or 11**.
- **Python 3.14 is suggested.** Python 3.12 and 3.13 also run the pinned packages. Python 3.11 does not work: the pinned library versions do not exist for it. You only install it once.
- **Internet on the first run only**, to download the libraries (about 300 MB).

**Install Python (if you don't have it yet):**

1. Go to [python.org/downloads](https://www.python.org/downloads/) and download the latest version for Windows.
2. Run the installer and **tick "Add python.exe to PATH"** on the first screen. This step is important.
3. Click **Install Now** and wait for it to finish.

To check, open the Start menu, type `cmd`, open the Command Prompt and type `python --version`. You should see something like `Python 3.14.x`.

### 2. Opening the program

1. Open the program folder (`DoE Studio`).
2. **Double-click `Start_DoE.bat`**.
   - If the blue **"Windows protected your PC"** warning appears, click **More info → Run anyway**.
3. A black window opens:
   - **The first time**, it installs everything by itself (you will see "Setting up the DoE Studio environment..."). This takes a few minutes.
   - **After that**, it starts in a few seconds.
4. Your browser opens automatically at **http://localhost:8501**. If it doesn't, type that address into the browser (the exact address is shown in the black window, on the `Local URL` line).

> **Keep the black window open while you use the program.** It is the engine of DoE Studio.

**Closing the program:**

1. Save your work (see section 5).
2. Close the browser tab.
3. Close the black window (or press `Ctrl + C` inside it).

**Manual way (alternative).** Open PowerShell in the program folder and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

`requirements.txt` pins the library versions and `constraints.txt` pins the indirect dependencies, the same ones used in the tests. The first two lines are only needed the first time.

### 3. The screen at a glance

- **Sidebar (left):**
  - **Ready-made examples**: process (Box-Behnken + catalyst), mixture (yarn elongation) and mixture + process. They are a great way to learn.
  - **🎨 Chart appearance**: colors, palettes, fonts and axes for every chart.
  - **Save data (Excel)**.
- **Main tabs:** **1. Design → 2. Data → 3. Analysis → 4. Optimization → 5. Robustness & Design Space**, plus the **📖 Guide** and **ℹ️ About** tabs. The interface is English.
- **"ℹ️ What does this mean?" buttons** sit next to every result and explain how to read it.

> **Tip to get started:** click **"Example: process"** in the sidebar and walk through tabs 2, 3 and 4 to see everything working with the built-in synthetic example. If the opening page shows an automatic draft, choose **Recover work** or **Discard draft** first. **Discard draft** starts from the empty project.

### 4. Running an experiment, step by step

**Step 1: Design (tab "1. Design")**

1. Choose the **Experiment type**:
   - **Process**: independent factors (temperature, time, pH...).
   - **Mixture**: components that add up to a fixed total (e.g. 100% of a formulation). You can also add **process factors** (mixture + process).
2. Fill in the **Factors** table:
   - **Numeric**: type the name, unit, **Minimum (-1)** and **Maximum (+1)**.
   - **Categorical**: type the levels separated by semicolons (e.g. `A; B; C`).
   - Use the **Add factor** / **Remove last factor** buttons below the table.
3. Choose the **Design type**:

   | Goal | Suggested design |
   |---|---|
   | Screening (many factors, find which ones matter) | Plackett-Burman or Fractional factorial |
   | Effects and interactions | Two-level full factorial |
   | Optimization / curvature (response surface) | Box-Behnken or Central composite (CCD) |
   | Constrained region or a fixed number of runs | D-optimal |
   | Mixtures | Simplex-lattice, Simplex-centroid or D-optimal / extreme vertices |

   If in doubt, click **"Which design should I choose?"**.
4. Set the **Options**: center points, replicates, blocks, response names (comma-separated) and randomization.
5. (Optional) Open **"📐 Design evaluation"** to see, before running anything, the **power** to detect each effect, the **VIF** and the prediction precision.
6. Click **"Use this design"**.
7. Click **"Download lab spreadsheet (Excel)"** to take the run list to the bench. **Perform the runs in "Run Order"** (randomized order).

**Step 2: Data (tab "2. Data")**

1. Type the results into the response columns, or **paste straight from Excel** (`Ctrl + V`).
2. You can also **import a spreadsheet** (the one downloaded in step 1, or any Excel/CSV file with factors and responses in columns).
3. Runs with an empty response are skipped in the analysis.
4. Extra tools:
   - **Add a response column**.
   - **Augment the design**: add runs to an experiment you have already done (axial points, fold-over, center points, replicates or D-optimal), e.g. to turn a factorial into a CCD.
   - **Evaluate the current design**.

**Step 3: Analysis (tab "3. Analysis")**

1. Choose the **Response**, the **Model** (one is suggested), the **Transform** (if needed) and **α** (default 0.05).
2. Tick **"Remove non-significant terms automatically"** to simplify the model while keeping hierarchy. You can also pick the terms by hand.
3. Read the **Automatic interpretation** at the top. It sums up in plain text whether the model is significant, which factors matter and in which direction, lack of fit, R², residual normality and outliers.
4. Explore the sub-tabs:

   | Sub-tab | What it shows |
   |---|---|
   | ANOVA & coefficients | Significance of the model and of each term (p-value < α = significant), R², adjusted R², predicted R² |
   | Equations | Equation in coded and actual units, ready to copy |
   | Pareto / Half-normal | Which effects are really large |
   | Main effects / Interactions | How each factor changes the response |
   | Surface / Contour | Response map in 3D and as contour lines (ternary for mixtures) |
   | Perturbation / Cox trace | Sensitivity of the response to each factor or component |
   | Residuals | Model diagnostics: normality, constant variance, outliers, Cook's distance |
   | Box-Cox | Tells you whether to transform the response (ln, square root, inverse...) |
   | Prediction | Predicted value, with confidence and prediction intervals, for any setting |

5. Click **"Download report for this response (Excel)"** to save the ANOVA, coefficients, equations, residuals and interpretation.

**Step 4: Optimization (tab "4. Optimization")**

1. For each response, set the **Goal** (Maximize, Minimize, Target, In range or None), the **limits**, the **weight** and the **importance**.
2. Adjust the **Search region**. To hold a factor fixed, type the same value as minimum and maximum.
3. Click **"Optimize"**.
4. Look at the **Solutions found**, ranked by overall desirability **D** (0 = unacceptable, 1 = ideal), and at the desirability plots with the optimum marked.
5. Download the results to Excel. **Confirm the optimum in the lab** with a few verification runs.

### 5. Saving and resuming later

- **Native project (`.doestudio`)**: in the sidebar, use **New / Open / Save / Save as…**. That file stores the full state (design, data — including empty responses —, models, diagnostics and optimization). After editing the data table, click **Save** again and replace the old `.doestudio`. The **ℹ️ About** tab documents methods and references; details are in `docs/SCIENTIFIC_AUDIT.md`.
- **Double-click `.doestudio` (Windows):** run **once** `Associate_Doestudio.bat` (no admin). Undo with `Unregister_Doestudio.bat`. If you move the DoE Studio folder, associate again. If the file opens in **Chrome** instead: right-click → **Open with** → **Choose another app** → always use → browse to `Open_Doestudio.bat`. Log: `%TEMP%\doe_studio_open.log`.
- **Excel**: **"Save data (Excel)"** (lab spreadsheet only). Closing without saving a `.doestudio` or Excel loses what lived only in the browser.
- To resume with Excel, import in the **2. Data** tab. With `.doestudio`, double-click (after association) or use **Open project**.

### 6. Customizing charts

- **Click directly on a chart** to edit the title, axis titles, legend and annotations in place. These edits apply to the image downloaded with the 📷 icon, but they disappear when the chart is redrawn.
- **"✏️ Edit chart" button** below every chart (changes are kept for the session):
  - texts and axis titles;
  - an individual color for **each bar** or each series;
  - reference lines, that chart's contour palette and its height;
  - "Reset this chart" restores the defaults.
- **"🎨 Chart appearance"** in the sidebar applies to **all** charts:
  - contour/surface palettes (with a reverse option);
  - significant / non-significant colors;
  - font, size, color and bold for titles and axes;
  - axis color and width, grid, theme and background;
  - format (png, svg, jpeg, webp) and resolution of exported images.
- **To download a high-resolution chart**, hover over it and click the 📷 icon.

### 7. Troubleshooting

| Problem | Solution |
|---|---|
| The black window opens and closes, or says "python is not recognized" | Python is not installed or not on the PATH. Reinstall it, ticking **"Add python.exe to PATH"** |
| "Windows protected your PC" | Click **More info → Run anyway** |
| The browser did not open | Type **http://localhost:8501** in the browser (or the `Local URL` shown in the black window) |
| A different port shows up (8502, 8503...) | Another copy of the program is already running. Use the address shown, or close the other black window |
| I copied the folder to another computer and it won't start | The launcher checks that the `.venv` environment really works and rebuilds it by itself when it came from another computer, is incomplete or corrupted. If it still fails, delete the **`.venv`** folder and run `Start_DoE.bat` again |
| Installation failed on the first run | Check the internet connection (and company proxy), delete the `.venv` folder and try again |
| I want to know the environment state without opening the program | In the Command Prompt, in the program folder: `set DOE_CHECK_ONLY=1` then `Start_DoE.bat`. It answers `ENV_OK`, `ENV_MISSING` (not installed), `ENV_INCOMPLETE` (missing libraries or other versions) or `ENV_BROKEN` (the environment's Python does not run) |
| A result doesn't make sense | Read the result's "ℹ️ What does this mean?" and the **📖 Guide** tab. Also check the **Residuals** plots |

### 8. For advanced users

**Folder layout:**

```text
app.py                         User interface (Streamlit)
Start_DoE.bat / .command     Start the program (Windows / macOS)
Open_Doestudio.bat / .ps1     Open a .doestudio file (Windows double-click)
Open_Doestudio.command        Open a .doestudio file (macOS)
Associate_Doestudio.*  Register .doestudio double-click
Unregister_Doestudio.bat  Remove the association (Windows)
requirements.txt / constraints.txt / requirements-dev.txt
Build_Package.bat               Build the zip under dist/ (section 9)
tools/check_env.py             Environment check
tools/associate_doestudio.py   Windows .doestudio registry helper
docs/SCIENTIFIC_AUDIT.md       Internal scientific audit
dist/                          Built packages
doe/                           Core (version, about, project, designs, analysis, …)
tests/                         Automated tests (includes test_about, test_project)
```

**Run the tests:**

- `test_core.py` compares the results with worked examples from Montgomery (*Design and Analysis of Experiments*) and Cornell (*Experiments with Mixtures*).
- `test_crosscheck.py` redoes the calculations independently in **statsmodels** and compares them number by number: ANOVA, coefficients, lack of fit, R², PRESS, residuals, Cook's distance, intervals, blocks, mixtures, VIF and Box-Cox, plus power, which is checked by simulation.

- `test_audit.py` covers the scientific audit: "In range" goal search, categorical factors, back-transformation (median vs mean, with a lognormal simulation), power of quadratic terms and joint tests, and degenerate cases (constant response, exact fit, collinearity, missing data, heteroscedasticity).
- `test_integration.py` runs the whole flow (design → Excel → re-import with a missing response → fit → statsmodels → optimization → export → reopen) for factorial, response-surface and mixture experiments.
- `test_about.py` checks the **About** tab (inventory matches code, DOIs only from the verified allowlist, statsmodels only as a test dependency, `docs/SCIENTIFIC_AUDIT.md` present).
- `test_project.py` round-trips the native `.doestudio` file (empty planning, generated design, partial data, analysis, transform, Save as, corrupted file and future schema).
- `test_portability.py` runs the launcher with missing, incomplete and broken environments, tests the `tools\check_env.py` checker and checks the zip package. With `DOE_SLOW=1` it also installs the package from scratch, removes and corrupts libraries to check that the launcher repairs the environment, and really opens the program (about 6 minutes and a 150 MB download).
- `run_all.py` runs every suite and summarizes each test: `ok` (passed), `FAIL` (failed), `SKIP` (could not run on this computer, with the reason) and `N/A` (does not apply to this copy). The zip package tests only run in the development folder, because the package builder is not inside the zip.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c constraints.txt   # first time only
.\.venv\Scripts\python.exe tests\run_all.py        # every suite at once
.\.venv\Scripts\python.exe tests\test_core.py
.\.venv\Scripts\python.exe tests\test_crosscheck.py
.\.venv\Scripts\python.exe tests\test_style.py
.\.venv\Scripts\python.exe tests\test_app.py
.\.venv\Scripts\python.exe tests\test_audit.py
.\.venv\Scripts\python.exe tests\test_integration.py
.\.venv\Scripts\python.exe tests\test_portability.py
```

Tested versions: Python 3.14, Streamlit 1.66, pandas 3.0, NumPy 2.5, SciPy 1.18, Plotly 7.1 and openpyxl 3.1 (full list in `constraints.txt`). Python 3.14 is the suggested version. The same packages also install on Python 3.12 and 3.13, on Windows and macOS.

**Clean install (to reproduce the results):** download or build the zip (section 9), unzip it into a new folder and run `Start_DoE.bat`. It creates `.venv`, installs exactly the versions in `requirements.txt` and `constraints.txt`, and checks the environment with `tools\check_env.py` before opening. To repeat this test automatically: `set DOE_SLOW=1` then `.\.venv\Scripts\python.exe tests\test_portability.py`.

### 9. Sharing with other people

1. **Double-click `Build_Package.bat`**. It creates `dist\DoE_Studio_YYYY-MM-DD.zip` (about 150 KB) and opens the `dist` folder.
2. Send that zip by e-mail, Teams, OneDrive or USB drive.
3. The person who receives it:
   - unzips it (on Windows, right-click → **Extract All**; on a Mac, double-click);
   - opens the **DoE Studio** folder;
   - follows the README for their system (`README Windows.md` or `README MacOS.md`).

What the package includes and leaves out:

- **It includes** the program (`app.py`, `doe/`), launchers, `.doestudio` open/associate scripts, both READMEs, `docs/SCIENTIFIC_AUDIT.md`, requirements/constraints and the tests.
- **It leaves out** the package builder (`Build_Package.bat` and `tools\build_package.py`).
- **It leaves out** `.venv` (hundreds of MB; machine-specific). First run installs locally (Python 3.14 is suggested; 3.12 or 3.13 also work; internet is required that first time).
- **It leaves out** experiment data: keep your `.doestudio` and/or Excel files.
- The Mac launcher is packed with execute permission.
- After unzipping on Windows, run **once** `Associate_Doestudio.bat` if you want double-click on `.doestudio`.

**When you update the program**, build a new package (the file name includes the date) and send it again. Recipients can unzip it over the old folder, replacing the files. That keeps their installation, so the program still starts quickly.
