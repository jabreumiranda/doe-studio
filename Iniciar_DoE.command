#!/bin/bash
# DoE Studio - macOS launcher (double-click in Finder).
# Diagnostics: DOE_CHECK_ONLY=1 only reports the environment state; DOE_DRY_RUN=1 prepares it without opening the
# app; DOE_VENV changes the environment folder (default .venv-mac).
cd "$(dirname "$0")" || exit 1
VENV="${DOE_VENV:-.venv-mac}"
VPY="$VENV/bin/python"

env_status() {
    # A broken symlink fails -e but passes -L; it is then caught by the execution test below.
    if [ ! -e "$VPY" ] && [ ! -L "$VPY" ]; then echo MISSING; return; fi
    if ! "$VPY" -c 'import sys' >/dev/null 2>&1; then echo BROKEN; return; fi
    "$VPY" tools/check_env.py >/dev/null 2>&1
    case $? in
        0) echo OK ;;
        3) echo INCOMPLETE ;;
        *) echo BROKEN ;;
    esac
}

find_python() {
    for cand in python3.14 python3.13 python3.12 python3; do
        if command -v "$cand" >/dev/null 2>&1 &&
           "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' 2>/dev/null; then
            echo "$cand"
            return 0
        fi
    done
    return 1
}

stop() {
    echo "$1"
    echo "$2"
    read -r -p "Pressione Enter para sair / Press Enter to exit..."
    exit 1
}

STATUS=$(env_status)
if [ "$DOE_CHECK_ONLY" = "1" ]; then
    echo "ENV_$STATUS"
    exit 0
fi

if [ "$STATUS" = "INCOMPLETE" ]; then
    echo "Instalando dependencias / installing dependencies..."
    "$VPY" -m pip install --disable-pip-version-check -r requirements.txt -c constraints.txt
    STATUS=$(env_status)
fi

if [ "$STATUS" != "OK" ]; then
    PY=$(find_python) || stop "Python 3.12 ou mais recente nao encontrado / Python 3.12 or newer not found." \
                              "Instale em / Install from: https://www.python.org/downloads/macos/"
    echo "Preparando o ambiente do DoE Studio, aguarde alguns minutos..."
    echo "Setting up the DoE Studio environment, please wait a few minutes..."
    rm -rf "$VENV"
    "$PY" -m venv "$VENV" &&
        "$VPY" -m pip install --disable-pip-version-check -r requirements.txt -c constraints.txt
    STATUS=$(env_status)
    if [ "$STATUS" != "OK" ]; then
        rm -rf "$VENV"
        stop "Falha na instalacao. Verifique a internet e tente de novo." \
             "Installation failed. Check the internet connection and try again."
    fi
fi

if [ "$DOE_DRY_RUN" = "1" ]; then
    echo READY
    exit 0
fi
# Arguments after -- are forwarded to app.py (e.g. a .doestudio path).
exec "$VPY" -m streamlit run app.py --browser.gatherUsageStats false -- "$@"
