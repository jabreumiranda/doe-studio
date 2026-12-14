"""Checks that the running Python can run DoE Studio (used by the launchers).

Exit codes: 0 = ready; 2 = Python older than MIN_PYTHON; 3 = packages missing, with other versions than
requirements.txt, or failing to import (details printed). Any other non-zero code means the interpreter itself is
broken. Run with:  <venv python> tools/check_env.py
"""
from __future__ import annotations

import importlib
import importlib.metadata as md
import sys
from pathlib import Path

MIN_PYTHON = (3, 12)
MODULES = {"numpy": "numpy", "pandas": "pandas", "scipy": "scipy", "matplotlib": "matplotlib",
           "plotly": "plotly", "streamlit": "streamlit", "openpyxl": "openpyxl"}


def requirements(path: Path) -> list[tuple[str, str]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            name, _, version = line.partition("==")
            out.append((name.strip(), version.strip()))
    return out


def problems(req_file: Path) -> list[str]:
    found = []
    reqs = requirements(req_file)
    for name, version in reqs:
        try:
            got = md.version(name)
        except md.PackageNotFoundError:
            found.append(f"{name}: ausente / missing")
            continue
        if version and got != version:
            found.append(f"{name}: {got} (esperado / expected {version})")
    if not found:
        listed = {name.lower() for name, _ in reqs}
        for name, module in MODULES.items():
            if name not in listed:
                continue
            try:
                importlib.import_module(module)
            except Exception as exc:  # noqa: BLE001 - any import failure means a broken install
                found.append(f"{name}: falha ao importar / import failed ({type(exc).__name__}: {exc})")
    return found


def main() -> int:
    if sys.version_info < MIN_PYTHON:
        print(f"Python {sys.version.split()[0]} < {MIN_PYTHON[0]}.{MIN_PYTHON[1]}")
        return 2
    req = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "requirements.txt"
    found = problems(req)
    if found:
        print("\n".join(found))
        return 3
    print("ENV_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
