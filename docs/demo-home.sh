#!/usr/bin/env bash
# Launch Harbour on a throw-away demo home folder for README screenshots.
# Nothing in your real home or settings is touched or shown.
#   ./docs/demo-home.sh          create /tmp/harbour-demo/alex and open Harbour there
#   ./docs/demo-home.sh --clean  delete the demo folder afterwards
set -e
DEMO_ROOT=/tmp/harbour-demo
DEMO="$DEMO_ROOT/alex"

if [ "$1" = "--clean" ]; then
    rm -rf "$DEMO_ROOT"
    echo "Demo folder removed."
    exit 0
fi

HERE="$(cd "$(dirname "$0")/.." && pwd)"
APP="$HERE/harbour.py"
[ -f "$APP" ] || APP="${XDG_DATA_HOME:-$HOME/.local/share}/harbour/harbour.py"

rm -rf "$DEMO_ROOT"
mkdir -p "$DEMO"/{Desktop,Documents,Downloads,Music,Pictures,Public,Templates,Videos,Projects,Games}
mkdir -p "$DEMO"/.config/harbour "$DEMO"/.local/share

# keep your look (fonts, colours, icon theme) but nothing else
[ -f "$HOME/.config/kdeglobals" ] && cp "$HOME/.config/kdeglobals" "$DEMO/.config/"

# sample pictures from the wallpapers that ship with Plasma
n=0
while IFS= read -r img; do
    ext="${img##*.}"
    case $n in
        0) cp "$img" "$DEMO/Holiday.$ext" ;;
        1) cp "$img" "$DEMO/Pictures/Mountains.$ext" ;;
        2) cp "$img" "$DEMO/Pictures/Lake.$ext" ;;
        3) cp "$img" "$DEMO/Pictures/Sunset.$ext" ;;
        4) cp "$img" "$DEMO/Desktop/Wallpaper.$ext" ;;
        *) break ;;
    esac
    n=$((n + 1))
done < <(find /usr/share/wallpapers \( -iname '*.jpg' -o -iname '*.png' \) -path '*images/*' 2>/dev/null | sort | awk -F/ '!seen[$5]++')

# sample documents
printf 'Shopping list\n- milk\n- bread\n' > "$DEMO/Notes.txt"
printf '%%PDF-1.4\n%% demo\n' > "$DEMO/Project Plan.pdf"
printf 'demo' > "$DEMO/Budget.xlsx"
printf 'demo' > "$DEMO/Documents/Report.docx"
printf 'demo' > "$DEMO/Documents/Invoice.pdf"
printf 'demo' > "$DEMO/Music/Track 01.mp3"
printf 'demo' > "$DEMO/Videos/Birthday.mp4"
printf 'demo' > "$DEMO/Downloads/setup.AppImage"
python3 - "$DEMO" <<'EOF'
import sys, zipfile, os
d = sys.argv[1]
with zipfile.ZipFile(os.path.join(d, "Backup.zip"), "w") as z:
    z.writestr("Backup/readme.txt", "demo backup")
EOF

# demo settings: a couple of pins and stars, no real drives that aren't mounted, no update check
cat > "$DEMO/.config/harbour/state.json" <<EOF
{
 "pinned": ["$DEMO/Projects", "$DEMO/Games"],
 "starred": ["$DEMO/Holiday.jpg", "$DEMO/Documents"],
 "tagged": {"$DEMO/Holiday.jpg": ["Personal"], "$DEMO/Project Plan.pdf": ["Work"]},
 "cfg": {"autoCheckUpdates": false, "sbUnmounted": false, "showDetails": true, "viewMode": "grid", "zoom": 72}
}
EOF

echo "Opening Harbour on $DEMO — take your screenshots (Spectacle: Meta+Print for the active window)."
HOME="$DEMO" XDG_CONFIG_HOME="$DEMO/.config" XDG_DATA_HOME="$DEMO/.local/share" \
XDG_CACHE_HOME="$DEMO/.cache" python3 "$APP" "$DEMO"
