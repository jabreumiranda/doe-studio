"""Builds dist/DoE_Studio_<date>.zip with everything another person needs (no virtual environments).

Run with:  python tools/gerar_pacote.py      (or double-click Gerar_Pacote.bat on Windows)
"""
from __future__ import annotations

import datetime as dt
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP = "DoE Studio"
INCLUDE = ["app.py", "requirements.txt", "constraints.txt", "requirements-dev.txt", "Iniciar_DoE.bat",
           "Iniciar_DoE.command", "Abrir_Doestudio.bat", "Abrir_Doestudio.ps1", "Abrir_Doestudio.command",
           "Associar_Extensao_Doestudio.bat", "Associar_Extensao_Doestudio.command",
           "Desassociar_Extensao_Doestudio.bat", "README Windows.md", "README MacOS.md",
           "README.md", "LICENSE", "CITATION.cff", "doe", "tests",
           "tools/check_env.py", "tools/associate_doestudio.py", "docs", ".streamlit"]
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".venv", ".venv-mac", "DoE Studio Project.app"}
SKIP_NAMES = {"pyvenv.cfg"}
SKIP_SUFFIXES = {".pyc", ".pyo"}
# Local scratch from preference tests. Not part of the distributed suite.
SKIP_TREES = ("tests/_tmp_prefs",)
EXECUTABLE = {"Iniciar_DoE.command", "Abrir_Doestudio.command", "Associar_Extensao_Doestudio.command"}
LF_ONLY = {"Iniciar_DoE.command", "Abrir_Doestudio.command", "Associar_Extensao_Doestudio.command",
           "check_env.py"}


def _under_skipped_tree(path: Path) -> bool:
    rel = path.relative_to(ROOT).as_posix()
    return any(rel == tree or rel.startswith(tree + "/") for tree in SKIP_TREES)


def files() -> list[Path]:
    out = []
    for name in INCLUDE:
        p = ROOT / name
        if not p.exists():
            sys.exit(f"Arquivo não encontrado / missing file: {name}")
        if p.is_file():
            out.append(p)
            continue
        out += [f for f in sorted(p.rglob("*")) if f.is_file() and f.suffix not in SKIP_SUFFIXES
                and f.name not in SKIP_NAMES and not f.name.startswith("_probe")
                and not SKIP_DIRS & set(f.relative_to(ROOT).parts)
                and not _under_skipped_tree(f)]
    return out


def main(dist: Path | None = None) -> Path:
    dist = dist or ROOT / "dist"
    dist.mkdir(exist_ok=True)
    target = dist / f"DoE_Studio_{dt.date.today():%Y-%m-%d}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files():
            rel = f.relative_to(ROOT).as_posix()
            data = f.read_bytes()
            info = zipfile.ZipInfo(f"{TOP}/{rel}", date_time=dt.datetime.now().timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix, so macOS honors the permission bits below
            if f.name in LF_ONLY:
                data = data.replace(b"\r\n", b"\n")  # a CRLF shell script does not run on macOS
            if f.name in EXECUTABLE:
                info.external_attr = (0o100755 << 16)
            else:
                info.external_attr = (0o100644 << 16)
            z.writestr(info, data)
    return target


if __name__ == "__main__":
    path = main()
    with zipfile.ZipFile(path) as z:
        n = len(z.namelist())
    print(f"Pacote criado / package created: {path}")
    print(f"{n} arquivos, {path.stat().st_size / 1024:.0f} KB")
