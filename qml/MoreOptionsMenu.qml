import QtQuick
import "Icons.js" as Ic

// "More Options": right-click actions added by installed apps (a submenu for each app) and your own,
// like Windows 11's "Show more options". Any of them can be moved into the main menu.
ActionMenu {
    id: more
    property var actions: []          // from fm.contextActions(paths)
    signal editRequested()
    title: "More Options"
    glyph: Ic.more

    readonly property var rest: actions.filter(a => !a.pinned)
    nodes: fm.actionTree(rest)

    GMenuItem {
        enabled: false
        visible: more.rest.length === 0
        text: more.actions.length === 0 ? "No app actions for this" : "All of them are in the main menu"
    }
    GSep {}
    ActionMenu {
        title: "Show in Main Menu"
        glyph: Ic.pin
        enabled: more.actions.length > 0
        pinning: true
        nodes: fm.actionTree(more.actions)
    }
    GMenuItem { glyph: Ic.plus; text: "Create Your Own…"; onTriggered: more.editRequested() }
}
