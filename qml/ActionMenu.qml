import QtQuick
import QtQuick.Controls
import "Icons.js" as Ic

// A menu of right-click actions with a submenu per app, made from fm.actionTree(): the entries come
// before any items declared in the menu itself. With pinning on, an entry switches "in the main menu".
// A menu is filled when the one it opens from appears, so a right-click doesn't wait for all of them,
// and the arrow keys find the first entry (Qt picks it before a submenu's own aboutToShow).
GMenu {
    id: menu
    property var nodes: []
    property var paths: []
    property bool pinning: false
    property int made: 0              // how many entries at the top came from nodes
    property bool stale: false
    onNodesChanged: stale = true
    onAboutToShow: {
        fill()
        for (var i = 0; i < count; i++) if (menuAt(i) && menuAt(i).fill) menuAt(i).fill()
    }

    function fill() {
        if (!stale) return
        stale = false
        for (; made > 0; made--) {
            if (menuAt(0)) removeMenu(menuAt(0)); else removeItem(itemAt(0))
        }
        for (var i = 0; i < nodes.length; i++) {
            var n = nodes[i]
            if (n.items !== undefined) {
                var sub = Qt.createComponent("ActionMenu.qml").createObject(menu, {
                    title: n.name, themeIcon: n.icon || "", paths: Qt.binding(() => menu.paths), pinning: pinning, nodes: n.items })
                insertMenu(i, sub)
            } else {
                insertItem(i, entry.createObject(contentItem, { action_: n, pinning: pinning }))
            }
            made++
        }
    }
    // names of everything in the menu, submenus as [name, [...]] (for the self-test)
    function shapeOf(m) {
        var out = []
        for (var i = 0; i < m.count; i++) {
            var sub = m.menuAt(i)
            if (sub && sub.fill) sub.fill()
            if (sub) out.push([sub.title, shapeOf(sub)])
            else if (m.itemAt(i).text !== undefined) out.push(m.itemAt(i).text)
        }
        return out
    }
    function shape() { fill(); return JSON.stringify(shapeOf(menu)) }

    property Component entry: Component {
        GMenuItem {
            property var action_: ({})
            property bool pinning: false
            text: action_.name || ""
            glyph: action_.custom && !pinning ? Ic.terminal : ""
            themeIcon: action_.custom || pinning ? "" : (action_.icon || "")
            checkable: pinning
            checked: pinning && action_.pinned === true
            onTriggered: pinning ? fm.setActionPinned(action_.id, !action_.pinned) : fm.runContextAction(action_.id, menu.paths)
        }
    }
}
