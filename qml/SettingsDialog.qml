import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "Icons.js" as Ic
import "Actions.js" as Actions

GDialog {
    id: dlg
    property int page: 0
    readonly property var t: fm.theme
    readonly property var c: fm.cfg
    padding: 0
    width: Math.min(880, (Overlay.overlay ? Overlay.overlay.width : 900) - 60)
    height: Math.min(620, (Overlay.overlay ? Overlay.overlay.height : 700) - 60)

    function openPage(p) { page = p; open() }
    property var installed: []
    property var openMenus: ({})      // names of the app menus whose entries are shown (Context Menu page)
    onPageChanged: if (page === 7) installed = fm.installedActions()
    onOpened: if (page === 7) installed = fm.installedActions()
    function editAction(a) {
        actEditor.aid = a ? a.id : ""
        actName.text = a ? a.name : ""
        actCmd.text = a ? a.command : ""
        actEditor.target = a ? (a.target || "both") : "both"
        actExts.text = a ? (a.exts || "") : ""
        actEditor.terminal = a ? a.terminal === true : false
        actEditor.pinned = a ? a.pinned === true : true
        actEditor.open()
        actName.forceActiveFocus()
    }
    function addTool(id) { fm.addToolbarButton(id) }
    function removeTool(i) { fm.removeToolbarButton(i) }
    function moveTool(i, delta) { fm.moveToolbarButton(i, delta) }

    FolderDialog {
        id: addPlaceDialog
        title: "Add a folder to Places"
        currentFolder: fm.homeUrl
        onAccepted: fm.pinPaths([selectedFolder.toString()])
    }

    component PageTitle: Text {
        color: fm.theme.text
        font.pixelSize: 22
        font.weight: Font.DemiBold
        Layout.bottomMargin: 6
    }
    component GroupLabel: Text {
        color: fm.theme.sub
        font.pixelSize: 13
        font.weight: Font.DemiBold
        Layout.topMargin: 16
        Layout.bottomMargin: 2
        Layout.leftMargin: 2
    }
    component ChoiceRow: Rectangle {
        id: cr
        property string text: ""
        property string desc: ""
        property var options: []
        property string value: ""
        signal picked(string value)
        Layout.fillWidth: true
        implicitHeight: Math.max(54, crCol.implicitHeight + 22)
        radius: 10
        color: "transparent"
        Column {
            id: crCol
            x: 14
            width: cr.width - seg.width - 44
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Text { text: cr.text; color: fm.theme.text; font.pixelSize: 14; width: parent.width; elide: Text.ElideRight }
            Text { visible: cr.desc !== ""; text: cr.desc; color: fm.theme.sub; font.pixelSize: 12; width: parent.width; wrapMode: Text.WordWrap }
        }
        Segmented {
            id: seg
            anchors.right: parent.right; anchors.rightMargin: 14
            anchors.verticalCenter: parent.verticalCenter
            options: cr.options
            value: cr.value
            onPicked: (v) => cr.picked(v)
        }
    }
    component KeyRow: Rectangle {
        property string label: ""
        property string keys: ""
        Layout.fillWidth: true
        implicitHeight: 34
        radius: 6
        color: "transparent"
        Text { x: 14; anchors.verticalCenter: parent.verticalCenter; text: parent.label; color: fm.theme.text; font.pixelSize: 14 }
        Rectangle {
            anchors.right: parent.right; anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            height: 26; width: kt.implicitWidth + 18; radius: 6
            color: fm.theme.field; border.color: fm.theme.border
            Text { id: kt; anchors.centerIn: parent; text: parent.parent.keys; color: fm.theme.sub; font.pixelSize: 12; font.family: "monospace" }
        }
    }
    component NavItem: Rectangle {
        id: ni
        property string text: ""
        property string glyph: ""
        property bool active: false
        property bool badge: false
        signal clicked()
        Layout.fillWidth: true
        implicitHeight: 40
        radius: 8
        color: active ? fm.theme.accent : (nma.containsMouse ? fm.theme.hover : "transparent")
        Glyph { x: 12; anchors.verticalCenter: parent.verticalCenter; d: ni.glyph; size: 19; color: ni.active ? "white" : fm.theme.icon }
        Text { x: 44; anchors.verticalCenter: parent.verticalCenter; text: ni.text; color: ni.active ? "white" : fm.theme.text; font.pixelSize: 14 }
        Rectangle { visible: ni.badge; width: 8; height: 8; radius: 4; color: fm.theme.danger; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter }
        MouseArea { id: nma; anchors.fill: parent; hoverEnabled: true; onClicked: ni.clicked() }
    }

    contentItem: RowLayout {
        spacing: 0

        // ---------------- navigation
        Rectangle {
            Layout.preferredWidth: 210
            Layout.fillHeight: true
            color: dlg.t.sidebar
            topLeftRadius: 14
            bottomLeftRadius: 14
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: dlg.t.line }
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 3
                Text { text: "Settings"; color: dlg.t.text; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.leftMargin: 8; Layout.topMargin: 6; Layout.bottomMargin: 14 }
                NavItem { text: "Appearance"; glyph: Ic.palette; active: dlg.page === 0; onClicked: dlg.page = 0 }
                NavItem { text: "Behaviour"; glyph: Ic.sliders; active: dlg.page === 1; onClicked: dlg.page = 1 }
                NavItem { text: "Sidebar"; glyph: Ic.sidebar; active: dlg.page === 2; onClicked: dlg.page = 2 }
                NavItem { text: "Top Bar"; glyph: Ic.view; active: dlg.page === 6; onClicked: dlg.page = 6 }
                NavItem { text: "Context Menu"; glyph: Ic.more; active: dlg.page === 7; onClicked: dlg.page = 7 }
                NavItem { text: "Updates"; glyph: Ic.download; active: dlg.page === 3; badge: fm.updateState === "available"; onClicked: dlg.page = 3 }
                NavItem { text: "Shortcuts"; glyph: Ic.keyboard; active: dlg.page === 5; onClicked: dlg.page = 5 }
                NavItem { text: "About"; glyph: Ic.info; active: dlg.page === 4; onClicked: dlg.page = 4 }
                Item { Layout.fillHeight: true }
                Text { text: "Version " + fm.version; color: dlg.t.dim; font.pixelSize: 12; Layout.leftMargin: 10; Layout.bottomMargin: 4 }
            }
        }

        // ---------------- pages
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            IconBtn {
                z: 2
                anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 12
                glyph: Ic.close
                tip: "Close"
                onClicked: dlg.close()
            }

            Flickable {
                id: flick
                anchors.fill: parent
                anchors.leftMargin: 28
                anchors.rightMargin: 20
                anchors.topMargin: 22
                contentHeight: pages.implicitHeight + 30
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { width: 6 }

                Column {
                    id: pages
                    width: flick.width - 14

                    // ======== Appearance
                    ColumnLayout {
                        visible: dlg.page === 0
                        width: parent.width
                        spacing: 4
                        PageTitle { text: "Appearance" }

                        GroupLabel { text: "Theme" }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 12
                            Repeater {
                                model: fm.themeList
                                delegate: Column {
                                    id: themeCard
                                    required property var modelData
                                    spacing: 6
                                    Rectangle {
                                        width: 150; height: 96
                                        radius: 10
                                        color: modelData.bg
                                        border.width: dlg.c.theme === modelData.name ? 2 : 1
                                        border.color: dlg.c.theme === modelData.name ? dlg.t.accent : dlg.t.border
                                        clip: true
                                        Rectangle { x: 2; y: 2; width: 38; height: parent.height - 4; color: modelData.sidebar; radius: 8 }
                                        Rectangle { x: 10; y: 12; width: 22; height: 6; radius: 3; color: dlg.t.accent }
                                        Rectangle { x: 10; y: 24; width: 18; height: 4; radius: 2; color: modelData.sub; opacity: 0.6 }
                                        Rectangle { x: 10; y: 33; width: 20; height: 4; radius: 2; color: modelData.sub; opacity: 0.6 }
                                        Rectangle { x: 52; y: 12; width: 88; height: 8; radius: 4; color: modelData.text; opacity: 0.8 }
                                        Repeater {
                                            model: 3
                                            delegate: Rectangle {
                                                required property int index
                                                x: 52 + index * 30; y: 32
                                                width: 26; height: 26; radius: 5
                                                color: themeCard.modelData.card
                                                FolderGlyph { anchors.centerIn: parent; size: 18 }
                                            }
                                        }
                                        Rectangle { x: 52; y: 68; width: 60; height: 5; radius: 2.5; color: modelData.sub; opacity: 0.5 }
                                        Rectangle { x: 52; y: 78; width: 40; height: 5; radius: 2.5; color: modelData.sub; opacity: 0.35 }
                                        MouseArea { anchors.fill: parent; onClicked: fm.setCfg("theme", modelData.name) }
                                    }
                                    Text {
                                        text: modelData.name
                                        color: dlg.c.theme === modelData.name ? dlg.t.text : dlg.t.sub
                                        font.pixelSize: 13
                                        font.weight: dlg.c.theme === modelData.name ? Font.DemiBold : Font.Normal
                                        anchors.horizontalCenter: parent.horizontalCenter
                                    }
                                }
                            }
                        }

                        GroupLabel { text: "Accent colour" }
                        GSwitch {
                            text: "Match system accent colour"
                            desc: (fm.isWindows ? "Follows the accent colour in Windows Settings › Personalisation › Colours"
                                                : "Follows the accent colour in KDE System Settings › Colours")
                                  + (fm.systemAccent ? "" : " (none found, so the colour below is used)")
                            checked: dlg.c.accentSystem === true
                            onToggled: (on) => fm.setCfg("accentSystem", on)
                        }
                        Flow {
                            Layout.fillWidth: true
                            Layout.leftMargin: 4
                            spacing: 10
                            opacity: dlg.c.accentSystem === true ? 0.4 : 1
                            Repeater {
                                model: fm.accents
                                delegate: Rectangle {
                                    required property var modelData
                                    width: 32; height: 32; radius: 16
                                    color: "transparent"
                                    border.width: 2
                                    border.color: dlg.c.accent === modelData ? dlg.t.text : "transparent"
                                    Rectangle {
                                        anchors.centerIn: parent
                                        width: 24; height: 24; radius: 12
                                        color: modelData
                                    }
                                    MouseArea { anchors.fill: parent; onClicked: { fm.setCfg("accentSystem", false); fm.setCfg("accent", modelData) } }
                                }
                            }
                        }

                        GroupLabel { text: "Window & icons" }
                        ChoiceRow {
                            text: "Default icon size"
                            options: [{ value: "48", label: "Small" }, { value: "72", label: "Medium" }, { value: "100", label: "Large" }, { value: "136", label: "Huge" }]
                            value: String(dlg.c.zoom <= 56 ? 48 : dlg.c.zoom <= 84 ? 72 : dlg.c.zoom <= 116 ? 100 : 136)
                            onPicked: (v) => fm.setCfg("zoom", parseInt(v))
                        }
                        GSwitch { text: "Blue folder icons"; desc: "Use the built-in folders instead of your icon theme's"; checked: dlg.c.builtinFolders === true; onToggled: (on) => fm.setCfg("builtinFolders", on) }
                        GSwitch { text: "Details pane"; desc: "Preview and information about the selected item"; checked: dlg.c.showDetails === true; onToggled: (on) => fm.setCfg("showDetails", on) }
                        GSwitch {
                            text: "Always show the tab bar"
                            desc: "Off: the tab bar only appears when two or more tabs are open"
                            checked: dlg.c.tabBar !== "multi"
                            onToggled: (on) => fm.setCfg("tabBar", on ? "always" : "multi")
                        }
                        GSwitch { text: "Custom title bar"; desc: "Harbour' own title bar with search. Turn off to use KWin's window decoration"; checked: dlg.c.customTitlebar === true; onToggled: (on) => fm.setCfg("customTitlebar", on) }
                        GSwitch { text: "Rounded window corners"; visible: dlg.c.customTitlebar === true; checked: dlg.c.roundedCorners === true; onToggled: (on) => fm.setCfg("roundedCorners", on) }
                    }

                    // ======== Behaviour
                    ColumnLayout {
                        visible: dlg.page === 1
                        width: parent.width
                        spacing: 4
                        PageTitle { text: "Behaviour" }
                        GroupLabel { text: "Opening & dropping" }
                        ChoiceRow {
                            text: "Open items with"
                            options: [{ value: "double", label: "Double-click" }, { value: "single", label: "Single click" }]
                            value: dlg.c.singleClick === true ? "single" : "double"
                            onPicked: (v) => fm.setCfg("singleClick", v === "single")
                        }
                        ChoiceRow {
                            text: "Open folders from the desktop in"
                            desc: "Also for folders opened from other apps, while Harbour is already open"
                            options: [{ value: "window", label: "New window" }, { value: "tab", label: "New tab" }]
                            value: dlg.c.openFolders === "tab" ? "tab" : "window"
                            onPicked: (v) => fm.setCfg("openFolders", v)
                        }
                        GSwitch {
                            visible: fm.hasKio
                            text: "Use KDE for copying and moving"
                            desc: "Off (recommended): Harbour copies files itself, with exact progress, clear errors and Cancel. On: KDE does the transfer; its questions and errors appear in Plasma's notifications, which need the standard system tray"
                            checked: dlg.c.useKioTransfers === true
                            onToggled: (on) => fm.setCfg("useKioTransfers", on)
                        }
                        ChoiceRow {
                            text: "When dropping files on a folder"
                            desc: "“Smart” moves on the same drive and copies between drives"
                            options: [{ value: "ask", label: "Ask" }, { value: "auto", label: "Smart" }, { value: "move", label: "Move" }, { value: "copy", label: "Copy" }]
                            value: dlg.c.dropAction
                            onPicked: (v) => fm.setCfg("dropAction", v)
                        }
                        GSwitch {
                            text: "Reopen the last folder and tabs"
                            desc: "Start where you left off when Harbour was closed. Off: always start in Home"
                            checked: dlg.c.reopenLast === true
                            onToggled: (on) => fm.setCfg("reopenLast", on)
                        }
                        GSwitch {
                            visible: fm.isWindows
                            text: "Use Harbour instead of File Explorer"
                            desc: "Win+E and opening folders or drives start Harbour. Turn off to give them back to File Explorer"
                            checked: fm.windowsDefault
                            onToggled: (on) => fm.setWindowsDefault(on)
                        }
                        GSwitch {
                            visible: fm.isWindows
                            text: "Keep running in the background"
                            desc: "Harbour starts when you sign in and stays in the notification area (by the clock) after you close it, "
                                  + "so it opens instantly. Click its icon to open it; right-click for Settings, shortcuts and Quit. "
                                  + "Newer Windows 11 versions also need this for Win+E to open Harbour"
                            checked: fm.resident
                            onToggled: (on) => fm.setResident(on)
                        }
                        GSwitch {
                            text: "Search inside files"
                            desc: "Searching also finds words in text files, PDFs and documents (Word, LibreOffice, Excel, PowerPoint). "
                                  + (fm.pdfSearch ? "" : "For PDFs, install poppler (pdftotext). ") + "Name matches still come first"
                            checked: dlg.c.searchContents !== false
                            onToggled: (on) => fm.setCfg("searchContents", on)
                        }
                        GroupLabel { text: "Listing" }
                        GSwitch {
                            text: "Remember view for each folder"
                            desc: "Grid or list, icon size and sorting are saved separately for every folder you change"
                            checked: dlg.c.perFolderView === true
                            onToggled: (on) => fm.setCfg("perFolderView", on)
                        }
                        GSwitch {
                            visible: dlg.c.perFolderView === true
                            text: "Subfolders inherit their parent's view"
                            desc: "A folder you haven't changed uses the view of the nearest folder above it that you did change"
                            checked: dlg.c.inheritView === true
                            onToggled: (on) => fm.setCfg("inheritView", on)
                        }
                        ChoiceRow {
                            text: "Default view"
                            desc: dlg.c.perFolderView === true ? "Used for folders you haven't customised" : ""
                            options: [{ value: "grid", label: "Grid" }, { value: "list", label: "Details" }, { value: "compact", label: "Compact" }]
                            value: dlg.c.viewMode
                            onPicked: (v) => fm.setCfg("viewMode", v)
                        }
                        GSwitch { text: "Folders on top"; desc: "Always list folders before files"; checked: dlg.c.foldersFirst === true; onToggled: (on) => fm.setCfg("foldersFirst", on) }
                        GSwitch { text: "Show hidden files"; desc: "Ctrl+H"; checked: fm.showHidden; onToggled: (on) => fm.setShowHidden(on) }
                        GSwitch { text: "Quick access on Home"; desc: "Pictures, Music, Videos, Downloads and Documents cards"; checked: dlg.c.showQuickAccess === true; onToggled: (on) => fm.setCfg("showQuickAccess", on) }
                    }

                    // ======== Sidebar
                    ColumnLayout {
                        visible: dlg.page === 2
                        width: parent.width
                        spacing: 4
                        PageTitle { text: "Sidebar" }

                        GroupLabel { text: "Places" }
                        Text {
                            Layout.fillWidth: true; Layout.leftMargin: 2; Layout.bottomMargin: 6
                            wrapMode: Text.WordWrap; color: dlg.t.dim; font.pixelSize: 12
                            text: "Rename by editing a name. You can also drag folders onto “Places” in the sidebar, or right-click any place."
                        }
                        Repeater {
                            model: fm.pinned
                            delegate: Rectangle {
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true
                                implicitHeight: 48
                                radius: 8
                                color: pma.containsMouse ? dlg.t.hover : "transparent"
                                MouseArea { id: pma; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                                Glyph { x: 14; size: 20; d: Ic.placeGlyph(modelData.kind); anchors.verticalCenter: parent.verticalCenter; color: modelData.missing ? dlg.t.dim : dlg.t.icon }
                                GField {
                                    x: 46; width: parent.width - 46 - 136
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.name
                                    onEditingFinished: if (text.trim() !== "" && text !== modelData.name) fm.renamePlace(modelData.path, text)
                                    ToolTip.visible: hovered
                                    ToolTip.delay: 700
                                    ToolTip.text: modelData.path === "trash:" ? ("Trash").replace(/Trash/g, fm.trashName) : modelData.path
                                }
                                Row {
                                    anchors.right: parent.right; anchors.rightMargin: 6
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 2
                                    IconBtn { glyph: Ic.arrowUp2; glyphSize: 16; enabled: index > 0; tip: "Move up"; onClicked: fm.movePin(modelData.path, -1) }
                                    IconBtn { glyph: Ic.arrowDown2; glyphSize: 16; enabled: index < fm.pinned.length - 1; tip: "Move down"; onClicked: fm.movePin(modelData.path, 1) }
                                    IconBtn { glyph: Ic.close; glyphSize: 16; tip: "Remove from Places"; onClicked: fm.unpin(modelData.path) }
                                }
                            }
                        }
                        Flow {
                            Layout.fillWidth: true
                            Layout.topMargin: 8
                            spacing: 8
                            GButton { text: "Add Folder…"; glyph: Ic.plus; onClicked: addPlaceDialog.open() }
                            GButton {
                                id: resetPlacesBtn
                                property bool armed: false
                                danger: armed
                                glyph: Ic.undo
                                text: armed ? "Click again to reset" : "Reset to Default"
                                onClicked: { if (armed) { fm.resetPlaces(); armed = false } else armed = true }
                            }
                        }

                        GroupLabel { text: "Sections" }
                        GSwitch { text: "Remote"; desc: "Network, saved servers and mounted network shares"; checked: dlg.c.sbNetwork === true; onToggled: (on) => fm.setCfg("sbNetwork", on) }
                        GSwitch { text: "Recent Files and Recent Locations"; checked: dlg.c.sbRecent === true; onToggled: (on) => fm.setCfg("sbRecent", on) }
                        GSwitch { text: "Starred"; checked: dlg.c.sbStarred === true; onToggled: (on) => fm.setCfg("sbStarred", on) }
                        GSwitch { text: "Unmounted drives"; desc: "Show partitions that aren't mounted; click one to mount it"; checked: dlg.c.sbUnmounted === true; onToggled: (on) => fm.setCfg("sbUnmounted", on) }
                        GSwitch { text: "Cloud"; checked: dlg.c.sbCloud === true; onToggled: (on) => fm.setCfg("sbCloud", on) }
                        GSwitch { text: "Tags"; checked: dlg.c.sbTags === true; onToggled: (on) => fm.setCfg("sbTags", on) }
                    }

                    // ======== Toolbar (top bar: two zones around the address bar)
                    ColumnLayout {
                        visible: dlg.page === 6
                        width: parent.width
                        spacing: 4
                        PageTitle { text: "Top Bar" }
                        Text {
                            Layout.fillWidth: true; Layout.leftMargin: 2; Layout.bottomMargin: 6
                            wrapMode: Text.WordWrap; color: dlg.t.dim; font.pixelSize: 12
                            text: "Put any button on either side of the address bar. The arrows move a button left or right; "
                                  + "past the end of one side it moves to the other. Settings is always the Harbour icon at the top left."
                        }
                        Repeater {
                            model: [{ zone: "left", title: "Left of the address bar" }, { zone: "right", title: "Right of the address bar" }]
                            delegate: ColumnLayout {
                                id: zoneCol
                                required property var modelData
                                readonly property var items: (modelData.zone === "left" ? dlg.c.toolbarLeft : dlg.c.toolbar) || []
                                Layout.fillWidth: true
                                spacing: 4
                                GroupLabel { text: zoneCol.modelData.title }
                                Text {
                                    visible: zoneCol.items.length === 0
                                    text: "No buttons here."; color: dlg.t.sub; font.pixelSize: 13; Layout.leftMargin: 14
                                }
                                Repeater {
                                    model: zoneCol.items
                                    delegate: Rectangle {
                                        required property var modelData
                                        required property int index
                                        readonly property var info: Actions.find(modelData)
                                        visible: info !== null
                                        Layout.fillWidth: true
                                        implicitHeight: 44
                                        radius: 8
                                        color: tma.containsMouse ? dlg.t.hover : "transparent"
                                        MouseArea { id: tma; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                                        Glyph { x: 14; size: 20; d: info ? info.glyph : ""; anchors.verticalCenter: parent.verticalCenter }
                                        Text { x: 46; anchors.verticalCenter: parent.verticalCenter; text: info ? info.label.replace(/Trash/g, fm.trashName) : ""; color: dlg.t.text; font.pixelSize: 14 }
                                        Row {
                                            anchors.right: parent.right; anchors.rightMargin: 6
                                            anchors.verticalCenter: parent.verticalCenter
                                            spacing: 2
                                            IconBtn {
                                                glyph: Ic.back; glyphSize: 16
                                                enabled: index > 0 || zoneCol.modelData.zone === "right"
                                                tip: index === 0 && zoneCol.modelData.zone === "right" ? "Move to the left side" : "Move left"
                                                onClicked: fm.toolbarMove(zoneCol.modelData.zone, index, -1)
                                            }
                                            IconBtn {
                                                glyph: Ic.fwd; glyphSize: 16
                                                enabled: index < zoneCol.items.length - 1 || zoneCol.modelData.zone === "left"
                                                tip: index === zoneCol.items.length - 1 && zoneCol.modelData.zone === "left" ? "Move to the right side" : "Move right"
                                                onClicked: fm.toolbarMove(zoneCol.modelData.zone, index, 1)
                                            }
                                            IconBtn { glyph: Ic.close; glyphSize: 16; tip: "Remove"; onClicked: fm.toolbarRemove(zoneCol.modelData.zone, index) }
                                        }
                                    }
                                }
                            }
                        }
                        GroupLabel { text: "Available buttons" }
                        Repeater {
                            model: Actions.all
                            delegate: Rectangle {
                                required property var modelData
                                visible: (dlg.c.toolbar || []).indexOf(modelData.id) < 0 && (dlg.c.toolbarLeft || []).indexOf(modelData.id) < 0
                                Layout.fillWidth: true
                                implicitHeight: 44
                                radius: 8
                                color: ama.containsMouse ? dlg.t.hover : "transparent"
                                MouseArea { id: ama; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                                Glyph { x: 14; size: 20; d: modelData.glyph; anchors.verticalCenter: parent.verticalCenter }
                                Text { x: 46; anchors.verticalCenter: parent.verticalCenter; text: String(modelData.label).replace(/Trash/g, fm.trashName); color: dlg.t.text; font.pixelSize: 14 }
                                Row {
                                    anchors.right: parent.right; anchors.rightMargin: 6
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 6
                                    GButton { text: "Left"; glyph: Ic.plus; implicitHeight: 32; onClicked: fm.toolbarAdd("left", modelData.id) }
                                    GButton { text: "Right"; glyph: Ic.plus; implicitHeight: 32; onClicked: fm.toolbarAdd("right", modelData.id) }
                                }
                            }
                        }
                        GButton {
                            Layout.topMargin: 10
                            glyph: Ic.undo
                            text: "Reset Top Bar"
                            onClicked: fm.resetToolbar()
                        }
                    }

                    // ======== Context menu
                    ColumnLayout {
                        visible: dlg.page === 7
                        width: parent.width
                        spacing: 4
                        PageTitle { text: "Context Menu" }
                        Text {
                            Layout.fillWidth: true; Layout.leftMargin: 2; Layout.bottomMargin: 6
                            wrapMode: Text.WordWrap; color: dlg.t.dim; font.pixelSize: 12
                            text: "Right-click › More Options lists what installed apps add to the menu, plus your own actions. "
                                  + "Switch one on here (or use More Options › Show in Main Menu) to have it in the main menu: "
                                  + "an app's whole menu, or open it with the arrow to pick single entries."
                        }
                        GroupLabel { text: "Your actions" }
                        Text {
                            visible: fm.customActions.length === 0
                            Layout.leftMargin: 14
                            text: "None yet."; color: dlg.t.sub; font.pixelSize: 13
                        }
                        Repeater {
                            model: fm.customActions
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true
                                implicitHeight: 52
                                radius: 8
                                color: cama.containsMouse ? dlg.t.hover : "transparent"
                                MouseArea { id: cama; anchors.fill: parent; hoverEnabled: true; onClicked: dlg.editAction(modelData) }
                                Glyph { x: 14; size: 20; d: Ic.terminal; anchors.verticalCenter: parent.verticalCenter }
                                Column {
                                    x: 46; width: parent.width - 150
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 2
                                    Text { text: modelData.name + (modelData.pinned ? "   · main menu" : ""); color: dlg.t.text; font.pixelSize: 14; width: parent.width; elide: Text.ElideRight }
                                    Text { text: modelData.command; color: dlg.t.sub; font.pixelSize: 12; font.family: "monospace"; width: parent.width; elide: Text.ElideRight }
                                }
                                Row {
                                    anchors.right: parent.right; anchors.rightMargin: 6
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 2
                                    IconBtn { glyph: Ic.rename; glyphSize: 16; tip: "Edit"; onClicked: dlg.editAction(modelData) }
                                    IconBtn { glyph: Ic.trash; glyphSize: 16; tip: "Delete"; onClicked: fm.deleteCustomAction(modelData.id) }
                                }
                            }
                        }
                        GButton { Layout.topMargin: 4; glyph: Ic.plus; text: "New Action"; onClicked: dlg.editAction(null) }

                        GroupLabel { text: "From installed apps" }
                        Text {
                            visible: dlg.installed.length === 0
                            Layout.fillWidth: true; Layout.leftMargin: 14; wrapMode: Text.WordWrap
                            text: "No app has added any right-click actions."; color: dlg.t.sub; font.pixelSize: 13
                        }
                        Repeater {
                            model: dlg.installed
                            delegate: RowLayout {
                                id: actRow
                                required property var modelData
                                readonly property bool isMenu: modelData.count > 0
                                readonly property bool open: dlg.openMenus[modelData.name] === true
                                visible: modelData.menu === "" || dlg.openMenus[modelData.menu] === true
                                Layout.fillWidth: true
                                Layout.leftMargin: modelData.menu !== "" ? 60 : 0
                                spacing: 0
                                IconBtn {
                                    visible: actRow.isMenu
                                    glyph: actRow.open ? Ic.chevDown : Ic.chevRight
                                    glyphSize: 14
                                    tip: actRow.open ? "Hide entries" : "Show entries"
                                    onClicked: {
                                        var m = Object.assign({}, dlg.openMenus)
                                        m[actRow.modelData.name] = !actRow.open
                                        dlg.openMenus = m
                                    }
                                }
                                GSwitch {
                                    text: actRow.modelData.name
                                    desc: actRow.isMenu ? "Whole menu, " + actRow.modelData.count + (actRow.modelData.count === 1 ? " entry" : " entries")
                                                        : actRow.modelData.where ? "For " + actRow.modelData.where : ""
                                    checked: actRow.modelData.pinned === true
                                    onToggled: (on) => { fm.setActionPinned(actRow.modelData.id, on); dlg.installed = fm.installedActions() }
                                }
                            }
                        }
                        Text {
                            visible: fm.isWindows
                            Layout.fillWidth: true; Layout.leftMargin: 2; Layout.topMargin: 6
                            wrapMode: Text.WordWrap; color: dlg.t.dim; font.pixelSize: 12
                            text: "Actions for one kind of file only (for example .zip) appear in More Options when you right-click that kind of file."
                        }
                    }

                    // ======== Updates
                    ColumnLayout {
                        visible: dlg.page === 3
                        width: parent.width
                        spacing: 8
                        PageTitle { text: "Updates" }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: updCol.implicitHeight + 36
                            radius: 12
                            color: dlg.t.card
                            border.color: dlg.t.border
                            ColumnLayout {
                                id: updCol
                                x: 18; y: 18
                                width: parent.width - 36
                                spacing: 12
                                RowLayout {
                                    spacing: 14
                                    Image { source: fm.appIcon; sourceSize: Qt.size(92, 92); Layout.preferredWidth: 46; Layout.preferredHeight: 46 }
                                    Column {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        Text { text: "Harbour " + fm.version; color: dlg.t.text; font.pixelSize: 16; font.weight: Font.DemiBold }
                                        Text {
                                            width: parent.width
                                            wrapMode: Text.WordWrap
                                            font.pixelSize: 13
                                            color: fm.updateState === "error" ? dlg.t.danger : (fm.updateState === "available" || fm.updateState === "installed" ? dlg.t.accentText : dlg.t.sub)
                                            text: {
                                                var s = fm.updateState, i = fm.updateInfo
                                                if (s === "checking") return "Checking GitHub…"
                                                if (s === "uptodate") return "You're up to date (latest release is " + (i.version || fm.version) + ")."
                                                if (s === "none") return i.message || "No releases yet."
                                                if (s === "available") return "Version " + i.version + " is available" + (i.published ? " — released " + i.published : "") + "."
                                                if (s === "downloading") return "Downloading and installing " + i.version + "…"
                                                if (s === "installed") return "Version " + i.version + " is installed. Restart Harbour to finish."
                                                if (s === "error") return i.message || "Something went wrong."
                                                return "Checks the latest release on GitHub."
                                            }
                                        }
                                    }
                                }
                                Rectangle {
                                    visible: fm.updateState === "downloading"
                                    Layout.fillWidth: true
                                    implicitHeight: 6
                                    radius: 3
                                    color: dlg.t.track
                                    Rectangle { width: parent.width * fm.updateProgress; height: parent.height; radius: 3; color: dlg.t.accent }
                                }
                                Rectangle {
                                    visible: fm.updateState === "available" && (fm.updateInfo.notes || "") !== ""
                                    Layout.fillWidth: true
                                    implicitHeight: Math.min(160, notesText.implicitHeight + 24)
                                    radius: 8
                                    color: dlg.t.field
                                    clip: true
                                    Flickable {
                                        anchors.fill: parent
                                        anchors.margins: 12
                                        contentHeight: notesText.implicitHeight
                                        clip: true
                                        boundsBehavior: Flickable.StopAtBounds
                                        Text {
                                            id: notesText
                                            width: parent.width
                                            text: fm.updateInfo.notes || ""
                                            textFormat: Text.MarkdownText
                                            wrapMode: Text.WordWrap
                                            color: dlg.t.text
                                            font.pixelSize: 13
                                            onLinkActivated: (l) => fm.openUrl(l)
                                        }
                                    }
                                }
                                Flow {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    GButton {
                                        visible: fm.updateState === "available"
                                        accent: true
                                        glyph: Ic.download
                                        text: "Download and install"
                                        onClicked: fm.installUpdate()
                                    }
                                    GButton {
                                        visible: fm.updateState === "installed"
                                        accent: true
                                        glyph: Ic.refresh
                                        text: "Restart now"
                                        onClicked: fm.restartApp()
                                    }
                                    GButton {
                                        visible: fm.updateState !== "downloading" && fm.updateState !== "installed"
                                        enabled: fm.updateState !== "checking"
                                        glyph: Ic.refresh
                                        text: fm.updateState === "error" ? "Try again" : "Check for updates"
                                        onClicked: fm.checkForUpdates()
                                    }
                                    GButton {
                                        visible: (fm.updateInfo.url || "") !== ""
                                        text: "View release"
                                        onClicked: fm.openUrl(fm.updateInfo.url)
                                    }
                                }
                            }
                        }

                        GSwitch { text: "Check for updates on startup"; desc: "You'll get a notice when a new release is out; nothing installs without you"; checked: dlg.c.autoCheckUpdates === true; onToggled: (on) => fm.setCfg("autoCheckUpdates", on) }

                        GroupLabel { text: "GitHub repository" }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            GField {
                                id: repoField
                                Layout.fillWidth: true
                                text: dlg.c.updateRepo
                                placeholderText: "owner/repository"
                                onEditingFinished: if (text.trim() !== dlg.c.updateRepo) fm.setCfg("updateRepo", text.trim())
                            }
                            GButton { text: "Open"; onClicked: fm.openUrl("https://github.com/" + dlg.c.updateRepo) }
                        }
                        Text {
                            Layout.fillWidth: true
                            Layout.topMargin: 6
                            wrapMode: Text.WordWrap
                            color: dlg.t.dim
                            font.pixelSize: 12
                            text: "Updates come from this GitHub repository: the newest release, or the latest code on its main branch if that's newer. They're installed into " + fm.appDir + ", and the previous version is kept in .backup there."
                        }
                    }

                    // ======== Shortcuts
                    ColumnLayout {
                        visible: dlg.page === 5
                        width: parent.width
                        spacing: 0
                        PageTitle { text: "Keyboard shortcuts" }
                        GroupLabel { text: "Your shortcuts" }
                        Text {
                            Layout.fillWidth: true
                            Layout.leftMargin: 14
                            Layout.bottomMargin: 6
                            wrapMode: Text.WordWrap
                            text: "Click a box and press the keys you want. Backspace clears it, Esc cancels."
                            color: dlg.t.sub
                            font.pixelSize: 13
                        }
                        Repeater {
                            model: Actions.commands
                            delegate: Rectangle {
                                id: scRow
                                required property var modelData
                                readonly property string keys: (dlg.c.shortcuts || {})[modelData.id] || ""
                                readonly property bool clash: keys !== "" && (Actions.builtin.indexOf(keys) >= 0
                                    || Object.keys(dlg.c.shortcuts || {}).some(k => k !== modelData.id && dlg.c.shortcuts[k] === keys))
                                Layout.fillWidth: true
                                implicitHeight: 38
                                radius: 6
                                color: "transparent"
                                Text {
                                    x: 14; anchors.verticalCenter: parent.verticalCenter
                                    text: scRow.modelData.label.replace(/Trash/g, fm.trashName)
                                    color: fm.theme.text; font.pixelSize: 14
                                }
                                Text {
                                    visible: scRow.clash
                                    anchors.right: cap.left; anchors.rightMargin: 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "Already used"
                                    color: fm.theme.danger; font.pixelSize: 12
                                }
                                Rectangle {
                                    id: cap
                                    objectName: "shortcut-" + scRow.modelData.id
                                    anchors.right: parent.right; anchors.rightMargin: 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    height: 28; width: Math.max(150, capText.implicitWidth + 24); radius: 6
                                    color: fm.theme.field
                                    border.width: cap.activeFocus ? 2 : 1
                                    border.color: cap.activeFocus ? fm.theme.accent : (scRow.clash ? fm.theme.danger : fm.theme.border)
                                    activeFocusOnTab: true
                                    function store(seq) {
                                        var m = Object.assign({}, dlg.c.shortcuts || {})
                                        m[scRow.modelData.id] = seq
                                        fm.setCfg("shortcuts", m)
                                    }
                                    Text {
                                        id: capText
                                        anchors.centerIn: parent
                                        text: cap.activeFocus ? "Press keys…" : (scRow.keys || "Not set")
                                        color: cap.activeFocus || scRow.keys === "" ? fm.theme.dim : fm.theme.text
                                        font.pixelSize: 12; font.family: "monospace"
                                    }
                                    MouseArea { anchors.fill: parent; onClicked: cap.forceActiveFocus() }
                                    Keys.onShortcutOverride: (ev) => { ev.accepted = true }
                                    Keys.onPressed: (ev) => {
                                        ev.accepted = true
                                        if (ev.key === Qt.Key_Escape && ev.modifiers === Qt.NoModifier) { cap.focus = false; return }
                                        if ((ev.key === Qt.Key_Backspace || ev.key === Qt.Key_Delete) && ev.modifiers === Qt.NoModifier) {
                                            cap.store(""); cap.focus = false; return
                                        }
                                        var seq = Actions.sequenceFor(ev)
                                        if (seq === "") return            // still holding modifiers
                                        cap.store(seq)
                                        cap.focus = false
                                    }
                                }
                            }
                        }
                        GSwitch {
                            visible: fm.isWindows
                            text: "Merge into a PDF outside Harbour too"
                            desc: "The merge shortcut also works on files selected on the desktop or in File Explorer, and in other apps "
                                  + "its keys do what they always did. It needs Ctrl, Alt, the Windows key or an F key, and Harbour has to be "
                                  + (fm.resident ? "running (it is kept running in the background)"
                                                 : "running: turn on “Keep running in the background” in Behaviour for that")
                            checked: dlg.c.winMergeOutside !== false
                            onToggled: (on) => fm.setCfg("winMergeOutside", on)
                        }
                        GroupLabel { text: "Navigation" }
                        KeyRow { label: "Back / Forward"; keys: "Alt+←  /  Alt+→" }
                        KeyRow { label: "Up one folder"; keys: "Alt+↑  or  Backspace" }
                        KeyRow { label: "Home"; keys: "Alt+Home" }
                        KeyRow { label: "Type a location"; keys: "Ctrl+L  or  F6" }
                        KeyRow { label: "Search"; keys: "Ctrl+F" }
                        KeyRow { label: "Refresh"; keys: "F5  or  Ctrl+R" }
                        GroupLabel { text: "Selecting" }
                        KeyRow { label: "Move between items (Shift extends)"; keys: "Arrow keys" }
                        KeyRow { label: "First / last item"; keys: "Home  /  End" }
                        KeyRow { label: "Jump five rows"; keys: "Page Up  /  Page Down" }
                        KeyRow { label: "Select all"; keys: "Ctrl+A" }
                        KeyRow { label: "Clear selection or search"; keys: "Esc" }
                        KeyRow { label: "Jump to a name (repeat a letter to cycle)"; keys: "Type letters" }
                        KeyRow { label: "Add / range select"; keys: "Ctrl+click  /  Shift+click" }
                        KeyRow { label: "Selection box"; keys: "Drag on empty space" }
                        GroupLabel { text: "Files" }
                        KeyRow { label: "Open"; keys: "Enter" }
                        KeyRow { label: ("Move to Trash").replace(/Trash/g, fm.trashName); keys: "Delete" }
                        KeyRow { label: "Delete permanently"; keys: "Shift+Delete" }
                        KeyRow { label: "Rename (several at once too)"; keys: "F2" }
                        KeyRow { label: "Undo renaming several items"; keys: "Ctrl+Z" }
                        KeyRow { label: "Copy / Cut / Paste"; keys: "Ctrl+C  /  Ctrl+X  /  Ctrl+V" }
                        KeyRow { label: "Copy path"; keys: "Ctrl+Shift+C" }
                        KeyRow { label: "New folder"; keys: "Ctrl+Shift+N" }
                        KeyRow { label: "Star / unstar"; keys: "Ctrl+D" }
                        KeyRow { label: "Properties"; keys: "Alt+Enter" }
                        GroupLabel { text: "View & window" }
                        KeyRow { label: "Grid / details / compact list"; keys: "Ctrl+1  /  Ctrl+2  /  Ctrl+3" }
                        KeyRow { label: "Icon size"; keys: "Ctrl+wheel  or  Ctrl + / −" }
                        KeyRow { label: "Show hidden files"; keys: "Ctrl+H" }
                        KeyRow { label: "Details pane"; keys: "F11" }
                        KeyRow { label: "Terminal here"; keys: "F4" }
                        KeyRow { label: "Settings"; keys: "Ctrl+," }
                        KeyRow { label: "This list"; keys: "F1" }
                        GroupLabel { text: "Tabs" }
                        KeyRow { label: "New tab"; keys: "Ctrl+T" }
                        KeyRow { label: "Close tab (the window, if it's the last)"; keys: "Ctrl+W" }
                        KeyRow { label: "Reopen closed tab"; keys: "Ctrl+Shift+T" }
                        KeyRow { label: "Next / previous tab"; keys: "Ctrl+Tab  /  Ctrl+Shift+Tab" }
                        KeyRow { label: "Go to tab 1–8 / last tab"; keys: "Alt+1…8  /  Alt+9" }
                        KeyRow { label: "Move tab left / right"; keys: "Ctrl+Shift+PgUp  /  PgDn" }
                        KeyRow { label: "Open folder in a new tab"; keys: "Middle-click" }
                    }

                    // ======== About
                    ColumnLayout {
                        visible: dlg.page === 4
                        width: parent.width
                        spacing: 10
                        PageTitle { text: "About" }
                        RowLayout {
                            spacing: 18
                            Layout.topMargin: 8
                            Image { source: fm.appIcon; sourceSize: Qt.size(144, 144); Layout.preferredWidth: 72; Layout.preferredHeight: 72 }
                            Column {
                                spacing: 4
                                Text { text: "Harbour"; color: dlg.t.text; font.pixelSize: 22; font.weight: Font.DemiBold }
                                Text { text: "Version " + fm.version; color: dlg.t.sub; font.pixelSize: 14 }
                                Text { text: "A modern file manager for KDE Plasma"; color: dlg.t.sub; font.pixelSize: 14 }
                            }
                        }
                        Flow {
                            Layout.fillWidth: true
                            Layout.topMargin: 10
                            spacing: 8
                            GButton { text: "GitHub page"; glyph: Ic.network; onClicked: fm.openUrl("https://github.com/" + dlg.c.updateRepo) }
                            GButton { text: "Settings folder"; glyph: Ic.max; onClicked: { dlg.close(); fm.navigate(fm.configDir) } }
                        }
                        GroupLabel { text: "Reset" }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 12
                            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "Restore every setting to its default. Pins, stars and tags are kept."; color: dlg.t.sub; font.pixelSize: 13 }
                            GButton {
                                id: resetBtn
                                property bool armed: false
                                danger: armed
                                text: armed ? "Click again to reset" : "Reset settings"
                                onClicked: { if (armed) { fm.resetSettings(); armed = false } else armed = true }
                            }
                        }
                    }
                }
            }
        }
    }
    onClosed: { resetBtn.armed = false; resetPlacesBtn.armed = false }

    // ---- editor for your own actions
    GDialog {
        id: actEditor
        property string aid: ""
        property string target: "both"
        property bool terminal: false
        property bool pinned: true
        width: 560
        function save() {
            if (fm.saveCustomAction({ id: aid, name: actName.text, command: actCmd.text, target: target,
                                      exts: actExts.text, terminal: terminal, pinned: pinned }) !== "")
                close()
        }
        ColumnLayout {
            anchors.fill: parent
            spacing: 8
            Text { text: actEditor.aid === "" ? "New action" : "Edit action"; color: dlg.t.text; font.pixelSize: 18; font.weight: Font.DemiBold }
            Text { text: "Name in the menu"; color: dlg.t.sub; font.pixelSize: 13; Layout.topMargin: 4 }
            GField { id: actName; Layout.fillWidth: true; placeholderText: "e.g. Open in VS Code"; onAccepted: actEditor.save() }
            Text { text: "Command"; color: dlg.t.sub; font.pixelSize: 13; Layout.topMargin: 4 }
            GField { id: actCmd; Layout.fillWidth: true; font.family: "monospace"; placeholderText: fm.isWindows ? "code {path}" : "code {path}"; onAccepted: actEditor.save() }
            Text {
                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: dlg.t.dim; font.pixelSize: 12
                text: "{path} the item (runs once per selected item) · {paths} all selected items at once · {name} its name · "
                      + "{folder} the folder it's in. With none of these, the item is added at the end."
            }
            Text { text: "Show it for"; color: dlg.t.sub; font.pixelSize: 13; Layout.topMargin: 4 }
            Segmented {
                options: [{ value: "both", label: "Files and folders" }, { value: "files", label: "Files" }, { value: "folders", label: "Folders" }]
                value: actEditor.target
                onPicked: (v) => actEditor.target = v
            }
            GField {
                id: actExts
                visible: actEditor.target !== "folders"
                Layout.fillWidth: true
                placeholderText: "Only these file types (optional), e.g. jpg, png, webp"
            }
            GSwitch { text: "Run in a terminal"; desc: "See its output in a window that stays open"; checked: actEditor.terminal; onToggled: (on) => actEditor.terminal = on }
            GSwitch { text: "Show in the main menu"; desc: "Off: it's under More Options"; checked: actEditor.pinned; onToggled: (on) => actEditor.pinned = on }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6
                spacing: 8
                GButton { visible: actEditor.aid !== ""; danger: true; text: "Delete"; onClicked: { fm.deleteCustomAction(actEditor.aid); actEditor.close() } }
                Item { Layout.fillWidth: true }
                GButton { text: "Cancel"; onClicked: actEditor.close() }
                GButton { accent: true; text: "Save"; onClicked: actEditor.save() }
            }
        }
    }
}
