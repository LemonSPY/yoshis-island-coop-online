#!/usr/bin/env bash
# Turn dist/SplitSync (PyInstaller onedir) into a double-clickable AppImage plus a tarball.
set -euo pipefail
VERSION="$1"
ARCH="$(uname -m)"
APPDIR=build/Sidekick.AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/sidekick"
cp -a dist/SplitSync/. "$APPDIR/usr/lib/sidekick/"
cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/sidekick/SplitSync" "$@"
RUN
chmod +x "$APPDIR/AppRun"
cat > "$APPDIR/sidekick.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=SplitSync
Comment=Co-op launcher for native two-player game ports
Exec=SplitSync
Icon=sidekick
Categories=Game;
Terminal=false
DESKTOP
cp sidekick/art/icon.png "$APPDIR/sidekick.png"
cp sidekick/art/icon.png "$APPDIR/.DirIcon"
TOOL=build/appimagetool
if [ ! -x "$TOOL" ]; then
  wget -q -O "$TOOL" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$ARCH.AppImage"
  chmod +x "$TOOL"
fi
APPIMAGE_EXTRACT_AND_RUN=1 ARCH="$ARCH" "$TOOL" --no-appstream "$APPDIR" "dist/SplitSync-$VERSION-linux-$ARCH.AppImage"
# Launchers before 0.3.0-preview.14 download the old name.
cp "dist/SplitSync-$VERSION-linux-$ARCH.AppImage" "dist/Sidekick-$VERSION-linux-$ARCH.AppImage"
tar -C dist -czf "dist/SplitSync-$VERSION-linux-$ARCH.tar.gz" SplitSync
