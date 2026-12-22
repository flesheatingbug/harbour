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

// Commands you can give your own keyboard shortcut (Settings › Shortcuts).
var commands = [
    { id: "mergePdf",    label: "Merge selected into one PDF" },
    { id: "compressZip", label: "Compress selected to .zip" },
    { id: "compress7z",  label: "Compress selected to .7z" },
    { id: "extractHere", label: "Extract selected archives here" },
    { id: "copyPath",    label: "Copy path" },
    { id: "rename",      label: "Rename" },
    { id: "properties",  label: "Properties" },
    { id: "star",        label: "Star / unstar" },
    { id: "newFolder",   label: "New folder" },
    { id: "newFile",     label: "New text file" },
    { id: "newTab",      label: "New tab" },
    { id: "newWindow",   label: "New window" },
    { id: "terminal",    label: "Open terminal here" },
    { id: "hidden",      label: "Show hidden files" },
    { id: "details",     label: "Details pane" },
    { id: "refresh",     label: "Refresh" },
    { id: "home",        label: "Go home" },
    { id: "trash",       label: "Open Trash" },
    { id: "settings",    label: "Settings" }
]
// Keys Harbour already uses; giving one of these to a command would make both stop working.
var builtin = ["Ctrl+,", "F1", "Ctrl+/", "Home", "End", "Shift+Home", "Shift+End", "Ctrl+Shift+C", "Ctrl+A", "Ctrl+C",
    "Ctrl+X", "Ctrl+V", "Ctrl+Z", "Delete", "Shift+Delete", "F2", "Return", "Enter", "Escape", "Ctrl+Shift+N", "Ctrl+D",
    "Alt+Return", "F11", "F4", "Ctrl+1", "Ctrl+2", "Ctrl+3", "Ctrl+=", "Ctrl++", "Ctrl+-", "Ctrl+W", "Ctrl+T",
    "Ctrl+Shift+T", "Ctrl+Tab", "Ctrl+PgDown", "Ctrl+Shift+Tab", "Ctrl+PgUp", "Ctrl+Shift+PgDown", "Ctrl+Shift+PgUp",
    "Alt+1", "Alt+2", "Alt+3", "Alt+4", "Alt+5", "Alt+6", "Alt+7", "Alt+8", "Alt+9", "Left", "Right", "Up", "Down",
    "Shift+Left", "Shift+Right", "Shift+Up", "Shift+Down", "Alt+Left", "Alt+Right", "Alt+Up", "Alt+Home", "Backspace",
    "Ctrl+L", "F6", "Ctrl+F", "F5", "Ctrl+R", "Ctrl+H", "Del", "Shift+Del", "Esc", "Alt+."]
function commandLabel(id) {
    for (var i = 0; i < commands.length; i++) if (commands[i].id === id) return commands[i].label
    return id
}
// "Ctrl+Shift+Z" from a key event, or "" for a lone modifier key
function sequenceFor(ev) {
    var k = ev.key, name = ""
    if (k === 0x01000020 || k === 0x01000021 || k === 0x01000022 || k === 0x01000023 || k === 0x01000024 || k === 0x01000025 || k === 0x01001103) return ""
    var named = { 0x01000000: "Esc", 0x01000001: "Tab", 0x01000003: "Backspace", 0x01000004: "Return", 0x01000005: "Enter",
        0x01000006: "Ins", 0x01000007: "Del", 0x01000010: "Home", 0x01000011: "End", 0x01000012: "Left", 0x01000013: "Up",
        0x01000014: "Right", 0x01000015: "Down", 0x01000016: "PgUp", 0x01000017: "PgDown", 0x20: "Space" }
    if (named[k] !== undefined) name = named[k]
    else if (k >= 0x01000030 && k <= 0x01000052) name = "F" + (k - 0x01000030 + 1)
    else if (k > 0x20 && k < 0x7f) name = String.fromCharCode(k).toUpperCase()
    else return ""
    var mods = ""
    if (ev.modifiers & 0x04000000) mods += "Ctrl+"
    if (ev.modifiers & 0x08000000) mods += "Alt+"
    if (ev.modifiers & 0x10000000) mods += "Meta+"
    if (ev.modifiers & 0x02000000) mods += "Shift+"
    return mods + name
}
