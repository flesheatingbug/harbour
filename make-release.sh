#!/usr/bin/env bash
# Build a release zip and (optionally) publish it to GitHub so the in-app updater picks it up.
#   ./make-release.sh            -> dist/harbour-<version>.zip
#   ./make-release.sh --publish  -> also creates GitHub release v<version> with the zip (needs `gh`)
set -e
cd "$(dirname "$0")"
VERSION=$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' harbour.py)
[ -n "$VERSION" ] || { echo "Couldn't read APP_VERSION"; exit 1; }
mkdir -p dist
OUT="dist/harbour.zip"   # fixed name so releases/latest/download/harbour.zip always works
rm -f "$OUT"
TMP=$(mktemp -d)
mkdir "$TMP/harbour"
cp -r harbour.py harbour.svg qml docs install.sh harbour.desktop README.md make-release.sh "$TMP/harbour/"
find "$TMP/harbour" -name '__pycache__' -prune -exec rm -r {} +
(cd "$TMP" && zip -rq "$OLDPWD/$OUT" harbour)
rm -r "$TMP"
echo "Built $OUT"

if [ "$1" = "--publish" ]; then
    command -v gh >/dev/null || { echo "Install GitHub CLI: sudo pacman -S github-cli"; exit 1; }
    gh release create "v$VERSION" "$OUT" --title "Harbour $VERSION" --generate-notes
    echo "Published v$VERSION — running copies will offer the update."
fi
