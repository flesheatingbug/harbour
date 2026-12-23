import QtQuick
import QtQuick.Controls
import "Icons.js" as Ic

// A menu of right-click actions with a submenu per app, made from fm.actionMenus(): the entries come
// before any items declared in the menu itself. With pinning on, an entry switches "in the main menu".
// A menu is filled when the one it opens from appears, so a right-click doesn't wait for all of them,
// and the arrow keys find the first entry (Qt picks it before a submenu's own aboutToShow).
GMenu {
    id: menu
    property var nodes: []
    property var paths: []
    property bool pinning: false
    property string wholeId: ""       // with pinning: this submenu's own id, to switch all of it at once
    property bool wholeOn: false
    property bool pinnedMenu: false   // an app's submenu that is in the main menu
    // as wide as its longest name needs, within reason
    property real textWidth: 0
    width: Math.max(250, Math.min(560, textWidth + 84))
    property FontMetrics metrics: FontMetrics { font.pixelSize: 14 }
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
        textWidth = nodes.reduce((w, n) => Math.max(w, metrics.advanceWidth(n.name)), 0)
        if (wholeId !== "") {
            insertItem(0, entry.createObject(contentItem, { pinning: true, action_: {
                id: wholeId, name: "The Whole Menu", pinned: wholeOn } }))
            insertItem(1, line.createObject(contentItem))
            made = 2
        }
        for (var i = 0; i < nodes.length; i++) {
            var n = nodes[i]
            if (n.items !== undefined) {
                var sub = Qt.createComponent("ActionMenu.qml").createObject(menu, {
                    title: n.name, themeIcon: n.icon || "", paths: Qt.binding(() => menu.paths), pinning: pinning, nodes: n.items,
                    wholeId: pinning && n.id ? n.id : "", wholeOn: n.pinned === true })
                insertMenu(made, sub)
            } else {
                insertItem(made, entry.createObject(contentItem, { action_: n, pinning: pinning, slim: nodes.length > 20 }))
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

    property Component line: Component { GSep {} }
    property Component entry: Component {
        GMenuItem {
            property var action_: ({})
            property bool pinning: false
            property bool slim: false      // closer together, so a long menu fits
            implicitHeight: slim ? 28 : 34
            text: action_.name || ""
            glyph: action_.custom && !pinning ? Ic.terminal : ""
            themeIcon: action_.custom || pinning ? "" : (action_.icon || "")
            checkable: pinning
            checked: pinning && action_.pinned === true
            onTriggered: pinning ? fm.setActionPinned(action_.id, !action_.pinned) : fm.runContextAction(action_.id, menu.paths)
        }
    }
}
