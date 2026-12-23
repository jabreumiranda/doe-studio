# DoE Studio: macOS

Software for **design and analysis of experiments (DoE)**: factorials, Plackett-Burman, Box-Behnken, central composite (CCD), D-optimal, mixtures (simplex and extreme vertices), mixture + process, blocking, ANOVA, equations, Pareto charts, response surfaces, residual diagnostics, Box-Cox and desirability optimization.

It runs on your Mac and opens in your web browser (Safari, Chrome, Firefox). Once installed it needs no internet connection, and your data never leave your machine.

> On Windows? See the **README Windows.md** file.

### 1. What you need

- **macOS 11 (Big Sur) or newer**, Intel or Apple Silicon (M1/M2/M3/M4).
- **Python 3.14 is suggested.** Python 3.12 and 3.13 also run the pinned packages. Python 3.11 does not work: the pinned library versions do not exist for it. You only install it once.
- **Internet on the first run only**, to download the libraries (about 300 MB).

**Install Python (if you don't have it yet).** The Python that ships with macOS (3.9) is too old. Install a newer one:

1. Go to [python.org/downloads/macos](https://www.python.org/downloads/macos/) and download the **macOS 64-bit universal2 installer** of the latest version.
2. Open the `.pkg` file and follow the installer (Continue → Agree → Install).

To check, open **Terminal** (Spotlight `⌘ + Space` → type "Terminal") and type `python3 --version`. You should see `Python 3.14`. Version 3.12 or 3.13 also works.

### 2. Opening the program

**First time only, and only if needed**, allow the launcher to run. If you received the zip built by `Build_Package`, the launcher is usually already allowed and you can skip to the next block. Do this step if double-clicking gives an "access privileges" error:

1. Open **Terminal**.
2. Type `chmod +x ` (with a trailing space), **drag the `Start_DoE.command` file** from the program folder into the Terminal window and press **Enter**. This gives the file permission to run, which can be lost when the folder is copied from Windows or a USB drive, or re-zipped by another program.

From then on, to open the program:

1. In Finder, open the program folder (`DoE Studio`).
2. **Double-click `Start_DoE.command`**.
   - If macOS says the file is from an **"unidentified developer"**, **right-click it → Open → Open**. This is only needed once. On newer macOS versions, go to **System Settings → Privacy & Security** and click **"Open Anyway"**.
3. A Terminal window opens:
   - **The first time**, it installs everything by itself (you will see "Setting up the DoE Studio environment..."). This takes a few minutes.
   - **After that**, it starts in a few seconds.
4. Your browser opens automatically at **http://localhost:8501**. If it doesn't, type that address into the browser (the exact address is shown in Terminal, on the `Local URL` line).

> **Keep the Terminal window open while you use the program.** It is the engine of DoE Studio.

The Mac environment lives in the `.venv-mac` folder, separate from the Windows `.venv`. That way the same folder can be used on both systems (e.g. through OneDrive).

**Closing the program:**

1. Save your work (see section 5).
2. Close the browser tab.
3. In the Terminal window, press `Ctrl + C`, then close the window (`⌘ + W`).

**Manual way (alternative).** In Terminal, go to the program folder (`cd `, drag the folder in and press Enter) and run:

```bash
python3 -m venv .venv-mac
.venv-mac/bin/python -m pip install -r requirements.txt -c constraints.txt
.venv-mac/bin/python -m streamlit run app.py
```

`requirements.txt` pins the library versions and `constraints.txt` pins the indirect dependencies, the same ones used in the tests.

The first two lines are only needed the first time.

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

1. Type the results into the response columns, or **paste straight from Excel or Numbers** (`⌘ + V`).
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

- **Native project (`.doestudio`)**: in the sidebar, use **New / Open / Save / Save as…**. Stores the full state (design, data — including empty responses —, models and optimization). After editing the table, **Save** again and replace the old file. **ℹ️ About** tab; details in `docs/SCIENTIFIC_AUDIT.md`.
- **Excel**: **"Save data (Excel)"** (lab spreadsheet; **Downloads**). Without a saved `.doestudio` or Excel, browser-only memory is lost.
- To resume with Excel: tab **2. Data** → import. With `.doestudio`: **Open project**, `./Start_DoE.command /path/file.doestudio`, or double-click (below).
- **Double-click `.doestudio` (macOS):** run `./Associate_Doestudio.command` once (creates `DoE Studio Project.app`). In Finder: right-click → **Get Info** → **Open with** → **DoE Studio Project** → **Change All…**. Alternative: `./Open_Doestudio.command file.doestudio`.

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
- **Fonts on the Mac:** some fonts in the list (Segoe UI, Calibri, Cambria, Consolas) are Windows fonts and only work if Microsoft Office is installed. Without them the browser uses a similar font. Prefer Arial, Helvetica, Times New Roman, Georgia, Verdana or Courier New.

### 7. Troubleshooting

| Problem | Solution |
|---|---|
| "could not be executed because you do not have appropriate access privileges" | You skipped the `chmod +x` step in section 2 |
| "unidentified developer" or "cannot be opened" | Right-click the file → **Open**, or **System Settings → Privacy & Security → Open Anyway** |
| "Python 3.12 or newer not found" | Install Python from [python.org](https://www.python.org/downloads/macos/) (section 1) and open the launcher again |
| Asks to install the "command line developer tools" | You can cancel and install Python from python.org (section 1), or accept the installation |
| The browser did not open | Type **http://localhost:8501** in the browser (or the `Local URL` shown in Terminal) |
| A different port shows up (8502, 8503...) | Another copy of the program is already running. Use the address shown, or close the other Terminal window |
| I copied the folder to another Mac and it won't start | The launcher checks that the `.venv-mac` environment really works (including broken links) and rebuilds it by itself when it came from another Mac, is incomplete or corrupted. If it still fails, delete the **`.venv-mac`** folder (it is hidden: in Finder, `⌘ + Shift + .` shows hidden files) and open the launcher again |
| I want to know the environment state without opening the program | In Terminal, in the program folder: `DOE_CHECK_ONLY=1 ./Start_DoE.command`. It answers `ENV_OK`, `ENV_MISSING`, `ENV_INCOMPLETE` or `ENV_BROKEN` |
| Installation failed on the first run | Check the internet connection (and company proxy) and open the launcher again. The incomplete installation is deleted automatically |
| The launcher fails with an odd error such as `bad interpreter` or `$'\r': command not found` | The file was edited on Windows and got Windows line endings. In Terminal, in the program folder, run `sed -i '' $'s/\r$//' Start_DoE.command` |
| A result doesn't make sense | Read the result's "ℹ️ What does this mean?" and the **📖 Guide** tab. Also check the **Residuals** plots |

### 8. For advanced users

**Folder layout:**

```text
app.py                         User interface (Streamlit)
Start_DoE.command / .bat     Start the program (macOS / Windows)
Open_Doestudio.command        Open a .doestudio file
Associate_Doestudio.command  Register double-click (creates DoE Studio Project.app)
Open_Doestudio.bat / .ps1     Windows equivalents
Associate_Doestudio.bat / Unregister_Doestudio.bat  Windows association
requirements.txt / constraints.txt / requirements-dev.txt
Build_Package.bat / tools/build_package.py   Zip under dist/ (section 9)
tools/check_env.py / associate_doestudio.py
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
- `test_about.py` checks the **About** tab (inventory matches code, DOIs only from the verified allowlist, `docs/SCIENTIFIC_AUDIT.md`).
- `test_project.py` round-trips the native `.doestudio` file.
- `test_portability.py` tests the `tools/check_env.py` checker, checks the `.venv-mac` environment, the zip package and absolute paths, and checks the syntax of `Start_DoE.command` with `bash -n`. Running the launcher with broken environments, the clean install and really opening the program are only automated on Windows; on a Mac those tests show up as `SKIP`.
- `run_all.py` runs every suite and summarizes each test: `ok` (passed), `FAIL` (failed), `SKIP` (could not run on this computer, with the reason) and `N/A` (does not apply to this copy). The zip package tests only run in the development folder, because the package builder is not inside the zip.

```bash
.venv-mac/bin/python -m pip install -r requirements-dev.txt -c constraints.txt   # first time only
.venv-mac/bin/python tests/run_all.py        # every suite at once
.venv-mac/bin/python tests/test_core.py
.venv-mac/bin/python tests/test_crosscheck.py
.venv-mac/bin/python tests/test_style.py
.venv-mac/bin/python tests/test_app.py
.venv-mac/bin/python tests/test_audit.py
.venv-mac/bin/python tests/test_integration.py
.venv-mac/bin/python tests/test_portability.py
```

Tested versions: Python 3.14, Streamlit 1.66, pandas 3.0, NumPy 2.5, SciPy 1.18, Plotly 7.1 and openpyxl 3.1 (full list in `constraints.txt`). Python 3.14 is the suggested version. The same packages also install on Python 3.12 and 3.13 on macOS (Intel and Apple Silicon).

**Clean install (to reproduce the results):** unzip the package (section 9) into a new folder and open `Start_DoE.command`. It creates `.venv-mac`, installs exactly the versions in `requirements.txt` and `constraints.txt`, and checks the environment with `tools/check_env.py` before opening.

### 9. Sharing with other people

1. In Terminal, in the program folder, run:

   ```bash
   .venv-mac/bin/python tools/build_package.py
   ```

   This creates `dist/DoE_Studio_YYYY-MM-DD.zip` (about 150 KB). To open the folder, run `open dist`.
2. Send that zip by e-mail, Teams, OneDrive or USB drive.
3. The person who receives it:
   - unzips it (on a Mac, double-click; on Windows, right-click → **Extract All**);
   - opens the **DoE Studio** folder;
   - follows the README for their system (`README MacOS.md` or `README Windows.md`).

What the package includes and leaves out:

- **It includes** the program, launchers, `.doestudio` scripts, both READMEs, `docs/SCIENTIFIC_AUDIT.md`, requirements/constraints and the tests.
- **It leaves out** the package builder (`tools/build_package.py` and `Build_Package.bat`).
- **It leaves out** `.venv-mac` (machine-specific). First run installs locally (Python 3.14 is suggested; 3.12 or 3.13 also work; internet is required that first time).
- **It leaves out** experiment data: keep your `.doestudio` and/or Excel files.
- The Mac launcher is packed with execute permission. After unzipping, run `./Associate_Doestudio.command` if you want double-click on `.doestudio`.

**When you update the program**, build a new package (the file name includes the date) and send it again. Recipients can unzip it over the old folder, replacing the files. That keeps their installation, so the program still starts quickly.
