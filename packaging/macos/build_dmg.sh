#!/usr/bin/env bash
# Wrap dist/SplitSync.app in a drag-to-Applications disk image.
# Also writes the same app under the old names (Sidekick-…dmg holding Sidekick.app):
# launchers before 0.3.0-preview.14 download that name and copy "Sidekick.app" out of it.
set -euo pipefail
VERSION="$1"
ARCH="$(uname -m)"
codesign --force --deep --sign - dist/SplitSync.app   # ad-hoc signature; required to run on Apple silicon
make_dmg() {  # bundle-name volume-name output
  local stage; stage="$(mktemp -d)"
  cp -R dist/SplitSync.app "$stage/$1"
  ln -s /Applications "$stage/Applications"
  hdiutil create -volname "$2" -srcfolder "$stage" -ov -format UDZO "$3"
}
make_dmg SplitSync.app "SplitSync $VERSION" "dist/SplitSync-$VERSION-macos-$ARCH.dmg"
make_dmg Sidekick.app "SplitSync $VERSION" "dist/Sidekick-$VERSION-macos-$ARCH.dmg"
