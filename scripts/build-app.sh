#!/usr/bin/env bash
# Build Stanley.app (and, on macOS, Stanley.dmg) into dist/.
#   scripts/build-app.sh            dist/Stanley.app
#   scripts/build-app.sh --dmg      also dist/Stanley-<version>.dmg (needs macOS hdiutil)
#   scripts/build-app.sh --install  build and copy the app to ~/Applications
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(cat "$DIR/VERSION")"
OUT="$DIR/dist"; APP="$OUT/Stanley.app"
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/stanley"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Stanley</string>
  <key>CFBundleDisplayName</key><string>Stanley</string>
  <key>CFBundleIdentifier</key><string>io.github.anthony-zou.stanley</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>Stanley</string>
  <key>CFBundleIconFile</key><string>Stanley</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>LSArchitecturePriority</key><array><string>arm64</string></array>
</dict></plist>
PLIST
cp "$DIR/scripts/app/launcher" "$APP/Contents/MacOS/Stanley"; chmod +x "$APP/Contents/MacOS/Stanley"
cp "$DIR/assets/Stanley.icns" "$APP/Contents/Resources/Stanley.icns"
# the code only: models, venvs, recordings and build output are fetched or made on the user's Mac
if git -C "$DIR" rev-parse >/dev/null 2>&1; then
  git -C "$DIR" ls-files -z | (cd "$DIR" && xargs -0 tar cf -) | tar xf - -C "$APP/Contents/Resources/stanley"
else
  rsync -a --exclude .git --exclude dist --exclude .models --exclude '.venv*' --exclude .state \
        --exclude recordings --exclude 'avatar/models/*.vrm' "$DIR/" "$APP/Contents/Resources/stanley/"
fi
echo "built $APP"

if [ "${1:-}" = "--install" ]; then
  mkdir -p "$HOME/Applications"; rm -rf "$HOME/Applications/Stanley.app"
  cp -R "$APP" "$HOME/Applications/" && echo "installed ~/Applications/Stanley.app"
fi
if [ "${1:-}" = "--dmg" ]; then
  command -v hdiutil >/dev/null || { echo "--dmg needs macOS"; exit 1; }
  STAGE="$OUT/dmg"; rm -rf "$STAGE"; mkdir -p "$STAGE"
  cp -R "$APP" "$STAGE/"; ln -s /Applications "$STAGE/Applications"
  DMG="$OUT/Stanley-$VERSION.dmg"; rm -f "$DMG"
  hdiutil create -volname "Stanley $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null
  rm -rf "$STAGE"; echo "built $DMG"
fi
