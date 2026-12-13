#!/bin/bash
# Opens a .doestudio file in DoE Studio (macOS). For Finder double-click, use
# Associar_Extensao_Doestudio.command once, or “Open With” → this script → Always.
cd "$(dirname "$0")" || exit 1
if [ -z "$1" ]; then
    echo "Uso / Usage: ./Abrir_Doestudio.command /caminho/arquivo.doestudio"
    echo "Para associar no Finder, execute uma vez: ./Associar_Extensao_Doestudio.command"
    read -r -p "Pressione Enter para sair / Press Enter to exit..."
    exit 1
fi
if [ ! -f "$1" ]; then
    echo "Arquivo nao encontrado / File not found: $1"
    read -r -p "Pressione Enter para sair / Press Enter to exit..."
    exit 1
fi
exec ./Iniciar_DoE.command "$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
