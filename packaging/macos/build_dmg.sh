#!/usr/bin/env bash
# Wrap dist/Sidekick.app in a drag-to-Applications disk image.
set -euo pipefail
VERSION="$1"
ARCH="$(uname -m)"
codesign --force --deep --sign - dist/Sidekick.app   # ad-hoc signature; required to run on Apple silicon
STAGE="$(mktemp -d)"
cp -R dist/Sidekick.app "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "Sidekick $VERSION" -srcfolder "$STAGE" -ov -format UDZO \
  "dist/Sidekick-$VERSION-macos-$ARCH.dmg"
