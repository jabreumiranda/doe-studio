"""Register or unregister the .doestudio file association for the current Windows user.

Usage:
  python tools/associate_doestudio.py register
  python tools/associate_doestudio.py unregister
"""
from __future__ import annotations

import os
import shutil
import sys
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PS1 = ROOT / "Abrir_Doestudio.ps1"
EXT = ".doestudio"
PROGID = "DoEStudio.Project"
FILEEXTS = r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.doestudio"


def _powershell() -> Path:
    windir = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    p = windir / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return p if p.is_file() else Path(shutil.which("powershell") or "powershell.exe")


def _open_command() -> str:
    if not PS1.is_file():
        raise SystemExit(f"Missing opener: {PS1}")
    ps = _powershell()
    # Exact string Explorer expects: "powershell.exe" ... -File "script.ps1" "%1"
    return f'"{ps}" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "{PS1}" "%1"'


def _delete_tree(root: int, path: str) -> None:
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            while True:
                try:
                    sub = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(root, f"{path}\\{sub}")
        winreg.DeleteKey(root, path)
    except FileNotFoundError:
        pass
    except OSError:
        pass


def unregister() -> None:
    _delete_tree(winreg.HKEY_CURRENT_USER, FILEEXTS)
    _delete_tree(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{EXT}")
    _delete_tree(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROGID}")
    _delete_tree(winreg.HKEY_CURRENT_USER, r"Software\Classes\Applications\Abrir_Doestudio.ps1")
    _delete_tree(winreg.HKEY_CURRENT_USER, r"Software\Classes\Applications\Abrir_Doestudio.bat")


def register() -> str:
    unregister()
    cmd = _open_command()

    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{EXT}") as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, PROGID)
        winreg.SetValueEx(k, "Content Type", 0, winreg.REG_SZ, "application/x-doestudio")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{EXT}\OpenWithProgids") as k:
        winreg.SetValueEx(k, PROGID, 0, winreg.REG_NONE, b"")

    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROGID}") as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, "Projeto DoE Studio")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROGID}\DefaultIcon") as k:
        # Reuse powershell icon; a custom .ico can replace this later.
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, f"{_powershell()},0")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROGID}\shell") as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, "open")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROGID}\shell\open") as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, "Abrir com DoE Studio")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROGID}\shell\open\command") as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, cmd)

    # Appear in "Open with" for both .ps1 and .bat launchers.
    for app in ("Abrir_Doestudio.ps1", "Abrir_Doestudio.bat"):
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, rf"Software\Classes\Applications\{app}\shell\open\command"
        ) as k:
            winreg.SetValueEx(k, None, 0, winreg.REG_SZ, cmd)

    # Seed Explorer FileExts without a locked UserChoice (Chrome often leaves one).
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, FILEEXTS + r"\OpenWithProgids") as k:
        winreg.SetValueEx(k, PROGID, 0, winreg.REG_NONE, b"")

    return cmd


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in ("register", "unregister"):
        print(__doc__.strip())
        return 2
    if argv[1] == "unregister":
        unregister()
        print("Associacao .doestudio removida (usuario atual).")
        print(".doestudio association removed (current user).")
        return 0
    cmd = register()
    print("Associacao .doestudio registrada.")
    print(".doestudio association registered.")
    print()
    print("Comando / command:")
    print(" ", cmd)
    print()
    print("Agora tente o duplo clique no arquivo .doestudio.")
    print("Se ainda abrir no Chrome: botao direito - Abrir com - Escolher outro aplicativo")
    print("- Sempre usar este aplicativo - procurar Abrir_Doestudio.bat nesta pasta.")
    print(f"Log: {Path(os.environ.get('TEMP', '.')) / 'doe_studio_open.log'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
