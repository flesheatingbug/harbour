.pragma library
.import "Icons.js" as Ic
// Buttons that can be placed on the top bar, left or right of the address bar (Settings › Toolbar).
var all = [
    { id: "back",       label: "Back",                   glyph: Ic.back },
    { id: "forward",    label: "Forward",                glyph: Ic.fwd },
    { id: "up",         label: "Up one folder",          glyph: Ic.up },
    { id: "view",       label: "Grid / list view",       glyph: Ic.grid },
    { id: "filter",     label: "Sort, filter & view menu", glyph: Ic.filter },
    { id: "sort",       label: "Sort by",                glyph: Ic.sort },
    { id: "hidden",     label: "Show hidden files",      glyph: Ic.hiddenEye },
    { id: "details",    label: "Details pane",           glyph: Ic.info },
    { id: "newFolder",  label: "New folder",             glyph: Ic.newFolder },
    { id: "newFile",    label: "New text file",          glyph: Ic.newFile },
    { id: "paste",      label: "Paste",                  glyph: Ic.paste },
    { id: "selectAll",  label: "Select all",             glyph: Ic.selectAll },
    { id: "refresh",    label: "Refresh",                glyph: Ic.refresh },
    { id: "terminal",   label: "Open terminal here",     glyph: Ic.terminal },
    { id: "home",       label: "Go home",                glyph: Ic.home },
    { id: "trash",      label: "Open Trash",             glyph: Ic.trash },
    { id: "zoomIn",     label: "Bigger icons",           glyph: Ic.zoomIn },
    { id: "zoomOut",    label: "Smaller icons",          glyph: Ic.zoomOut },
    { id: "settings",   label: "Settings",               glyph: Ic.gear }
]
function find(id) {
    for (var i = 0; i < all.length; i++) if (all[i].id === id) return all[i]
    return null
}
