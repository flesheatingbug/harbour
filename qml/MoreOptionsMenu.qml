import QtQuick
import "Icons.js" as Ic

// "More Options": right-click actions added by installed apps and your own, like Windows 11's
// "Show more options". Any of them can be moved into the main menu.
GMenu {
    id: more
    property var actions: []          // from fm.contextActions(paths)
    property var paths: []
    signal editRequested()
    title: "More Options"
    glyph: Ic.more

    readonly property var rest: actions.filter(a => !a.pinned)

    Instantiator {
        model: more.rest
        delegate: GMenuItem {
            required property var modelData
            text: modelData.name
            glyph: modelData.custom ? Ic.terminal : ""
            themeIcon: modelData.custom ? "" : (modelData.icon || "")
            onTriggered: fm.runContextAction(modelData.id, more.paths)
        }
        onObjectAdded: (index, object) => more.insertItem(index, object)
        onObjectRemoved: (index, object) => more.removeItem(object)
    }
    GMenuItem {
        enabled: false
        visible: more.rest.length === 0
        text: more.actions.length === 0 ? "No app actions for this" : "All of them are in the main menu"
    }
    GSep {}
    GMenu {
        id: pinSub
        title: "Show in Main Menu"
        glyph: Ic.pin
        enabled: more.actions.length > 0
        Instantiator {
            model: more.actions
            delegate: GMenuItem {
                required property var modelData
                text: modelData.name
                checkable: true
                checked: modelData.pinned === true
                onTriggered: fm.setActionPinned(modelData.id, !modelData.pinned)
            }
            onObjectAdded: (index, object) => pinSub.insertItem(index, object)
            onObjectRemoved: (index, object) => pinSub.removeItem(object)
        }
    }
    GMenuItem { glyph: Ic.plus; text: "Create Your Own…"; onTriggered: more.editRequested() }
}
