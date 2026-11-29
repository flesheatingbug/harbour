#!/usr/bin/env bash
# Harbour installer (per-user, no root needed except for the pyside6 package)
#   ./install.sh            install
#   ./install.sh --default  install and make it the default file manager
#   ./install.sh --uninstall
set -e
APP=harbour
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/$APP"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

if [ "$1" = "--uninstall" ]; then
    rm -rf "$DEST" "$BIN/$APP" "$APPS/$APP.desktop" "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps/$APP.svg"
    echo "Harbour removed (settings kept in ~/.config/$APP)."
    exit 0
fi

if ! python3 -c "import PySide6" 2>/dev/null; then
    echo "PySide6 is missing. On CachyOS/Arch:  sudo pacman -S pyside6"
    exit 1
fi

# remove the old "Glass Files" install if present (settings are migrated on first start)
if [ -d "${XDG_DATA_HOME:-$HOME/.local/share}/glassfiles" ]; then
    WAS_DEFAULT=$(xdg-mime query default inode/directory 2>/dev/null || true)
    rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/glassfiles" "$BIN/glassfiles" "$APPS/glassfiles.desktop"
    echo "Removed old Glass Files install."
    [ "$WAS_DEFAULT" = "glassfiles.desktop" ] && set -- --default
fi

mkdir -p "$DEST/qml" "$BIN" "$APPS"
install -m 755 "$SRC/harbour.py" "$DEST/harbour.py"
install -m 644 "$SRC"/qml/*.qml "$SRC"/qml/*.js "$DEST/qml/"
install -m 644 "$SRC/harbour.svg" "$DEST/harbour.svg"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
mkdir -p "$ICONS" && install -m 644 "$SRC/harbour.svg" "$ICONS/harbour.svg"
gtk-update-icon-cache -q "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" 2>/dev/null || true
# make Plasma show the new icon straight away
rm -f "${XDG_CACHE_HOME:-$HOME/.cache}/icon-cache.kcache"
touch "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
(command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 &) || true

cat > "$BIN/$APP" <<EOF
#!/usr/bin/env bash
exec python3 "$DEST/harbour.py" "\$@"
EOF
chmod 755 "$BIN/$APP"

sed "s|^Exec=.*|Exec=$BIN/$APP %U|" "$SRC/$APP.desktop" > "$APPS/$APP.desktop"
update-desktop-database "$APPS" 2>/dev/null || true

if [ "$1" = "--default" ]; then
    xdg-mime default "$APP.desktop" inode/directory
    echo "Set as default file manager."
fi

echo "Installed. Launch “Harbour” from the menu or run: $APP"
