#!/bin/bash
# Opens a .doestudio file in DoE Studio (macOS). For Finder double-click, use
# Associar_Extensao_Doestudio.command once, or “Open With” → this script → Always.
cd "$(dirname "$0")" || exit 1
if [ -z "$1" ]; then
    echo "Usage: ./Abrir_Doestudio.command /path/to/file.doestudio"
    echo "To associate the extension in Finder, run ./Associar_Extensao_Doestudio.command once."
    read -r -p "Press Enter to exit..."
    exit 1
fi
if [ ! -f "$1" ]; then
    echo "File not found: $1"
    read -r -p "Press Enter to exit..."
    exit 1
fi
exec ./Iniciar_DoE.command "$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
