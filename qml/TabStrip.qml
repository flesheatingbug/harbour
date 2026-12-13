import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Icons.js" as Ic

// The tab bar above the top bar, like a web browser: click a tab to switch, middle-click or × to close,
// drag to reorder, + (or Ctrl+T) for a new tab. With the custom title bar it also holds the window buttons
// and is where the window is dragged from.
Item {
    id: strip
    required property var w                 // the main window
    readonly property var t: fm.theme
    readonly property int count: fm.tabs.length
    readonly property real tabW: count > 0 ? Math.max(96, Math.min(240, (tabsArea.width - addBtn.width - 8) / count - 2)) : 240
    property int dragFrom: -1
    property int dragTo: -1
    property int menuIndex: -1
    property int dropTo: -1                 // where a tab from another window would land
    readonly property string tabMime: "application/x-harbour-tab"

    function indexAt(x) {
        return Math.max(0, Math.min(strip.count, Math.round(x / (strip.tabW + tabRow.spacing))))
    }

    // ---- dragging a tab out of the bar, like a browser: drop it on another Harbour window's tab
    // bar to move it there, or anywhere else to open it in a new window
    Item {
        id: tearProxy
        property int index: -1
        width: 1; height: 1
        Drag.dragType: Drag.Automatic
        Drag.supportedActions: Qt.MoveAction | Qt.CopyAction
        Drag.mimeData: ({ "application/x-harbour-tab": tearProxy.index >= 0 ? fm.tabPath(tearProxy.index) : "" })
        Drag.hotSpot.x: 40
        Drag.hotSpot.y: 18
        Drag.onDragFinished: (action) => {
            // go by which Harbour tab bar took it, not by the action the desktop reports
            // (on KDE/Wayland a drop outside every window doesn't always come back as "ignored")
            var who = fm.takeTabDrop()
            fm.dragLog("tab drag finished, action " + action + ", taken by " + (who || "nobody"))
            var i = tearProxy.index
            tearProxy.index = -1
            if (i < 0 || i >= strip.count || who === "self") return    // back on this bar: already moved
            if (strip.count < 2) {                                      // a window's only tab: it stays here too
                if (who === "") fm.openInNewWindow(fm.tabPath(i))
                return
            }
            if (who === "other") fm.closeTab(i)                         // another window took it
            else {                                                      // dropped outside any tab bar
                var p = fm.cursorPos()
                fm.tearOffTab(i, p.x, p.y)
            }
        }
    }
    function startTearOff(tabItem, i) {
        fm.dragLog("tab " + i + " pulled out of the bar")
        fm.takeTabDrop()
        strip.dragFrom = -1; strip.dragTo = -1
        tearProxy.index = i
        var ok = tabItem.grabToImage(function (res) {
            tearProxy.Drag.imageSource = res.url
            tearProxy.Drag.active = true
        })
        if (!ok) tearProxy.Drag.active = true
    }

    DropArea {
        anchors.fill: parent
        keys: [strip.tabMime]
        onPositionChanged: (d) => strip.dropTo = strip.indexAt(mapToItem(tabRow, d.x, 0).x)
        onExited: strip.dropTo = -1
        onDropped: (drop) => {
            var at = strip.indexAt(mapToItem(tabRow, drop.x, 0).x)
            strip.dropTo = -1
            if (drop.source === tearProxy) {                           // back onto our own bar: reorder
                var from = tearProxy.index
                if (from >= 0) fm.moveTab(from, Math.min(at > from ? at - 1 : at, strip.count - 1))
                fm.noteTabDrop("self")
                drop.accept(Qt.CopyAction)
                return
            }
            fm.noteTabDrop("other")
            fm.acceptTab(drop.getDataAsString(strip.tabMime), at)
            drop.accept(Qt.MoveAction)
        }
    }

    function glyphFor(kind) {
        switch (kind) {
        case "search": return Ic.search
        case "recent": return Ic.clock
        case "recentdirs": return Ic.recentFolder
        case "starred": return Ic.star
        case "network": return Ic.network
        case "tag": return Ic.tag
        default: return Ic.placeGlyph(kind)
        }
    }

    Rectangle { anchors.fill: parent; color: strip.t.sidebar; topLeftRadius: strip.w.cornerRadius; topRightRadius: strip.w.cornerRadius }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: strip.t.line }

    DragHandler { target: null; grabPermissions: PointerHandler.TakeOverForbidden; onActiveChanged: if (active && strip.w.c.customTitlebar) strip.w.startSystemMove() }
    TapHandler { onDoubleTapped: strip.w.c.customTitlebar ? strip.w.toggleMax() : fm.newTab("") }
    TapHandler { acceptedButtons: Qt.MiddleButton; onTapped: fm.newTab("") }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 8
        anchors.rightMargin: 10
        spacing: 4

        Item {
            id: tabsArea
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            Row {
                id: tabRow
                anchors.bottom: parent.bottom
                height: 36
                spacing: 2

                Repeater {
                    model: fm.tabs
                    delegate: Rectangle {
                        id: tab
                        required property var modelData
                        required property int index
                        readonly property bool current: modelData.current === true
                        width: strip.tabW
                        height: tabRow.height
                        topLeftRadius: 9; topRightRadius: 9
                        color: current ? strip.t.bg : (tabMa.containsMouse ? strip.t.hover : "transparent")
                        opacity: strip.dragFrom === index ? 0.6 : 1

                        // the current tab joins the top bar below it
                        Rectangle { visible: tab.current; anchors.bottom: parent.bottom; anchors.bottomMargin: -1; width: parent.width; height: 2; color: strip.t.bg }
                        // divider between two tabs that aren't current or hovered
                        Rectangle {
                            visible: !tab.current && tab.index < strip.count - 1 && !(tab.index + 1 === fm.currentTab) && !tabMa.containsMouse
                            anchors.right: parent.right; anchors.rightMargin: -2
                            anchors.verticalCenter: parent.verticalCenter
                            width: 1; height: 18; color: strip.t.line
                        }

                        MouseArea {
                            id: tabMa
                            anchors.fill: parent
                            hoverEnabled: true
                            // keep the press: otherwise the title-bar drag (window move) takes it over as soon
                            // as the tab is pulled down or up, and the tab can't be dragged out (KDE/Wayland)
                            preventStealing: true
                            acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
                            property real pressX: 0
                            property bool wasCurrent: false
                            property bool didDrag: false
                            onPressed: (m) => {
                                if (m.button === Qt.LeftButton) { pressX = m.x; wasCurrent = tab.current; fm.switchTab(tab.index) }
                            }
                            onPositionChanged: (m) => {
                                if (!(m.buttons & Qt.LeftButton) || tearProxy.index >= 0) return
                                // pulled well above or below the bar: it becomes a tab you can drop elsewhere
                                var sp = mapToItem(strip, m.x, m.y)
                                if (sp.y < -28 || sp.y > strip.height + 28) { strip.startTearOff(tab, tab.index); return }
                                if (strip.count < 2) return
                                if (strip.dragFrom < 0 && Math.abs(m.x - pressX) < 8) return
                                strip.dragFrom = tab.index
                                var x = mapToItem(tabRow, m.x, 0).x
                                strip.dragTo = Math.max(0, Math.min(strip.count - 1, Math.floor(x / (strip.tabW + tabRow.spacing))))
                            }
                            onReleased: (m) => {
                                didDrag = strip.dragFrom >= 0
                                if (strip.dragFrom >= 0 && strip.dragTo >= 0 && strip.dragFrom !== strip.dragTo)
                                    fm.moveTab(strip.dragFrom, strip.dragTo)
                                strip.dragFrom = -1; strip.dragTo = -1
                            }
                            onCanceled: { strip.dragFrom = -1; strip.dragTo = -1 }
                            onClicked: (m) => {
                                // clicking the tab you're already on goes back to the top of its list
                                if (m.button === Qt.LeftButton && wasCurrent && !didDrag) strip.w.scrollToTop()
                                else if (m.button === Qt.MiddleButton) fm.closeTab(tab.index)
                                else if (m.button === Qt.RightButton) { strip.menuIndex = tab.index; tabMenu.popup() }
                            }
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 6
                            spacing: 8
                            Glyph {
                                d: strip.glyphFor(tab.modelData.kind)
                                size: 17
                                color: tab.current ? strip.t.accent : strip.t.icon
                            }
                            Text {
                                Layout.fillWidth: true
                                text: tab.modelData.title
                                elide: Text.ElideRight
                                color: tab.current ? strip.t.text : strip.t.sub
                                font.pixelSize: 13
                            }
                            Rectangle {
                                visible: strip.count > 1 && (tab.current || tabMa.containsMouse || closeMa.containsMouse || strip.tabW > 150)
                                implicitWidth: 24; implicitHeight: 24; radius: 6
                                color: closeMa.pressed ? strip.t.press : closeMa.containsMouse ? strip.t.hover : "transparent"
                                Glyph { anchors.centerIn: parent; d: Ic.close; size: 14; color: strip.t.sub }
                                MouseArea { id: closeMa; anchors.fill: parent; hoverEnabled: true; onClicked: fm.closeTab(tab.index) }
                            }
                        }
                        ToolTip.visible: tabMa.containsMouse && strip.dragFrom < 0 && tab.modelData.path !== ""
                        ToolTip.delay: 800
                        ToolTip.text: tab.modelData.path.indexOf(":") > 1 ? tab.modelData.title : tab.modelData.path
                    }
                }
            }

            // where a tab from another window will land
            Rectangle {
                visible: strip.dropTo >= 0
                width: 3; radius: 1.5; height: 26
                color: strip.t.accent
                anchors.verticalCenter: tabRow.verticalCenter
                x: tabRow.x + strip.dropTo * (strip.tabW + tabRow.spacing) - 2
            }
            // where a dragged tab will land
            Rectangle {
                visible: strip.dragFrom >= 0 && strip.dragTo >= 0 && strip.dragTo !== strip.dragFrom
                width: 3; radius: 1.5; height: 26
                color: strip.t.accent
                anchors.verticalCenter: tabRow.verticalCenter
                x: tabRow.x + (strip.dragTo > strip.dragFrom ? strip.dragTo + 1 : strip.dragTo) * (strip.tabW + tabRow.spacing) - 2
            }

            IconBtn {
                id: addBtn
                x: Math.min(tabRow.width + 4, tabsArea.width - width)
                anchors.verticalCenter: tabRow.verticalCenter
                implicitWidth: 34; implicitHeight: 30
                glyph: Ic.plus; glyphSize: 18
                tip: "New tab (Ctrl+T)"
                onClicked: fm.newTab(fm.isRealDir ? fm.location : "")
            }
        }

        Rectangle { visible: strip.w.c.customTitlebar === true; implicitWidth: 1; implicitHeight: 20; color: strip.t.line; Layout.leftMargin: 4; Layout.rightMargin: 4 }
        IconBtn { visible: strip.w.c.customTitlebar === true; glyph: Ic.min; implicitWidth: 44; implicitHeight: 32; tip: "Minimize"; onClicked: strip.w.showMinimized() }
        IconBtn { visible: strip.w.c.customTitlebar === true; glyph: strip.w.maxed ? Ic.restore : Ic.max; glyphSize: 18; implicitWidth: 44; implicitHeight: 32; tip: strip.w.maxed ? "Restore" : "Maximize"; onClicked: strip.w.toggleMax() }
        IconBtn { visible: strip.w.c.customTitlebar === true; glyph: Ic.close; implicitWidth: 44; implicitHeight: 32; danger: true; tip: "Close"; onClicked: strip.w.close() }
    }

    GMenu {
        id: tabMenu
        GMenuItem { glyph: Ic.plus; text: "New Tab"; onTriggered: fm.newTab("") }
        GMenuItem {
            glyph: Ic.folderOpen
            text: fm.isWindows ? "Open in File Explorer" : "Open in Dolphin"
            visible: strip.menuIndex >= 0 && strip.menuIndex < strip.count && Ic.isLocal(fm.tabs[strip.menuIndex].path)
            onTriggered: fm.openInDolphin(fm.tabs[strip.menuIndex].path)
        }
        GMenuItem { glyph: Ic.newTab; text: "Duplicate Tab"; onTriggered: { fm.switchTab(strip.menuIndex); fm.duplicateTab() } }
        GSep {}
        GMenuItem { glyph: Ic.chevLeft; text: "Move Left"; enabled: strip.menuIndex > 0; onTriggered: fm.moveTab(strip.menuIndex, strip.menuIndex - 1) }
        GMenuItem { glyph: Ic.chevRight; text: "Move Right"; enabled: strip.menuIndex < strip.count - 1; onTriggered: fm.moveTab(strip.menuIndex, strip.menuIndex + 1) }
        GSep {}
        GMenuItem { glyph: Ic.undo; text: "Reopen Closed Tab"; enabled: fm.canReopenTab; onTriggered: fm.reopenClosedTab() }
        GMenuItem { glyph: Ic.close; text: "Close Other Tabs"; enabled: strip.count > 1; onTriggered: fm.closeOtherTabs(strip.menuIndex) }
        GMenuItem { glyph: Ic.close; text: "Close Tab"; enabled: strip.count > 1; onTriggered: fm.closeTab(strip.menuIndex) }
    }
}
