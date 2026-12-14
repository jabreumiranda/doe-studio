"""Portability tests: launcher environment detection, package contents, absolute paths.

The Windows launcher is executed for real (diagnostic mode DOE_CHECK_ONLY=1, which only reports the state).
The macOS launcher needs bash and is only checked statically here.
Run with:  .venv\\Scripts\\python.exe tests\\test_portability.py
DOE_SLOW=1 adds a clean install from the zip, repair of incomplete/corrupted environments and a real app launch.

Result lines: "ok" passed, "FAIL" failed, "SKIP" could not run here (missing environment or tool),
"N/A" does not apply to this copy (e.g. the package builder is intentionally left out of the distributed zip).
"""
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import venv
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WIN = os.name == "nt"
HAS_PACKAGER = (ROOT / "tools" / "build_package.py").exists()
SKIPPED: list[str] = []  # parts of a test that could not run here; the rest of the test did run
_CLEAN: dict[str, Path] = {}


class NotApplicable(Exception):
    """The test does not apply to this copy of the program."""


def _require_packager():
    if not HAS_PACKAGER:
        raise NotApplicable("tools/build_package.py is intentionally left out of the distributed zip; "
                            "run this test in the development folder")


def _project_python() -> Path | None:
    name = os.environ.get("DOE_VENV") or (".venv" if WIN else ".venv-mac")
    p = ROOT / name / ("Scripts/python.exe" if WIN else "bin/python")
    return p if p.exists() else None


def _clean_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.startswith(("DOE_", "VIRTUAL_ENV", "PYTHONHOME",
                                                                      "PYTHONPATH", "STREAMLIT_"))}


def _workdir() -> Path:
    d = Path(tempfile.mkdtemp(prefix="doe ")) / "DoE teste ç"  # spaces and a non-ASCII character
    d.mkdir()
    for f in ("Start_DoE.bat", "Start_DoE.command", "requirements.txt", "constraints.txt"):
        shutil.copy2(ROOT / f, d / f)
    (d / "tools").mkdir()
    shutil.copy2(ROOT / "tools" / "check_env.py", d / "tools" / "check_env.py")
    return d


def _launcher_state(d: Path, venv_dir: str | Path | None = None) -> str:
    env = {**os.environ, "DOE_CHECK_ONLY": "1"}
    env.pop("DOE_VENV", None)
    if venv_dir is not None:
        env["DOE_VENV"] = str(venv_dir)
    r = subprocess.run(["cmd", "/c", str(d / "Start_DoE.bat")], cwd=d, env=env, capture_output=True, text=True,
                       timeout=300)
    lines = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
    assert lines, (r.stdout, r.stderr)
    return lines[-1]


def _bare_venv(path: Path) -> Path:
    venv.EnvBuilder(with_pip=False).create(path)
    return path


def test_launcher_detects_missing_functional_and_incomplete_envs():
    if not WIN:
        pytest.skip("Windows launcher (not on Windows)")
    d = _workdir()
    assert _launcher_state(d) == "ENV_MISSING"
    assert _launcher_state(d, d / "pasta que não existe") == "ENV_MISSING"
    vpy = _project_python()
    if vpy is None:
        SKIPPED.append("launcher reports ENV_OK for a complete environment (no .venv in this folder)")
    else:
        assert _launcher_state(d, vpy.parents[1]) == "ENV_OK"
    _bare_venv(d / ".venv")
    assert _launcher_state(d) == "ENV_INCOMPLETE"


def test_launcher_detects_broken_interpreters():
    if not WIN:
        pytest.skip("Windows launcher (not on Windows)")
    d = _workdir()
    # venv copied from another machine: pyvenv.cfg points to a Python that does not exist here
    v = _bare_venv(d / "copied")
    cfg = v / "pyvenv.cfg"
    cfg.write_text(re.sub(r"(?m)^(home|executable|base-executable)\s*=.*$",
                          lambda m: f"{m.group(1)} = C:\\Python_inexistente\\x", cfg.read_text()))
    assert _launcher_state(d, v) == "ENV_BROKEN"
    # corrupted interpreter file
    g = d / "garbage" / "Scripts"
    g.mkdir(parents=True)
    (g / "python.exe").write_bytes(b"not an executable")
    assert _launcher_state(d, d / "garbage") == "ENV_BROKEN"
    # broken symbolic link (needs Developer Mode or admin rights on Windows)
    s = d / "symlinked" / "Scripts"
    s.mkdir(parents=True)
    try:
        os.symlink(d / "nao_existe" / "python.exe", s / "python.exe")
    except OSError as exc:
        SKIPPED.append(f"broken symlink on Windows (cannot create symlinks: {exc.strerror})")
    else:
        assert _launcher_state(d, d / "symlinked") in ("ENV_MISSING", "ENV_BROKEN")


def _fake_site(name: str, version: str, module_source: str | None = None) -> Path:
    """Folder with a fake installed distribution, put first on PYTHONPATH so it shadows any real one."""
    site = Path(tempfile.mkdtemp())
    info = site / f"{name.replace('-', '_')}-{version}.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n", encoding="utf-8")
    if module_source is not None:
        (site / name).mkdir()
        (site / name / "__init__.py").write_text(module_source, encoding="utf-8")
    return site


def _check_env(req_text: str, site: Path | None = None, python: str = sys.executable):
    req = Path(tempfile.mkdtemp()) / "requirements.txt"
    req.write_text(req_text, encoding="utf-8")
    env = _clean_env()
    if site is not None:
        env["PYTHONPATH"] = str(site)
    return subprocess.run([python, str(ROOT / "tools" / "check_env.py"), str(req)], capture_output=True,
                          text=True, timeout=300, env=env)


def test_check_env_reports_version_mismatch():
    """Behaviour of the checker alone: it must not depend on what the running Python has installed."""
    if sys.version_info < (3, 12):
        r = _check_env("")
        assert r.returncode == 2, (r.returncode, r.stdout)
        pytest.skip(f"checker behaviour on Python {sys.version.split()[0]} (< 3.12 is rejected, as expected)")
    site = _fake_site("doe-fake-pkg", "1.0")
    r = _check_env("doe-fake-pkg==2.0\n", site)
    assert r.returncode == 3 and "doe-fake-pkg: 1.0 (esperado / expected 2.0)" in r.stdout, r.stdout
    r = _check_env("doe-fake-pkg==1.0\ndoe-pacote-inexistente==1.0\n", site)
    assert r.returncode == 3 and "doe-pacote-inexistente: ausente" in r.stdout and "doe-fake-pkg" not in r.stdout
    r = _check_env("numpy==0.0.1\n")  # never accepted, whether numpy is absent or has another version
    assert r.returncode == 3 and "numpy" in r.stdout, r.stdout
    r = _check_env("doe-fake-pkg==1.0\n", site)
    assert r.returncode == 0 and r.stdout.strip() == "ENV_OK", r.stdout + r.stderr


def test_check_env_reports_package_that_fails_to_import():
    if sys.version_info < (3, 12):
        pytest.skip(f"checker behaviour on Python {sys.version.split()[0]}")
    site = _fake_site("openpyxl", "3.1.5", "raise ImportError('pacote corrompido')\n")
    r = _check_env("openpyxl==3.1.5\n", site)
    assert r.returncode == 3 and "openpyxl: falha ao importar" in r.stdout and "corrompido" in r.stdout, r.stdout


def test_project_environment_is_complete():
    """The project's own environment (.venv on Windows, .venv-mac on macOS) has exactly the pinned versions."""
    vpy = _project_python()
    if vpy is None:
        pytest.skip("no project environment in this folder yet (the launcher creates it on the first run)")
    r = subprocess.run([str(vpy), str(ROOT / "tools" / "check_env.py")], capture_output=True, text=True,
                       timeout=300, env=_clean_env())
    assert r.returncode == 0 and r.stdout.strip() == "ENV_OK", r.stdout + r.stderr


def test_requirements_are_pinned_and_consistent_with_constraints():
    pins = {}
    for line in (ROOT / "constraints.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            n, _, v = line.partition("==")
            pins[n.lower().replace("_", "-")] = v
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        n, sep, v = line.partition("==")
        assert sep and v, f"unpinned requirement: {line}"
        assert pins[n.lower()] == v, (n, v, pins.get(n.lower()))


def test_launchers_use_relative_paths_and_valid_line_endings():
    bat = (ROOT / "Start_DoE.bat").read_bytes()
    sh = (ROOT / "Start_DoE.command").read_bytes()
    assert b"\r\n" in bat and bat.count(b"\n") == bat.count(b"\r\n")  # cmd needs CRLF for reliable labels
    assert b"\r" not in sh and sh.startswith(b"#!/bin/bash\n")
    text = (bat + sh).decode("utf-8")
    assert 'cd /d "%~dp0"' in text and 'cd "$(dirname "$0")"' in text
    assert "3.11" not in text  # pinned numpy/pandas/scipy need Python >= 3.12
    for needle in ("check_env.py", "constraints.txt"):
        assert text.count(needle) >= 2
    if shutil.which("bash") and not WIN:
        assert subprocess.run(["bash", "-n", str(ROOT / "Start_DoE.command")]).returncode == 0
    else:
        SKIPPED.append("bash -n syntax check of Start_DoE.command (bash not available)")


def test_doestudio_openers_and_association_scripts_exist():
    for name in ("Open_Doestudio.bat", "Open_Doestudio.ps1", "Associate_Doestudio.bat",
                 "Unregister_Doestudio.bat", "Open_Doestudio.command",
                 "Associate_Doestudio.command"):
        assert (ROOT / name).is_file(), name
    abrir = (ROOT / "Open_Doestudio.bat").read_text(encoding="utf-8")
    assert "Open_Doestudio.ps1" in abrir and "%~f1" in abrir
    ps1 = (ROOT / "Open_Doestudio.ps1").read_text(encoding="utf-8")
    assert "Start_DoE.bat" in ps1 and "doe_studio_open.log" in ps1
    assoc = (ROOT / "Associate_Doestudio.bat").read_text(encoding="utf-8")
    assert "associate_doestudio.py" in assoc
    helper = (ROOT / "tools" / "associate_doestudio.py").read_text(encoding="utf-8")
    assert "FileExts" in helper and "Open_Doestudio.ps1" in helper
    assert "Abrir_Doestudio.ps1" in helper  # unregister still removes the previous association
    assert "winreg" in helper
    iniciar = (ROOT / "Start_DoE.bat").read_text(encoding="utf-8")
    assert 'if "%~1"=="" pause' in iniciar  # no pause when opening a project file
    mac = (ROOT / "Open_Doestudio.command").read_bytes()
    assert b"\r" not in mac and mac.startswith(b"#!/bin/bash\n")


ABS_PATH = re.compile(r"[A-Za-z]:\\\\?Users\\\\?|/Users/[A-Za-z]|/home/[a-z]")


def _source_files():
    for p in [ROOT / "app.py", *ROOT.glob("*.bat"), *ROOT.glob("*.command"), *ROOT.glob("*.md"),
              *ROOT.glob("*.txt"), *(ROOT / "doe").rglob("*.py"), *(ROOT / "tools").rglob("*.py"),
              *(ROOT / "tests").rglob("*.py")]:
        if "__pycache__" not in p.parts:
            yield p


def test_no_absolute_paths_in_sources():
    bad = [str(p.relative_to(ROOT)) for p in _source_files()
           if p.name != "test_portability.py" and ABS_PATH.search(p.read_text(encoding="utf-8", errors="ignore"))]
    assert not bad, bad


def test_package_has_no_venv_and_no_absolute_paths():
    _require_packager()
    from tools import build_package
    out = Path(tempfile.mkdtemp())
    scratch = ROOT / "tests" / "_tmp_prefs" / "DoEStudio" / "prefs.json"
    created = not scratch.exists()
    if created:
        scratch.parent.mkdir(parents=True, exist_ok=True)
        scratch.write_text("{}\n", encoding="utf-8")
    try:
        z = zipfile.ZipFile(build_package.main(out))
    finally:
        if created:
            scratch.unlink(missing_ok=True)
            for folder in (scratch.parent, scratch.parent.parent):
                try:
                    folder.rmdir()
                except OSError:
                    break
    names = z.namelist()
    assert all(n.startswith("DoE Studio/") for n in names)
    assert not any(".venv" in n or "pyvenv.cfg" in n or "site-packages" in n or n.endswith(".pyc") for n in names)
    for need in ("app.py", "requirements.txt", "constraints.txt", "requirements-dev.txt", "tools/check_env.py",
                 "Start_DoE.bat", "Start_DoE.command", "tests/test_audit.py", "tests/test_core.py",
                 "README.md", "LICENSE", "CITATION.cff", "README Windows.md", "README MacOS.md",
                 "examples/README.md", "examples/synthetic_factorial.csv"):
        assert f"DoE Studio/{need}" in names, need
    assert "DoE Studio/docs/AUDIT_AND_PLAN.md" not in names
    for doc in ("README.md", "README Windows.md", "README MacOS.md", "examples/README.md"):
        text = z.read(f"DoE Studio/{doc}").decode("utf-8")
        assert "Idioma / Language" not in text, doc
        assert "## Português" not in text, doc
    assert not any(n.removeprefix("DoE Studio/") == "tests/_tmp_prefs"
                   or n.removeprefix("DoE Studio/").startswith("tests/_tmp_prefs/") for n in names)
    for opener in ("Open_Doestudio.bat", "Open_Doestudio.ps1", "Open_Doestudio.command",
                   "Associate_Doestudio.bat", "Associate_Doestudio.command", "Unregister_Doestudio.bat"):
        assert f"DoE Studio/{opener}" in names, opener
    for old in ("Iniciar_DoE.bat", "Iniciar_DoE.command", "Abrir_Doestudio.bat", "Abrir_Doestudio.ps1",
                "Abrir_Doestudio.command", "Associar_Extensao_Doestudio.bat",
                "Associar_Extensao_Doestudio.command", "Desassociar_Extensao_Doestudio.bat",
                "Gerar_Pacote.bat", "tools/gerar_pacote.py"):
        assert f"DoE Studio/{old}" not in names, old
    for dev_only in ("tools/build_package.py", "Build_Package.bat"):
        assert f"DoE Studio/{dev_only}" not in names, dev_only
    info = z.getinfo("DoE Studio/Start_DoE.command")
    assert (info.external_attr >> 16) & 0o111 and b"\r" not in z.read(info)
    for n in names:
        if n.endswith((".py", ".bat", ".command", ".md", ".txt")) and not n.endswith("test_portability.py"):
            assert not ABS_PATH.search(z.read(n).decode("utf-8", errors="ignore")), n


def _require_slow_windows():
    if os.environ.get("DOE_SLOW") != "1":
        pytest.skip("slow test, downloads ~150 MB (set DOE_SLOW=1 to run)")
    if not WIN:
        pytest.skip("needs the Windows launcher (not on Windows)")


def _clean_dir() -> Path:
    _require_slow_windows()
    if "dir" not in _CLEAN:
        pytest.skip("needs the clean install of test_clean_install_from_package")
    return _CLEAN["dir"]


def _dry_run(d: Path) -> subprocess.CompletedProcess:
    env = {**_clean_env(), "DOE_DRY_RUN": "1"}
    return subprocess.run(["cmd", "/c", str(d / "Start_DoE.bat")], cwd=d, env=env, capture_output=True,
                          text=True, timeout=1800, stdin=subprocess.DEVNULL)


def _vpy(d: Path) -> Path:
    return d / ".venv" / "Scripts" / "python.exe"


def test_clean_install_from_package():
    """Unzip the package, let the launcher create the environment, check it is ready."""
    _require_slow_windows()
    _require_packager()
    from tools import build_package
    tmp = Path(tempfile.mkdtemp(prefix="doe clean "))
    with zipfile.ZipFile(build_package.main(tmp)) as z:
        z.extractall(tmp)
    d = tmp / "DoE Studio"
    assert _launcher_state(d) == "ENV_MISSING"
    r = _dry_run(d)
    assert r.stdout.strip().splitlines()[-1] == "READY", r.stdout[-2000:] + r.stderr[-2000:]
    assert _launcher_state(d) == "ENV_OK"
    r = subprocess.run([str(_vpy(d)), "-c", "import app"], cwd=d, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    r = subprocess.run([str(_vpy(d)), "tests/test_core.py"], cwd=d, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0 and r.stdout.count("ok ") >= 17, r.stdout[-2000:] + r.stderr[-2000:]
    _CLEAN["dir"] = d
    print(f"     clean install OK in {d}")


def test_launcher_repairs_environment_with_missing_package():
    d = _clean_dir()
    r = subprocess.run([str(_vpy(d)), "-m", "pip", "uninstall", "-y", "openpyxl"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert _launcher_state(d) == "ENV_INCOMPLETE"
    r = _dry_run(d)
    assert r.stdout.strip().splitlines()[-1] == "READY", r.stdout[-2000:] + r.stderr[-2000:]
    assert "Setting up the DoE Studio environment" not in r.stdout  # repaired in place, not rebuilt
    assert _launcher_state(d) == "ENV_OK"


def test_launcher_rebuilds_environment_with_corrupted_package():
    d = _clean_dir()
    init = d / ".venv" / "Lib" / "site-packages" / "plotly" / "__init__.py"
    init.write_text("raise ImportError('pacote corrompido')\n", encoding="utf-8")
    assert _launcher_state(d) == "ENV_INCOMPLETE"  # same version on record, but it no longer imports
    r = _dry_run(d)
    assert r.stdout.strip().splitlines()[-1] == "READY", r.stdout[-2000:] + r.stderr[-2000:]
    assert "Setting up the DoE Studio environment" in r.stdout  # pip alone cannot fix it, so the launcher rebuilds .venv
    assert "corrompido" not in init.read_text(encoding="utf-8")
    assert _launcher_state(d) == "ENV_OK"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_launcher_opens_the_app():
    """Runs the launcher for real (no dry run) and waits for the Streamlit server to answer over HTTP."""
    d = _clean_dir()
    port = _free_port()
    env = {**_clean_env(), "STREAMLIT_SERVER_HEADLESS": "true", "STREAMLIT_SERVER_PORT": str(port)}
    log = d / "launcher.log"
    with open(log, "w", encoding="utf-8", errors="replace") as out:
        p = subprocess.Popen(["cmd", "/c", str(d / "Start_DoE.bat")], cwd=d, env=env, stdin=subprocess.DEVNULL,
                             stdout=out, stderr=subprocess.STDOUT)
    try:
        health, deadline = None, time.time() + 300
        while time.time() < deadline and p.poll() is None:
            try:
                health = urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=5).read()
                break
            except OSError:
                time.sleep(1)
        assert health == b"ok", log.read_text(encoding="utf-8", errors="replace")[-2000:]
        page = urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10)
        assert page.status == 200 and b"<noscript>" in page.read()
    finally:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    print(f"     app answered on port {port}")


if __name__ == "__main__":
    counts = {"ok": 0, "FAIL": 0, "SKIP": 0, "N/A": 0}
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            t0 = time.time()
            try:
                fn()
                status, detail = "ok", ""
            except pytest.skip.Exception as exc:
                status, detail = "SKIP", f": {exc}"
            except NotApplicable as exc:
                status, detail = "N/A", f": {exc}"
            except Exception as exc:  # noqa: BLE001
                status, detail = "FAIL", f": {type(exc).__name__}: {exc}"
            counts[status] += 1
            print(f"{status:<4} {name} ({time.time() - t0:.1f} s){detail}")
    for s in SKIPPED:
        print(f"SKIP (part of a test that otherwise ran): {s}")
    print("SUMMARY " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    sys.exit(1 if counts["FAIL"] else 0)
