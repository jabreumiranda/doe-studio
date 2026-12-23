"""Runs every test suite in its own process and summarizes the real outcome of each test.

Run with:  <venv python> tests/run_all.py            (DOE_SLOW=1 also runs the slow portability tests)
A suite that stops with an exception is reported as interrupted; tests after the failure did not run.
"""
from __future__ import annotations

import importlib.metadata as md
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITES = ["test_core.py", "test_crosscheck.py", "test_style.py", "test_app.py", "test_audit.py",
          "test_integration.py", "test_about.py", "test_project.py", "test_press.py",
          "test_robustness.py", "test_manual_candidate.py",
          "test_opt_search_domain.py", "test_session_persist.py", "test_save_widget_flush.py",
          "test_portability.py"]
LINE = re.compile(r"^(ok|FAIL|SKIP|N/A)\s+(test_\w+)")


def environment() -> str:
    versions = []
    for name in ("numpy", "pandas", "scipy", "plotly", "streamlit", "openpyxl", "statsmodels"):
        try:
            versions.append(f"{name} {md.version(name)}")
        except md.PackageNotFoundError:
            versions.append(f"{name} ausente/missing")
    return (f"{platform.platform()} | Python {platform.python_version()} ({sys.executable})\n"
            f"{', '.join(versions)} | DOE_SLOW={os.environ.get('DOE_SLOW', '0')}")


def main() -> int:
    print(environment())
    total = {"ok": 0, "FAIL": 0, "SKIP": 0, "N/A": 0}
    bad_suites = []
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    for suite in SUITES:
        t0 = time.time()
        r = subprocess.run([sys.executable, str(ROOT / "tests" / suite)], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env)
        counts = {k: 0 for k in total}
        print(f"\n=== {suite} (exit {r.returncode}, {time.time() - t0:.0f} s)")
        for line in r.stdout.splitlines():
            m = LINE.match(line)
            if m:
                counts[m.group(1)] += 1
                print("  " + line)
            elif line.startswith("SKIP (part"):
                print("  " + line)
        for k in total:
            total[k] += counts[k]
        if r.returncode != 0:
            bad_suites.append(suite)
            if not counts["FAIL"]:
                # An aborted suite used to leave TOTAL at FAIL 0 even though the exit code was 1.
                total["FAIL"] += 1
                print("  INTERROMPIDA / INTERRUPTED - os testes seguintes não rodaram / later tests did not run:")
                print("  " + "\n  ".join(r.stderr.strip().splitlines()[-8:]))
    print("\nTOTAL " + ", ".join(f"{k} {v}" for k, v in total.items()))
    if bad_suites:
        print("Suítes com falha ou interrompidas / failed or interrupted suites: " + ", ".join(bad_suites))
    return 1 if bad_suites else 0


if __name__ == "__main__":
    sys.exit(main())
