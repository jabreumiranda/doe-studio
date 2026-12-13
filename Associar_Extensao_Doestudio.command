#!/bin/bash
# Registers a per-user Launch Services handler for .doestudio via a tiny .app wrapper.
cd "$(dirname "$0")" || exit 1
ROOT="$(pwd)"
APP="$ROOT/DoE Studio Project.app"
OPENER="$ROOT/Abrir_Doestudio.command"
chmod +x "$OPENER" "$ROOT/Iniciar_DoE.command" 2>/dev/null

mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>DoE Studio Project</string>
  <key>CFBundleDisplayName</key><string>DoE Studio Project</string>
  <key>CFBundleIdentifier</key><string>local.doestudio.project</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>open-doestudio</string>
  <key>CFBundleDocumentTypes</key>
  <array>
    <dict>
      <key>CFBundleTypeName</key><string>DoE Studio Project</string>
      <key>CFBundleTypeRole</key><string>Editor</string>
      <key>LSHandlerRank</key><string>Owner</string>
      <key>CFBundleTypeExtensions</key>
      <array><string>doestudio</string></array>
    </dict>
  </array>
</dict>
</plist>
PLIST

cat > "$APP/Contents/MacOS/open-doestudio" <<EOF
#!/bin/bash
ROOT="$ROOT"
exec "\$ROOT/Abrir_Doestudio.command" "\$@"
EOF
chmod +x "$APP/Contents/MacOS/open-doestudio"

# Refresh Launch Services so Finder sees the document type.
if [ -x /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister ]; then
    /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP"
fi

echo
echo "Criado: $APP"
echo "Created: $APP"
echo
echo "No Finder: clique com o botao direito em um .doestudio → Obter Informacoes"
echo "→ Abrir com → DoE Studio Project → Alterar tudo…"
echo
echo "In Finder: right-click a .doestudio → Get Info → Open with"
echo "→ DoE Studio Project → Change All…"
echo
read -r -p "Pressione Enter para sair / Press Enter to exit..."
exit 0
