import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Dialogs
import "Icons.js" as Ic
import "Actions.js" as Actions

ApplicationWindow {
    id: win
    width: 1400
    height: 840
    minimumWidth: 900
    minimumHeight: 560
    // started at sign-in to wait in the background (Windows): no window until it's wanted
    visible: !fm.startHidden
    title: fm.title + " — Harbour"
    color: "transparent"
    flags: c.customTitlebar ? (Qt.Window | Qt.FramelessWindowHint) : Qt.Window
    font.pixelSize: 14

    readonly property var t: fm.theme
    readonly property var c: fm.cfg

    readonly property bool maxed: visibility === Window.Maximized || visibility === Window.FullScreen
    readonly property bool framed: c.customTitlebar === true && !maxed
    readonly property real cornerRadius: framed && c.roundedCorners === true ? 12 : 0
    // true only while a text box has the keyboard (search, address bar, rename, dialogs…)
    readonly property bool typing: activeFocusItem !== null && activeFocusItem !== undefined
                                   && activeFocusItem.cursorPosition !== undefined
    // tabs: the tab bar sits above the top bar (always, or only with two or more tabs)
    readonly property bool tabBarShown: c.tabBar !== "multi" || fm.tabs.length > 1
    readonly property bool winButtonsInTop: c.customTitlebar === true && !tabBarShown
    readonly property bool compactMode: fm.view.viewMode === "compact"     // names in columns, like Explorer's List view
    readonly property bool gridMode: fm.view.viewMode !== "list" && !compactMode
    readonly property bool detailsMode: !gridMode && !compactMode
    readonly property int compactRows: compact.cellHeight > 0 ? Math.max(1, Math.floor(compact.height / compact.cellHeight)) : 1
    // arrow-key steps: across and down
    readonly property int stepAcross: compactMode ? compactRows : 1
    readonly property int stepDown: gridMode ? gridCols : 1
    function nextView(v) { return v === "grid" ? "list" : v === "list" ? "compact" : "grid" }
    function viewGlyph(v) { return v === "list" ? Ic.list : v === "compact" ? Ic.compact : Ic.grid }
    readonly property int gridCols: grid.cellWidth > 0 ? Math.max(1, Math.floor(grid.width / grid.cellWidth)) : 1

    // live values while dragging sliders / sidebar edge (saved on release)
    property int zoomLive: -1
    property int sidebarLive: -1
    readonly property int zoom: zoomLive > 0 ? zoomLive : (fm.view.zoom || c.zoom)
    readonly property int sidebarWidth: sidebarLive > 0 ? sidebarLive : c.sidebarWidth

    // context-menu state
    property string menuPath: ""
    property var menuPaths: []
    property var menuEntry: ({})
    // right-click actions from apps / your own (More Options), and the ones moved to the main menu
    property var ctxActions: []
    property var ctxPaths: []
    readonly property var ctxMain: ctxActions.filter(a => a.pinned)
    readonly property var ctxMenus: fm.actionMenus(ctxActions)
    function menuIndexOf(menu, item) {
        for (var i = 0; i < menu.count; i++) if (menu.itemAt(i) === item) return i
        return menu.count
    }
    function menuPlace(menu, sub) {              // where a submenu is
        for (var i = 0; i < menu.count; i++) if (menu.menuAt(i) === sub) return i
        return menu.count
    }
    readonly property bool menuRunnable: menuEntry.isDir !== true && menuPath !== "" && fm.isRunnable(menuPath)
    property var owApps: []
    property var menuTags: []
    property var menuDevice: ({})
    property int menuArchives: 0
    property string menuZip: ""          // what "Compress" would call the new .zip
    property int menuPdfs: 0             // selected items that can go into a PDF
    property string menuPdfName: ""

    Component.onCompleted: {
        keyCatcher.forceActiveFocus()
        width = fm.isSecondary ? Math.min(fm.cfg.winW, 1100) : fm.cfg.winW
        height = fm.isSecondary ? Math.min(fm.cfg.winH, 740) : fm.cfg.winH
        if (fm.cfg.maximized && !fm.startHidden && !fm.isSecondary) showMaximized()
    }
    // closing while a copy/move runs: ask, and optionally let it finish in a small window
    // closing while something is copying: the window goes, the progress windows stay, and
    // Harbour quits (with a notification) once they're all done
    property bool finishingInBackground: false
    property string bgError: ""
    onClosing: (close) => {
        // an extra window (a tab or folder dragged out) just goes; anything it's copying finishes first
        if (fm.isSecondary) { fm.closeWindow(); return }
        saveWindowState()
        if (fm.busy) { finishingInBackground = true; bgError = ""; fm.setBackground(true); return }
        if (fm.resident) { fm.setBackground(true); return }   // stay ready: the window just hides
        if (fm.otherWindows() > 0) return                    // other Harbour windows are still open
        Qt.quit()
    }
    function scrollToTop() {
        grid.positionViewAtBeginning(); list.positionViewAtBeginning(); compact.positionViewAtBeginning()
    }
    function showWindow() {
        if (win.visibility === Window.Minimized) win.showNormal()
        else if (!win.visible) { if (fm.cfg.maximized) win.showMaximized(); else win.show() }
        win.raise()
        win.requestActivate()
        fm.bringToFront()
    }
    // Harbour opened again (a folder from Explorer, Win+E, the Start menu, the tray icon) while it was running
    function bringBack(path) {
        // already open: the folder gets its own window, or a tab here (Settings › Behaviour)
        if (win.visible && path !== "" && fm.openFromOutside(path)) return
        var wasOpen = win.visible
        finishingInBackground = false
        fm.setBackground(false)
        showWindow()
        if (wasOpen) { if (path !== "") fm.newTab(path) }   // already open: add a tab instead of replacing this one
        else if (path !== "") fm.navigate(path)
        else if (fm.cfg.reopenLast !== true) fm.navigate(fm.homePath)
    }
    Connections {
        target: fm
        function onBusyChanged() {
            if (fm.busy || !win.finishingInBackground) return
            win.finishingInBackground = false
            if (win.bgError !== "") fm.notify("Harbour: something went wrong", win.bgError)
            else fm.notify("Harbour", "All done")
            if (!fm.resident && fm.otherWindows() === 0) Qt.quit()
        }
        function onErrorMessage(msg) { if (win.finishingInBackground) win.bgError = msg }
        function onShowRequested(path) { win.bringBack(path) }
        function onTrayAction(what) {
            if (what === "settings") { win.bringBack(""); settingsDialog.openPage(0) }
            else if (what === "shortcuts") { win.bringBack(""); settingsDialog.openPage(5) }
            else win.bringBack("")
        }
    }
    function saveWindowState() { fm.saveWindow(width, height, maxed) }

    function toggleMax() { maxed ? showNormal() : showMaximized() }
    function toast(msg, isError) { toastText.text = msg; toastBox.error = !!isError; toastBox.opacity = 1; toastTimer.restart() }

    function openItemMenu() {
        menuPaths = files.selectedPaths()
        if (menuPaths.length === 0) return
        menuEntry = files.get(files.currentRow)
        menuPath = menuEntry.path || menuPaths[0]
        owApps = menuPaths.length === 1 ? fm.appsFor(menuPath) : []
        menuArchives = fm.archiveCount(menuPaths)
        menuZip = Ic.isLocal(menuPath) && !fm.isTrash ? fm.compressName(menuPaths, "zip") : ""
        menuPdfs = Ic.isLocal(menuPath) && !fm.isTrash ? fm.pdfCount(menuPaths) : 0
        if (menuPdfs === 1 && /\.pdf$/i.test(menuPath)) menuPdfs = 0
        menuPdfName = menuPdfs > 0 ? fm.pdfName(menuPaths) : ""
        menuTags = (fm.details && fm.details.tags) ? fm.details.tags.map(x => x.name) : []
        ctxPaths = menuPaths
        ctxActions = Ic.isLocal(menuPath) && !fm.isTrash ? fm.contextActions(menuPaths) : []
        moreOptions.fill()
        if (!Ic.isLocal(menuPath)) netMenu.popup()
        else if (fm.isTrash) trashMenu.popup(); else itemMenu.popup()
    }
    function openConnect(addr) {
        connectAddr.text = addr || ""
        connectUser.text = ""
        connectPass.text = ""
        connectDialog.open()
        connectAddr.forceActiveFocus()
    }
    function openBgMenu() {
        files.clearSelection()
        if (fm.location.indexOf("network:") === 0) netBgMenu.popup()
        else if (fm.isTrash) bgTrashMenu.popup()
        else if (fm.isRealDir) {
            ctxPaths = [fm.location]
            ctxActions = fm.contextActions(ctxPaths)
            moreOptionsBg.fill()
            bgMenu.popup()
        }
    }
    // rename right on the item's name (like Dolphin and Explorer); the dialog is only a fallback
    function startRename(path) {
        if (!path) return
        if (inlineRename.begin(path)) return
        renameDialog.path = path
        renameDialog.newIn = ""
        var n = path.substring(path.lastIndexOf("/") + 1)
        renameField.text = n
        renameDialog.open()
        renameField.forceActiveFocus()
        var dot = n.lastIndexOf(".")
        renameField.select(0, dot > 0 ? dot : n.length)
    }
    // F2: one item is edited in place, several get the window with find and replace, numbers …
    function renameSelected() {
        if (fm.isTrash) return
        var sel = files.selectedPaths()
        if (sel.length === 1) startRename(sel[0])
        else if (sel.length > 1) bulkRenameDialog.start(sel)
    }
    function confirm(title, msg, yesText, fn) {
        confirmDialog.title = title; confirmDialog.message = msg
        confirmDialog.yesText = yesText; confirmDialog.action = fn
        confirmDialog.open()
    }
    function showProperties(path) {
        propsDialog.info = fm.properties(path)
        propsDialog.open()
    }
    // ---- the address/search bar
    property bool addrEditing: false
    property bool addrSetting: false       // setting the text ourselves: don't start a search
    property string addrStart: ""
    readonly property string crumbName: fm.breadcrumbs.length ? fm.breadcrumbs[fm.breadcrumbs.length - 1].name : fm.title
    function looksLikePath(t) { return /^\s*"?(\/|~|\\\\|[a-z][a-z0-9+.-]*:)/i.test(t) }
    function startAddr(text) {
        addrSetting = true
        addrStart = text
        searchField.text = text
        addrSetting = false
        addrEditing = true
        searchField.forceActiveFocus()
        searchField.selectAll()
    }
    // click the bar / Ctrl+L: the current path, selected, ready to be typed over (or the search being edited)
    // Already editing: leave what's typed alone. Places like Trash or Recent show their own address (trash:, recent:)
    // instead of an empty box, and Enter takes you back there.
    function editLocation() {
        if (addrEditing) { searchField.forceActiveFocus(); return }
        startAddr(fm.searchQuery !== "" ? fm.searchQuery : fm.nativePath(fm.location))
    }
    // Ctrl+F: straight to searching
    function editSearch() { startAddr(fm.searchQuery); addrStart = "" }
    function clearSearch() { searchTimer.stop(); addrEditing = false; fm.search(""); keyCatcher.forceActiveFocus() }
    // files dropped onto a folder (or the current view)
    // Outlook emails and attachments (and other apps' items) arrive as names, not files
    function virtualFormat(formats) {
        for (var i = 0; i < formats.length; i++)
            if (String(formats[i]).indexOf("FileGroupDescriptorW") >= 0) return formats[i]
        return ""
    }
    function isOutlookDrag(formats) {
        var f = formats.join(" ")
        return f.indexOf("RenPrivate") >= 0 || f.indexOf("Outlook") >= 0
    }
    // files dragged out of an archive open in Ark: Ark extracts them when told where they went
    function isArkDrag(formats) { return formats.indexOf("application/x-kde-ark-dndextract-service") >= 0 }
    function dropFromArk(drop, dest) {
        fm.extractFromArk(drop.getDataAsString("application/x-kde-ark-dndextract-service"),
                          drop.getDataAsString("application/x-kde-ark-dndextract-path"), dest)
    }
    function dropVirtual(drop, dest) {
        var desc = virtualFormat(drop.formats)
        var body = drop.formats.filter(f => String(f).indexOf("\"FileContents\"") >= 0)
        fm.dropVirtual(drop.formats, drop.getDataAsArrayBuffer(desc),
                       body.length ? drop.getDataAsArrayBuffer(body[0]) : new ArrayBuffer(0), dest)
    }
    function shellDrag(proxy) {
        var a = fm.startShellDrag(proxy.uris)
        proxy.x = 0; proxy.y = 0
        if (a >= 0) fm.dragFinished(proxy.uris, a)
        else proxy.Drag.startDrag()      // not all in one folder (search results): Qt's own drag
    }
    function handleDrop(urls, dest) {
        if (!dest || urls.length === 0 || fm.isNoopDrop(urls, dest)) return
        if (fm.fromTrash(urls)) { fm.dropUrlsTo(urls, dest, "move"); return }
        if (c.dropAction === "ask") {
            dropMenu.urls = urls
            dropMenu.dest = dest
            fm.dragLog("drop of " + urls.length + " item(s) on " + dest + ": asking")
            // open the menu once the drop has finished: on Windows the drop arrives inside the
            // system's drag loop, and a menu opened there loses its first click
            dropMenuTimer.restart()
        } else {
            fm.dropUrlsTo(urls, dest, c.dropAction)
        }
    }
    // Backup for the Shortcut items below: if a shortcut doesn't fire for any reason,
    // the key reaches the file view and is handled here instead (never both).
    function handleKey(e) {
        var ctrl = !!(e.modifiers & Qt.ControlModifier), shift = !!(e.modifiers & Qt.ShiftModifier)
        var alt = !!(e.modifiers & Qt.AltModifier)
        var sel = files.selectedCount > 0
        var step = win.stepDown
        switch (e.key) {
        case Qt.Key_Delete:
            if (!sel) return false
            if (shift || fm.isTrash)
                win.confirm("Delete permanently?", files.selectedCount + " item(s) will be deleted and can't be recovered.", "Delete", () => fm.deleteSelected())
            else fm.trashSelected()
            return true
        case Qt.Key_F2: win.renameSelected(); return true
        case Qt.Key_F1: settingsDialog.openPage(5); return true
        case Qt.Key_F4: fm.openTerminal(fm.isRealDir ? fm.location : fm.homePath); return true
        case Qt.Key_F5: fm.refresh(); return true
        case Qt.Key_F6: win.editLocation(); return true
        case Qt.Key_F11: fm.setCfg("showDetails", !win.c.showDetails); return true
        case Qt.Key_Return: case Qt.Key_Enter:
            if (alt) { if (sel) win.showProperties(files.selectedPaths()[0]); return true }
            if (sel) { if (fm.isTrash) fm.restoreSelected(); else fm.openSelected() }
            return true
        case Qt.Key_Backspace: fm.up(); return true
        case Qt.Key_Escape: if (fm.searchQuery !== "") win.clearSearch(); else files.clearSelection(); return true
        case Qt.Key_Left: if (alt) fm.back(); else files.moveCurrent(-win.stepAcross, shift); return true
        case Qt.Key_Right: if (alt) fm.forward(); else files.moveCurrent(win.stepAcross, shift); return true
        case Qt.Key_Up: if (alt) fm.up(); else files.moveCurrent(-step, shift); return true
        case Qt.Key_Down: files.moveCurrent(step, shift); return true
        case Qt.Key_Home: if (alt) fm.navigate(fm.homePath); else files.moveCurrent(-files.count, shift); return true
        case Qt.Key_End: files.moveCurrent(files.count, shift); return true
        case Qt.Key_PageUp: files.moveCurrent(-step * 5, shift); return true
        case Qt.Key_PageDown: files.moveCurrent(step * 5, shift); return true
        }
        if (!ctrl) return false
        switch (e.key) {
        case Qt.Key_A: files.selectAll(); return true
        case Qt.Key_C: if (shift) fm.copyText(files.selectedPaths().join("\n")); else fm.copySelected(false); return true
        case Qt.Key_X: fm.copySelected(true); return true
        case Qt.Key_Z: if (shift || fm.undoRenameCount === 0) return false; fm.undoBulkRename(); return true
        case Qt.Key_V: fm.paste(); return true
        case Qt.Key_F: win.editSearch(); return true
        case Qt.Key_L: win.editLocation(); return true
        case Qt.Key_H: fm.setShowHidden(!fm.showHidden); return true
        case Qt.Key_D: fm.toggleStarSelected(); return true
        case Qt.Key_R: fm.refresh(); return true
        case Qt.Key_N: if (shift && fm.isRealDir) fm.newFolder(); return true
        case Qt.Key_W: win.close(); return true
        case Qt.Key_1: fm.setView("viewMode", "grid"); return true
        case Qt.Key_2: fm.setView("viewMode", "list"); return true
        case Qt.Key_3: fm.setView("viewMode", "compact"); return true
        case Qt.Key_Plus: case Qt.Key_Equal: fm.setView("zoom", Math.min(160, win.zoom + 8)); return true
        case Qt.Key_Minus: fm.setView("zoom", Math.max(40, win.zoom - 8)); return true
        case Qt.Key_Comma: settingsDialog.openPage(0); return true
        }
        return false
    }
    // what each toolbar button does (see Actions.js for the list)
    // ---- top-bar buttons (either zone)
    function tbGlyph(id) {
        var info = Actions.find(id)
        return id === "view" ? win.viewGlyph(fm.view.viewMode)
             : id === "hidden" ? (fm.showHidden ? Ic.hiddenEye : Ic.eyeOff)
             : (info ? info.glyph : "")
    }
    function tbActive(id) {
        return id === "view" || (id === "hidden" && fm.showHidden) || (id === "details" && win.c.showDetails === true)
               || (id === "filter" && (fm.typeFilter !== "all" || fm.showHidden))
    }
    function tbEnabled(id) {
        return !((id === "newFolder" || id === "newFile" || id === "terminal") && !fm.isRealDir)
               && !(id === "paste" && !fm.canPaste)
               && !(id === "back" && !fm.canBack) && !(id === "forward" && !fm.canForward) && !(id === "up" && !fm.canUp)
    }
    function tbTip(id) {
        var info = Actions.find(id)
        return id === "back" ? "Back (Alt+Left)" : id === "forward" ? "Forward (Alt+Right)" : id === "up" ? "Up (Alt+Up)"
             : (info ? info.label.replace(/Trash/g, fm.trashName) : "")
    }
    // ---- your own keyboard shortcuts (Settings › Shortcuts), cfg.shortcuts = { command id: "Ctrl+Shift+Z" }
    function shortcutOf(id) { var m = win.c.shortcuts || {}; return m[id] || "" }
    function runCommand(id) {
        var sel = files.selectedPaths()
        switch (id) {
        case "mergePdf": if (sel.length) fm.mergeToPdf(sel); break
        case "compressZip": if (sel.length) fm.compressPaths(sel, "zip"); break
        case "compress7z": if (sel.length) fm.compressPaths(sel, "7z"); break
        case "extractHere": if (sel.length) fm.extractSelected("here"); break
        case "copyPath": if (sel.length) fm.copyText(sel.join("\n")); break
        case "rename": win.renameSelected(); break
        case "properties": if (sel.length) win.showProperties(sel[0]); break
        case "star": if (sel.length) fm.toggleStarSelected(); break
        case "newWindow": fm.openInNewWindow(fm.isRealDir ? fm.location : fm.homePath); break
        case "newTab": fm.newTab(fm.isRealDir ? fm.location : ""); break
        case "openWithDefault": if (sel.length) fm.openSelected(); break
        default: runAction(id, null)
        }
    }
    Item {
        Repeater {
            model: { var m = win.c.shortcuts || {}; return Object.keys(m).filter(k => m[k] !== "") }
            delegate: Item {
                required property string modelData
                Shortcut {
                    sequence: win.shortcutOf(modelData)
                    enabled: !win.typing && !settingsDialog.visible
                    onActivated: win.runCommand(modelData)
                }
            }
        }
    }
    function runAction(id, btn) {
        switch (id) {
        case "back": fm.back(); break
        case "forward": fm.forward(); break
        case "view": fm.setView("viewMode", win.nextView(fm.view.viewMode)); break
        case "filter": viewMenu.popup(btn, 0, btn.height + 6); break
        case "sort": sortPopup.popup(btn, 0, btn.height + 6); break
        case "hidden": fm.setShowHidden(!fm.showHidden); break
        case "details": fm.setCfg("showDetails", !win.c.showDetails); break
        case "newFolder": fm.newFolder(); break
        case "newFile": fm.newFile(); break
        case "paste": fm.paste(); break
        case "selectAll": files.selectAll(); break
        case "refresh": fm.refresh(); break
        case "terminal": fm.openTerminal(fm.location); break
        case "home": fm.navigate(fm.homePath); break
        case "up": fm.up(); break
        case "trash": fm.navigate("trash:"); break
        case "zoomIn": fm.setView("viewMode", "grid"); fm.setView("zoom", Math.min(160, win.zoom + 12)); break
        case "zoomOut": fm.setView("zoom", Math.max(40, win.zoom - 12)); break
        case "settings": settingsDialog.openPage(fm.updateState === "available" || fm.updateState === "installed" ? 3 : 0); break
        }
    }
    function focusFiles() { if (!win.addrEditing) keyCatcher.forceActiveFocus() }
    function onItemClicked(index, m, isDir, path) {
        focusFiles()
        if (m.button === Qt.RightButton) { files.ensureSelected(index); openItemMenu(); return }
        if (m.button === Qt.MiddleButton) { if (isDir) fm.openTab(path, false); return }
        var ctrl = !!(m.modifiers & Qt.ControlModifier), shift = !!(m.modifiers & Qt.ShiftModifier)
        files.click(index, ctrl, shift)
        if (c.singleClick === true && !ctrl && !shift) fm.activate(index)
    }

    Connections {
        target: fm
        function onErrorMessage(msg) { win.toast(msg, true) }
        function onInfoMessage(msg) { win.toast(msg, false) }
        function onRenameRequested(path) { win.startRename(path) }
        function onNameNeeded(folder, name, isDir) {
            renameDialog.newIn = folder
            renameDialog.newDir = isDir
            renameField.text = name
            renameDialog.open()
            renameField.forceActiveFocus()
            var dot = name.lastIndexOf(".")
            renameField.select(0, dot > 0 && !isDir ? dot : name.length)
        }
        function onDeleteForGood(paths) {
            var what = paths.length === 1 ? "“" + paths[0].substring(paths[0].lastIndexOf("/") + 1) + "”" : paths.length + " items"
            win.confirm("Delete permanently?",
                        what + " can't go to the " + fm.trashName + " because "
                        + (fm.trashName === "Trash" ? "network folders don't have one. "
                                                    : "this drive doesn't have one (network drives and USB sticks don't). ")
                        + "Deleting removes it for good.",
                        "Delete", () => fm.deletePaths(paths))
        }
        function onAdminNeeded(paths) {
            var names = paths.map(p => "“" + p.substring(p.lastIndexOf("/") + 1) + "”").join(", ")
            win.confirm("Delete with administrator rights?",
                        names + " contains files owned by another user (usually root), so only an administrator can remove it. "
                        + ("KDE will ask for your password. This only applies to items in the Trash.").replace(/Trash/g, fm.trashName),
                        "Delete as Administrator", () => fm.adminDelete(paths))
        }
        function onFolderSizeReady(path, text) {
            if (propsDialog.opened && propsDialog.info.fullPath === path) propsDialog.sizeText = text
        }
        function onLocationChanged() {
            if (!searchField.activeFocus) win.addrEditing = false
            grid.positionViewAtBeginning(); list.positionViewAtBeginning(); compact.positionViewAtBeginning()
            keyCatcher.buffer = ""
            if (fm.searchQuery === "" && !searchField.activeFocus) keyCatcher.forceActiveFocus()
        }
    }

    // ------------------------------------------------------------ window frame

    Rectangle {
        id: frame
        anchors.fill: parent
        radius: win.cornerRadius
        color: win.t.bg
        border.color: win.framed ? win.t.border : "transparent"
        border.width: 1

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: win.framed ? 1 : 0
            spacing: 0

            // ---------------- title bar: navigation and one bar for both the address and search,
            // like a web browser: type a path (/, ~, smb://…) and press Enter to go there,
            // type anything else to search this folder
            TabStrip {
                id: tabStrip
                w: win
                visible: win.tabBarShown
                Layout.fillWidth: true
                Layout.preferredHeight: 42
            }

            Item {
                id: titleBar
                Layout.fillWidth: true
                Layout.preferredHeight: win.tabBarShown ? 60 : 72
                DragHandler { target: null; grabPermissions: PointerHandler.TakeOverForbidden; onActiveChanged: if (active && win.c.customTitlebar) win.startSystemMove() }
                TapHandler { onDoubleTapped: if (win.c.customTitlebar) win.toggleMax() }
                TapHandler { acceptedButtons: Qt.RightButton; onTapped: topBarMenu.popup() }
                GMenu {
                    id: topBarMenu
                    GMenuItem { glyph: Ic.view; text: "Customise Top Bar…"; onTriggered: settingsDialog.openPage(6) }
                }

                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.t.line }

                RowLayout {
                    id: titleButtons
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 10
                    spacing: 4

                    // the app icon: opens Settings
                    Rectangle {
                        id: appBtn
                        implicitWidth: 46; implicitHeight: 46
                        Layout.rightMargin: 8
                        radius: 10
                        color: appMa.pressed ? win.t.press : appMa.containsMouse ? win.t.hover : "transparent"
                        Image {
                            anchors.centerIn: parent
                            source: fm.appIcon
                            sourceSize: Qt.size(68, 68)
                            width: 34; height: 34
                        }
                        MouseArea {
                            id: appMa
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: settingsDialog.open()
                        }
                        ToolTip.visible: appMa.containsMouse
                        ToolTip.delay: 500
                        ToolTip.text: "Settings (Ctrl+,)"
                    }

                    // left zone (Settings › Toolbar): by default Back, Forward, Up and the view switch
                    Row {
                        id: leftZone
                        spacing: 4
                        Repeater {
                            model: win.c.toolbarLeft || []
                            delegate: IconBtn {
                                id: ltb
                                required property var modelData
                                visible: Actions.find(modelData) !== null
                                glyph: win.tbGlyph(modelData)
                                filled: modelData === "view" && win.gridMode
                                underline: modelData === "view"
                                active: win.tbActive(modelData)
                                enabled: win.tbEnabled(modelData)
                                badge: modelData === "settings" && (fm.updateState === "available" || fm.updateState === "installed")
                                tip: win.tbTip(modelData)
                                onClicked: win.runAction(modelData, ltb)
                            }
                        }
                    }
                    // the address bar starts where the file list does, in line with the sidebar's edge
                    Item {
                        Layout.preferredWidth: Math.max(0, win.sidebarWidth + 14 - 8
                                                        - (14 + appBtn.implicitWidth + 8 + 4 + leftZone.implicitWidth + 4 + 4))
                    }

                    Rectangle {
                        id: crumbBar
                        Layout.fillWidth: true
                        Layout.preferredHeight: 42
                        Layout.leftMargin: 8
                        Layout.rightMargin: 8
                        radius: 10
                        color: win.t.field
                        border.color: win.addrEditing ? win.t.accent : win.t.fieldBorder
                        clip: true

                        MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onClicked: win.editLocation() }

                                Row {
                                    id: crumbsRow
                                    visible: !win.addrEditing && fm.searchQuery === ""
                                    // long paths: keep the end (the current folder) in view
                                    x: Math.min(10, crumbBar.width - 40 - width)
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 2
                                    Repeater {
                                        model: fm.breadcrumbs
                                        delegate: Row {
                                            required property var modelData
                                            required property int index
                                            spacing: 2
                                            Glyph {
                                                visible: index > 0
                                                d: Ic.chevRight; size: 16; color: win.t.dim
                                                anchors.verticalCenter: parent.verticalCenter
                                            }
                                            Rectangle {
                                                height: 32
                                                width: crumbRow.implicitWidth + 16
                                                radius: 6
                                                color: crumbDrop.containsDrag ? win.t.accentSoft : (cma.containsMouse ? win.t.hover : "transparent")
                                                Row {
                                                    id: crumbRow
                                                    anchors.centerIn: parent
                                                    spacing: 10
                                                    Glyph {
                                                        visible: index === 0
                                                        d: modelData.icon === "user-home" ? Ic.home
                                                         : modelData.icon === "document-open-recent" ? Ic.clock
                                                         : modelData.icon === "starred" ? Ic.star
                                                         : modelData.icon === "user-trash" ? Ic.trash
                                                         : modelData.icon === "network-workgroup" ? Ic.network
                                                         : modelData.icon === "tag" ? Ic.tag : Ic.drive
                                                        size: 20
                                                        anchors.verticalCenter: parent.verticalCenter
                                                    }
                                                    Text { text: modelData.name; color: win.t.text; font.pixelSize: 15; anchors.verticalCenter: parent.verticalCenter }
                                                }
                                                MouseArea { id: cma; anchors.fill: parent; hoverEnabled: true; onClicked: fm.navigate(modelData.path) }
                                                DropArea {
                                                    id: crumbDrop
                                                    anchors.fill: parent
                                                    enabled: Ic.isLocal(modelData.path)
                                                    keys: ["text/uri-list"]
                                                    onDropped: (drop) => { win.handleDrop(Ic.urlList(drop.urls), modelData.path); drop.accept(Qt.CopyAction) }
                                                }
                                            }
                                        }
                                    }
                                }


                        // a search in progress (not being edited): the words and where
                        Row {
                            visible: !win.addrEditing && fm.searchQuery !== ""
                            x: 14
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 10
                            Glyph { d: Ic.search; size: 19; color: win.t.accent; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: fm.searchQuery; color: win.t.text; font.pixelSize: 15; anchors.verticalCenter: parent.verticalCenter }
                            Text {
                                text: fm.searching ? "searching " + win.crumbName + "…" : "in " + win.crumbName
                                color: win.t.dim; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter
                            }
                        }

                        Glyph {
                            visible: win.addrEditing
                            d: win.looksLikePath(searchField.text) ? Ic.folderOpen : Ic.search
                            size: 19; color: win.t.sub
                            x: 14; anchors.verticalCenter: parent.verticalCenter
                        }
                        TextField {
                            id: searchField
                            objectName: "addressField"
                            visible: win.addrEditing
                            anchors.fill: parent
                            anchors.leftMargin: 40
                            anchors.rightMargin: insideChip.visible ? insideChip.width + 48 : 34
                            placeholderText: "Search " + win.crumbName + ", or type a location"
                            placeholderTextColor: win.t.dim
                            color: win.t.text
                            selectionColor: win.t.accent
                            selectedTextColor: "white"
                            font.pixelSize: 15
                            background: null
                            verticalAlignment: TextInput.AlignVCenter
                            onTextChanged: {
                                if (!win.addrEditing || win.addrSetting) return
                                if (win.looksLikePath(text) || text === win.addrStart) searchTimer.stop()
                                else searchTimer.restart()
                            }
                            onAccepted: {
                                searchTimer.stop()
                                var t = text.trim()
                                win.addrEditing = false
                                keyCatcher.forceActiveFocus()
                                if (t === win.addrStart && t !== "") return
                                if (win.looksLikePath(t)) fm.navigate(t)
                                else { fm.search(t); if (files.count > 0) files.moveCurrent(1, false) }
                            }
                            Keys.onEscapePressed: { searchTimer.stop(); win.addrEditing = false; keyCatcher.forceActiveFocus() }
                            Keys.onDownPressed: { win.addrEditing = false; keyCatcher.forceActiveFocus(); if (files.count > 0) files.moveCurrent(1, false) }
                            // switching to another app keeps the bar as it is; clicking elsewhere in Harbour closes it
                            onActiveFocusChanged: if (!activeFocus && win.active) win.addrEditing = false
                        }
                        Timer {
                            id: searchTimer
                            interval: 300
                            onTriggered: if (win.addrEditing && !win.looksLikePath(searchField.text)) fm.search(searchField.text)
                        }
                        // search inside files on/off, right where you search
                        Rectangle {
                            id: insideChip
                            readonly property bool on: win.c.searchContents !== false
                            visible: fm.searchQuery !== "" || (win.addrEditing && searchField.text !== "" && !win.looksLikePath(searchField.text))
                            anchors.right: parent.right; anchors.rightMargin: 38
                            anchors.verticalCenter: parent.verticalCenter
                            height: 28; radius: 14
                            width: insideRow.implicitWidth + 20
                            color: on ? win.t.accentSoft : (insideMa.containsMouse ? win.t.hover : "transparent")
                            border.color: on ? win.t.accentBorder : win.t.border
                            Row {
                                id: insideRow
                                anchors.centerIn: parent
                                spacing: 6
                                Glyph { d: Ic.doc; size: 15; color: insideChip.on ? win.t.accentText : win.t.sub; anchors.verticalCenter: parent.verticalCenter }
                                Text { visible: crumbBar.width > 460; text: "Inside files"; color: insideChip.on ? win.t.accentText : win.t.sub; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                            }
                            MouseArea {
                                id: insideMa
                                anchors.fill: parent
                                hoverEnabled: true
                                // keep the typing focus in the bar
                                onPressed: (m) => { m.accepted = true }
                                onClicked: {
                                    fm.setCfg("searchContents", !insideChip.on)
                                    fm.rerunSearch()
                                    if (win.addrEditing) searchField.forceActiveFocus()
                                }
                            }
                            ToolTip.visible: insideMa.containsMouse
                            ToolTip.delay: 500
                            ToolTip.text: on ? "Also searching inside text files, PDFs and documents" : "Searching names only"
                        }
                        Glyph {
                            visible: fm.searchQuery !== "" || (win.addrEditing && searchField.text !== "")
                            d: Ic.close; size: 16; color: win.t.sub
                            anchors.right: parent.right; anchors.rightMargin: 12
                            anchors.verticalCenter: parent.verticalCenter
                            MouseArea {
                                anchors.fill: parent; anchors.margins: -6
                                onClicked: {
                                    if (win.addrEditing) { win.addrSetting = true; searchField.text = ""; win.addrSetting = false }
                                    win.clearSearch()
                                }
                            }
                        }
                    }

                            GButton {
                                visible: fm.isTrash
                                text: ("Empty Trash").replace(/Trash/g, fm.trashName)
                                glyph: Ic.trash
                                Layout.leftMargin: 8
                                enabled: files.count > 0
                                onClicked: win.confirm(("Empty Trash?").replace(/Trash/g, fm.trashName), "All " + files.count + (" items in the Trash will be permanently deleted. This can't be undone.").replace(/Trash/g, fm.trashName), ("Empty Trash").replace(/Trash/g, fm.trashName), () => fm.emptyTrash())
                            }
                            GButton {
                                visible: fm.location.indexOf("network:") === 0 || fm.remoteUrl !== ""
                                text: "Connect to Server"
                                glyph: Ic.plus
                                Layout.leftMargin: 8
                                onClicked: win.openConnect(fm.location.indexOf("network:smb://") === 0 ? fm.location.substring(8) + "/" : "")
                            }
                            IconBtn {
                                visible: fm.location.indexOf("network:") === 0
                                glyph: Ic.refresh
                                tip: "Look again"
                                onClicked: fm.refresh()
                            }

                        // buttons chosen in Settings › Toolbar
                        Repeater {
                            model: win.c.toolbar || []
                            delegate: IconBtn {
                                id: tb
                                required property var modelData
                                visible: Actions.find(modelData) !== null
                                glyph: win.tbGlyph(modelData)
                                filled: modelData === "view" && win.gridMode
                                underline: modelData === "view"
                                active: win.tbActive(modelData)
                                badge: modelData === "settings" && (fm.updateState === "available" || fm.updateState === "installed")
                                enabled: win.tbEnabled(modelData)
                                tip: win.tbTip(modelData)
                                onClicked: win.runAction(modelData, tb)
                            }
                        }

                        Rectangle { visible: win.winButtonsInTop; implicitWidth: 1; implicitHeight: 22; color: win.t.line; Layout.leftMargin: 6; Layout.rightMargin: 6 }

                        IconBtn { visible: win.winButtonsInTop; glyph: Ic.min; implicitWidth: 44; tip: "Minimize"; onClicked: win.showMinimized() }
                        IconBtn { visible: win.winButtonsInTop; glyph: win.maxed ? Ic.restore : Ic.max; glyphSize: 18; implicitWidth: 44; tip: win.maxed ? "Restore" : "Maximize"; onClicked: win.toggleMax() }
                        IconBtn { visible: win.winButtonsInTop; glyph: Ic.close; implicitWidth: 44; danger: true; tip: "Close"; onClicked: win.close() }
                }
            }


        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // ==================================================== SIDEBAR
            Rectangle {
                id: sidebar
                Layout.preferredWidth: win.sidebarWidth
                Layout.fillHeight: true
                color: win.t.sidebar
                bottomLeftRadius: Math.max(0, win.cornerRadius - 1)
                Rectangle { width: 1; anchors.right: parent.right; height: parent.height; color: win.t.line }

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 0

                    Item { Layout.preferredHeight: 10 }

                    Flickable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        contentHeight: sideCol.implicitHeight + 16
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded; width: 6 }

                        ColumnLayout {
                            id: sideCol
                            x: 12
                            width: sidebar.width - 24
                            spacing: 3

                            // ---- Places (editable: drag folders onto the header, right-click to rename / move / remove)
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 30
                                radius: 8
                                color: placesDrop.containsDrag ? win.t.accentSoft : "transparent"
                                border.color: placesDrop.containsDrag ? win.t.accent : "transparent"
                                Text { x: 14; anchors.verticalCenter: parent.verticalCenter; text: "Places"; color: win.t.sub; font.pixelSize: 13; font.weight: Font.DemiBold }
                                Text {
                                    visible: placesDrop.containsDrag
                                    anchors.right: parent.right; anchors.rightMargin: 12
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "Drop to add"; color: win.t.dim; font.pixelSize: 12
                                }
                                DropArea {
                                    id: placesDrop
                                    anchors.fill: parent
                                    keys: ["text/uri-list"]
                                    onDropped: (drop) => { fm.pinPaths(Ic.urlList(drop.urls)); drop.accept(Qt.LinkAction) }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    acceptedButtons: Qt.RightButton
                                    onClicked: placesHeaderMenu.popup()
                                }
                            }
                            Repeater {
                                model: fm.pinned
                                delegate: SideItem {
                                    required property var modelData
                                    label: modelData.name
                                    glyph: Ic.placeGlyph(modelData.kind)
                                    muted: modelData.missing === true
                                    glyphColor: modelData.color || "transparent"
                                    implicitHeight: 40
                                    acceptDrops: modelData.missing !== true
                                    active: fm.location === modelData.path && (modelData.kind !== "home" || fm.searchQuery === "")
                                    tabPath: modelData.missing === true ? "" : modelData.path
                                    onClicked: fm.navigate(modelData.path)
                                    onFilesDropped: (urls) => modelData.kind === "trash" ? fm.trashPaths(urls) : win.handleDrop(urls, modelData.path)
                                    onRightClicked: { placeMenu.place = modelData; placeMenu.popup() }
                                }
                            }

                            // ---- Remote
                            Text {
                                visible: win.c.sbNetwork === true
                                text: "Remote"; color: win.t.sub; font.pixelSize: 13; font.weight: Font.DemiBold
                                Layout.leftMargin: 14; Layout.topMargin: 12; Layout.bottomMargin: 2
                            }
                            SideItem {
                                visible: win.c.sbNetwork === true
                                label: "Network"; glyph: Ic.network; implicitHeight: 40
                                active: fm.location.indexOf("network:") === 0
                                onClicked: fm.navigate("network:")
                                onRightClicked: netBgMenu.popup()
                            }
                            Repeater {
                                model: win.c.sbNetwork === true ? fm.remotePlaces : []
                                delegate: SideItem {
                                    required property var modelData
                                    label: modelData.name
                                    glyph: Ic.placeGlyph(modelData.kind)
                                    implicitHeight: 40
                                    acceptDrops: modelData.kind === "mount"
                                    active: modelData.kind === "mount" ? fm.location === modelData.path
                                                                       : (fm.remoteUrl !== "" && fm.remoteUrl.indexOf(modelData.path.replace(/\/$/, "")) === 0)
                                    onClicked: fm.navigate(modelData.path)
                                    onFilesDropped: (urls) => win.handleDrop(urls, modelData.path)
                                    onRightClicked: {
                                        win.menuPath = modelData.path
                                        if (modelData.kind === "server") netMenu.popup()
                                        else { win.menuDevice = { mounted: true, path: modelData.path, device: modelData.device, canUnmount: false }; deviceMenu.popup() }
                                    }
                                }
                            }

                            // ---- Recent
                            Text {
                                visible: win.c.sbRecent === true || win.c.sbStarred === true
                                text: "Recent"; color: win.t.sub; font.pixelSize: 13; font.weight: Font.DemiBold
                                Layout.leftMargin: 14; Layout.topMargin: 12; Layout.bottomMargin: 2
                            }
                            SideItem { visible: win.c.sbRecent === true; label: "Recent Files"; glyph: Ic.clock; implicitHeight: 40; active: fm.location === "recent:"; tabPath: "recent:"; onClicked: fm.navigate("recent:") }
                            SideItem { visible: win.c.sbRecent === true; label: "Recent Locations"; glyph: Ic.recentFolder; implicitHeight: 40; active: fm.location === "recentdirs:"; tabPath: "recentdirs:"; onClicked: fm.navigate("recentdirs:") }
                            SideItem { visible: win.c.sbStarred === true; label: "Starred"; glyph: Ic.star; implicitHeight: 40; active: fm.location === "starred:"; tabPath: "starred:"; onClicked: fm.navigate("starred:") }


                            Text {
                                visible: fm.devices.length > 0
                                text: "Devices"; color: win.t.sub; font.pixelSize: 13; font.weight: Font.DemiBold
                                Layout.leftMargin: 14; Layout.topMargin: 12; Layout.bottomMargin: 4
                            }
                            Repeater {
                                model: fm.devices
                                delegate: SideItem {
                                    required property var modelData
                                    label: modelData.name
                                    themeIcon: modelData.icon
                                    sub: modelData.freeText || ""
                                    usage: modelData.mounted === true && modelData.freeText ? modelData.used : -1
                                    muted: modelData.mounted !== true
                                    acceptDrops: modelData.mounted === true
                                    active: modelData.mounted === true && fm.location === modelData.path
                                    actionGlyph: modelData.canUnmount === true ? Ic.eject : ""
                                    onActionClicked: fm.unmountDevice(modelData.device, modelData.path, modelData.removable === true)
                                    onClicked: modelData.mounted === true ? fm.navigate(modelData.path) : fm.mountDevice(modelData.device)
                                    onFilesDropped: (urls) => win.handleDrop(urls, modelData.path)
                                    onRightClicked: { win.menuDevice = modelData; deviceMenu.popup() }
                                }
                            }

                            Text {
                                visible: win.c.sbCloud === true && fm.cloud.length > 0
                                text: "Cloud"; color: win.t.sub; font.pixelSize: 13; font.weight: Font.DemiBold
                                Layout.leftMargin: 14; Layout.topMargin: 12; Layout.bottomMargin: 4
                            }
                            Repeater {
                                model: win.c.sbCloud === true ? fm.cloud : []
                                delegate: SideItem {
                                    required property var modelData
                                    label: modelData.name
                                    themeIcon: modelData.icon
                                    acceptDrops: true
                                    active: fm.location === modelData.path
                                    tabPath: modelData.path
                                    onClicked: fm.navigate(modelData.path)
                                    onFilesDropped: (urls) => win.handleDrop(urls, modelData.path)
                                }
                            }

                            Text {
                                visible: win.c.sbTags === true && fm.tags.length > 0
                                text: "Tags"; color: win.t.sub; font.pixelSize: 13; font.weight: Font.DemiBold
                                Layout.leftMargin: 14; Layout.topMargin: 12; Layout.bottomMargin: 4
                            }
                            Repeater {
                                model: win.c.sbTags === true ? fm.tags : []
                                delegate: SideItem {
                                    required property var modelData
                                    label: modelData.name
                                    dot: modelData.color
                                    implicitHeight: 36
                                    acceptDrops: true
                                    active: fm.location === "tag:" + modelData.name
                                    onClicked: fm.navigate("tag:" + modelData.name)
                                    onFilesDropped: (urls) => fm.tagPaths(urls, modelData.name)
                                    onRightClicked: { tagSideMenu.tagName = modelData.name; tagSideMenu.popup() }
                                }
                            }
                        }
                    }
                }

                MouseArea { // sidebar resize
                    width: 6
                    anchors.right: parent.right
                    anchors.rightMargin: -3
                    height: parent.height
                    cursorShape: Qt.SizeHorCursor
                    // measured against the window: the handle moves with the edge, so its own
                    // coordinates would feed the movement back in and make it jump
                    property real startX: 0
                    property real startW: 0
                    onPressed: (m) => { startX = mapToItem(null, m.x, 0).x; startW = win.sidebarWidth; win.sidebarLive = startW }
                    onPositionChanged: (m) => {
                        if (pressed) win.sidebarLive = Math.round(Math.max(190, Math.min(420, startW + mapToItem(null, m.x, 0).x - startX)))
                    }
                    onReleased: { fm.setCfg("sidebarWidth", win.sidebarLive); win.sidebarLive = -1 }
                }
            }

            // ==================================================== MAIN COLUMN
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 0

                    // ---------------- content
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 0

                        // ---------------- view area
                        Item {
                            id: viewArea
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true

                            // drop into the current folder (below the item delegates)
                            DropArea {
                                id: viewDrop
                                anchors.fill: parent
                                enabled: fm.isRealDir && fm.searchQuery === ""
                                onEntered: (drag) => {
                                    drag.accepted = drag.hasUrls || win.virtualFormat(drag.formats) !== "" || win.isArkDrag(drag.formats)
                                    if (!drag.hasUrls && win.virtualFormat(drag.formats) !== "" && win.isOutlookDrag(drag.formats))
                                        fm.prepareOutlook()     // get PowerShell and Outlook ready before the drop
                                }
                                onDropped: (drop) => {
                                    if (win.isArkDrag(drop.formats)) win.dropFromArk(drop, fm.location)
                                    else if (drop.hasUrls) win.handleDrop(Ic.urlList(drop.urls), fm.location)
                                    else win.dropVirtual(drop, fm.location)
                                    drop.accept(Qt.CopyAction)
                                }
                            }
                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: 6
                                radius: 10
                                color: "transparent"
                                border.width: 2
                                border.color: win.t.accentBorder
                                visible: viewDrop.containsDrag
                            }

                            GridView {
                                id: grid
                                visible: win.gridMode
                                anchors.fill: parent
                                anchors.leftMargin: 18
                                anchors.rightMargin: 12
                                model: win.gridMode ? files : null
                                readonly property int iconSize: win.zoom
                                readonly property int baseCell: iconSize + 74
                                cellWidth: Math.floor(width / Math.max(1, Math.floor(width / baseCell)))
                                cellHeight: iconSize + 76
                                boundsBehavior: Flickable.StopAtBounds
                                cacheBuffer: 600
                                ScrollBar.vertical: ScrollBar { width: 8; z: 3; policy: ScrollBar.AsNeeded }
                                header: homeHeader
                                footer: Item { width: 1; height: 12 }

                                RubberBand {
                                    view: grid
                                    isGrid: true
                                    onEmptyClicked: { files.clearSelection(); win.focusFiles() }
                                    onEmptyRightClicked: win.openBgMenu()
                                    onStartedPress: win.focusFiles()
                                    onRowClicked: (i, m) => { var e = files.get(i); win.onItemClicked(i, m, e.isDir === true, e.path) }
                                    onRowDoubleClicked: (i) => { if (win.c.singleClick !== true) fm.activate(i) }
                                }

                                delegate: Item {
                                    id: cell
                                    property Item nameItem: cellName
                                    width: grid.cellWidth
                                    height: grid.cellHeight
                                    property var tagColorsList: model.tagColors

                                    Rectangle {
                                        anchors.fill: parent
                                        anchors.margins: 4
                                        radius: 10
                                        color: cellDrop.containsDrag ? win.t.accentSoft
                                             : model.selected ? win.t.accentSoft : (cellMa.containsMouse ? win.t.hover : "transparent")
                                        border.color: cellDrop.containsDrag ? win.t.accent : (model.selected ? win.t.accentBorder : "transparent")
                                        border.width: cellDrop.containsDrag ? 2 : 1
                                    }
                                    FileIcon {
                                        id: cellIcon
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        y: 12
                                        size: grid.iconSize
                                        iconName: model.iconName
                                        url: model.thumb || model.url
                                        isDir: model.isDir
                                        isImage: model.isImage
                                        isPdf: model.isPdf === true && grid.iconSize >= 40
                                        builtin: win.c.builtinFolders === true
                                        opacity: model.isCut ? 0.4 : (model.hidden ? 0.55 : 1)
                                    }
                                    Glyph {
                                        visible: model.starred
                                        d: Ic.star; filled: true; size: 16; color: win.t.star
                                        x: 12; y: 10
                                    }
                                    Row {
                                        spacing: 3
                                        anchors.right: parent.right; anchors.rightMargin: 12; y: 12
                                        Repeater {
                                            model: cell.tagColorsList
                                            delegate: Rectangle { required property var modelData; width: 9; height: 9; radius: 4.5; color: modelData }
                                        }
                                    }
                                    Text {
                                        id: cellName
                                        anchors.top: cellIcon.bottom
                                        anchors.topMargin: 10
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        width: parent.width - 16
                                        text: model.name
                                        color: win.t.text
                                        font.pixelSize: 15
                                        font.weight: Font.Medium
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                        maximumLineCount: model.isDir ? 2 : 1
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        visible: !model.isDir && cellName.lineCount < 2
                                        anchors.top: cellName.bottom
                                        anchors.topMargin: 4
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: model.sizeText
                                        color: win.t.sub
                                        font.pixelSize: 13
                                    }

                                    // drag source
                                    Item {
                                        id: dragProxy
                                        property string uris: ""
                                        width: 1; height: 1
                                        Drag.dragType: Drag.Automatic
                                        Drag.supportedActions: Qt.CopyAction | Qt.MoveAction | Qt.LinkAction
                                        Drag.mimeData: ({ "text/uri-list": dragProxy.uris })
                                        Drag.imageSource: "image://icon/" + (model.isDir ? "folder" : model.iconName)
                                        Drag.hotSpot.x: 24
                                        Drag.hotSpot.y: 24
                                        Drag.active: cellMa.drag.active && !fm.shellDrags
                                        // Windows: Explorer's own drag instead (Office placeholders, Explorer's Move here)
                                        readonly property bool shellDrag: cellMa.drag.active && fm.shellDrags
                                        onShellDragChanged: if (shellDrag) Qt.callLater(win.shellDrag, dragProxy)
                                        Drag.onDragFinished: (action) => { dragProxy.x = 0; dragProxy.y = 0; fm.dragFinished(dragProxy.uris, action) }
                                    }
                                    MouseArea {
                                        id: cellMa
                                        anchors.fill: parent
                                        anchors.margins: 4
                                        hoverEnabled: true
                                        preventStealing: true
                                        drag.target: !Ic.isLocal(model.path) ? null : dragProxy
                                        drag.threshold: 12
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                                        onPressed: (m) => {
                                            if (m.button === Qt.LeftButton) {
                                                // like Dolphin: only the icon and the name grab the file;
                                                // anywhere else in the tile starts a selection box
                                                var p = cellMa.mapToItem(cell, m.x, m.y)
                                                var half = Math.max(cellIcon.shownWidth, cellName.contentWidth) / 2 + 6
                                                var hot = Math.abs(p.x - cell.width / 2) <= half
                                                          && p.y >= cellIcon.y - 4 && p.y <= cellName.y + cellName.contentHeight + 4
                                                if (!hot) { m.accepted = false; return }
                                            }
                                            if (m.button === Qt.LeftButton && !model.selected && !(m.modifiers & (Qt.ControlModifier | Qt.ShiftModifier)))
                                                files.click(index, false, false)
                                            dragProxy.uris = files.selectedUris()
                                        }
                                        onReleased: { dragProxy.x = 0; dragProxy.y = 0 }
                                        onClicked: (m) => win.onItemClicked(index, m, model.isDir, model.path)
                                        onDoubleClicked: (m) => { if (m.button === Qt.LeftButton && win.c.singleClick !== true) fm.activate(index) }
                                    }
                                    DropArea {
                                        id: cellDrop
                                        anchors.fill: parent
                                        enabled: model.isDir && !model.selected && !fm.isTrash && Ic.isLocal(model.path)
                                        keys: ["text/uri-list"]
                                        onDropped: (drop) => { win.handleDrop(Ic.urlList(drop.urls), model.path); drop.accept(Qt.CopyAction) }
                                    }
                                }
                            }

                            ListView {
                                id: list
                                objectName: "detailsList"
                                visible: win.detailsMode
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 12
                                model: win.detailsMode ? files : null
                                boundsBehavior: Flickable.StopAtBounds
                                headerPositioning: ListView.OverlayHeader
                                ScrollBar.vertical: ScrollBar { width: 8; z: 3; policy: ScrollBar.AsNeeded }
                                ScrollBar.horizontal: ScrollBar { height: 8; z: 3; policy: list.rowW > list.width + 0.5 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
                                // column widths: dragged by the header dividers, saved in settings (0 = automatic)
                                // like Dolphin: a divider is the right edge of the column on its left; dragging it
                                // resizes only that column and shifts the ones after it. Size takes what's left.
                                // A column you set keeps its width in a small window too (like Explorer): the
                                // list then scrolls sideways, header and all.
                                property real dragName: -1
                                property real dragDate: -1
                                property real dragType: -1
                                readonly property real minSize: 70
                                readonly property real colDate: Math.round(Math.max(60, dragDate >= 0 ? dragDate : (win.c.colDate > 0 ? win.c.colDate : Math.min(170, width * 0.24, width - 120 - 60 - minSize - 10))))
                                readonly property real colType: Math.round(Math.max(60, dragType >= 0 ? dragType : (win.c.colType > 0 ? win.c.colType : Math.min(190, width * 0.18, width - 120 - colDate - minSize - 10))))
                                readonly property real colName: Math.round(Math.max(120, dragName >= 0 ? dragName : (win.c.colName > 0 ? win.c.colName : width - colDate - colType - 90 - 10)))
                                readonly property real colSize: Math.max(minSize, width - colName - colDate - colType - 10)
                                readonly property real rowW: colName + colDate + colType + colSize + 10
                                contentWidth: rowW
                                flickableDirection: rowW > width + 0.5 ? Flickable.HorizontalAndVerticalFlick : Flickable.VerticalFlick
                                onRowWChanged: if (rowW <= width + 0.5) contentX = 0
                                FontMetrics { id: nameMetrics; font.pixelSize: 14 }
                                FontMetrics { id: colMetrics; font.pixelSize: 13 }
                                function fitColumn(key) {
                                    var role = key === "name" ? "name" : key === "modified" ? "modifiedText" : "mimeComment"
                                    var texts = files.columnTexts(role)
                                    var fm_ = key === "name" ? nameMetrics : colMetrics
                                    var w = 0
                                    for (var i = 0; i < texts.length && i < 5000; i++) w = Math.max(w, fm_.advanceWidth(texts[i]))
                                    // the column's own padding: icon and gaps for Name, padding for the rest
                                    w = Math.ceil(w + (key === "name" ? 60 + 20 : 6 + 16))
                                    // the header label must fit too
                                    var label = key === "name" ? "Name" : key === "modified" ? "Modified" : "Type"
                                    w = Math.max(w, colMetrics.advanceWidth(label) + 40)
                                    // the full width of the text, however small the window: the other columns keep
                                    // their widths and the list scrolls sideways if it no longer fits
                                    var cfgKey = key === "name" ? "colName" : key === "modified" ? "colDate" : "colType"
                                    fm.setCfg("colName", Math.round(colName))
                                    fm.setCfg("colDate", Math.round(colDate))
                                    fm.setCfg("colType", Math.round(colType))
                                    fm.setCfg(cfgKey, Math.max(key === "name" ? 120 : 60, Math.round(w)))
                                }

                                RubberBand {
                                    view: list
                                    isGrid: false
                                    rowHeight: 40
                                    onEmptyClicked: { files.clearSelection(); win.focusFiles() }
                                    onEmptyRightClicked: win.openBgMenu()
                                    onStartedPress: win.focusFiles()
                                    onRowClicked: (i, m) => { var e = files.get(i); win.onItemClicked(i, m, e.isDir === true, e.path) }
                                    onRowDoubleClicked: (i) => { if (win.c.singleClick !== true) fm.activate(i) }
                                }

                                header: Rectangle {
                                    z: 3
                                    width: list.rowW
                                    height: 36
                                    color: win.t.bg
                                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.t.line }
                                    Row {
                                        anchors.fill: parent
                                        Repeater {
                                            model: [
                                                { key: "name", label: "Name" },
                                                { key: "modified", label: "Modified" },
                                                { key: "type", label: "Type" },
                                                { key: "size", label: "Size" }
                                            ]
                                            delegate: Item {
                                                id: headCell
                                                required property var modelData
                                                required property int index
                                                z: 10 - index          // each divider sits above the next cell
                                                readonly property real w: modelData.key === "modified" ? list.colDate
                                                                        : modelData.key === "type" ? list.colType
                                                                        : modelData.key === "size" ? list.colSize
                                                                        : list.colName
                                                width: w
                                                height: 36
                                                Text {
                                                    x: modelData.key === "name" ? 44 : 6
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: modelData.label + (fm.sortKey === modelData.key ? (fm.sortDescending ? "  ↓" : "  ↑") : "")
                                                    color: fm.sortKey === modelData.key ? win.t.text : win.t.sub
                                                    font.pixelSize: 13
                                                    font.weight: Font.DemiBold
                                                }
                                                MouseArea { anchors.fill: parent; onClicked: fm.setSortKey(modelData.key) }
                                                // divider on the right edge of Name / Modified / Type: drag to resize that column,
                                                // double-click to go back to the automatic width
                                                Item {
                                                    visible: modelData.key !== "size"
                                                    x: parent.width - 6; width: 12; height: parent.height; z: 2
                                                    Rectangle {
                                                        anchors.horizontalCenter: parent.horizontalCenter
                                                        anchors.verticalCenter: parent.verticalCenter
                                                        width: divMa.containsMouse || divMa.pressed ? 2 : 1; height: 18
                                                        color: divMa.containsMouse || divMa.pressed ? win.t.accent : win.t.line
                                                    }
                                                    MouseArea {
                                                        id: divMa
                                                        anchors.fill: parent
                                                        hoverEnabled: true
                                                        preventStealing: true
                                                        cursorShape: Qt.SizeHorCursor
                                                        property real startX: 0
                                                        property real startW: 0
                                                        property real maxW: 0
                                                        readonly property string cfgKey: modelData.key === "name" ? "colName" : modelData.key === "modified" ? "colDate" : "colType"
                                                        function setDrag(v) {
                                                            if (modelData.key === "name") list.dragName = v
                                                            else if (modelData.key === "modified") list.dragDate = v
                                                            else list.dragType = v
                                                        }
                                                        onPressed: (m) => {
                                                            startX = mapToItem(list, m.x, 0).x
                                                            startW = headCell.w
                                                            maxW = Math.max(startW + list.colSize - list.minSize, 3000)
                                                            // freeze the columns as they are, so only this one changes
                                                            list.dragName = list.colName; list.dragDate = list.colDate; list.dragType = list.colType
                                                        }
                                                        onPositionChanged: (m) => {
                                                            if (!pressed) return
                                                            var w = startW + (mapToItem(list, m.x, 0).x - startX)
                                                            setDrag(Math.max(modelData.key === "name" ? 120 : 60, Math.min(maxW, w)))
                                                        }
                                                        onReleased: {
                                                            fm.setCfg("colName", Math.round(list.colName))
                                                            fm.setCfg("colDate", Math.round(list.colDate))
                                                            fm.setCfg("colType", Math.round(list.colType))
                                                            list.dragName = -1; list.dragDate = -1; list.dragType = -1
                                                        }
                                                        // double-click: make the column just wide enough for its longest text here
                                                        onDoubleClicked: {
                                                            list.fitColumn(modelData.key)
                                                            list.dragName = -1; list.dragDate = -1; list.dragType = -1
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }

                                delegate: Rectangle {
                                    id: row
                                    property Item nameItem: rowName
                                    width: list.rowW
                                    height: 40
                                    radius: 7
                                    color: rowDrop.containsDrag || model.selected ? win.t.accentSoft : (rowMa.containsMouse ? win.t.hover : "transparent")
                                    border.color: rowDrop.containsDrag ? win.t.accent : "transparent"
                                    Row {
                                        anchors.fill: parent
                                        Item {
                                            width: list.colName
                                            height: parent.height
                                            FileIcon {
                                                x: 8
                                                anchors.verticalCenter: parent.verticalCenter
                                                size: 26
                                                wide: false
                                                iconName: model.iconName
                                                url: model.thumb || model.url
                                                isDir: model.isDir
                                                isImage: model.isImage
                                                isPdf: model.isPdf === true && model.onNetwork !== true   // on a network share small rows keep the quick icon
                                                builtin: win.c.builtinFolders === true
                                                opacity: model.isCut ? 0.4 : (model.hidden ? 0.55 : 1)
                                            }
                                            Text {
                                                id: rowName
                                                x: 44
                                                width: parent.width - 60
                                                anchors.verticalCenter: parent.verticalCenter
                                                anchors.verticalCenterOffset: model.foundIn ? -8 : 0
                                                text: model.name
                                                color: win.t.text
                                                font.pixelSize: 14
                                                elide: Text.ElideMiddle
                                            }
                                            // search results: which folder it's in
                                            Text {
                                                visible: model.foundIn !== ""
                                                x: 44
                                                width: parent.width - 60
                                                anchors.top: rowName.bottom
                                                text: "in " + model.foundIn
                                                color: win.t.dim
                                                font.pixelSize: 11
                                                elide: Text.ElideMiddle
                                            }
                                            Glyph { visible: model.starred; d: Ic.star; filled: true; size: 14; color: win.t.star; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter }
                                        }
                                        Text { width: list.colDate; leftPadding: 6; anchors.verticalCenter: parent.verticalCenter; text: model.modifiedText; color: win.t.sub; font.pixelSize: 13; elide: Text.ElideRight }
                                        Text { width: list.colType; leftPadding: 6; anchors.verticalCenter: parent.verticalCenter; text: model.mimeComment; color: win.t.sub; font.pixelSize: 13; elide: Text.ElideRight }
                                        Text { width: list.colSize; leftPadding: 6; anchors.verticalCenter: parent.verticalCenter; text: model.sizeText; color: win.t.sub; font.pixelSize: 13 }
                                    }
                                    Item {
                                        id: rowDragProxy
                                        property string uris: ""
                                        width: 1; height: 1
                                        Drag.dragType: Drag.Automatic
                                        Drag.supportedActions: Qt.CopyAction | Qt.MoveAction | Qt.LinkAction
                                        Drag.mimeData: ({ "text/uri-list": rowDragProxy.uris })
                                        Drag.imageSource: "image://icon/" + (model.isDir ? "folder" : model.iconName)
                                        Drag.hotSpot.x: 24
                                        Drag.hotSpot.y: 24
                                        Drag.active: rowMa.drag.active && !fm.shellDrags
                                        // Windows: Explorer's own drag instead (Office placeholders, Explorer's Move here)
                                        readonly property bool shellDrag: rowMa.drag.active && fm.shellDrags
                                        onShellDragChanged: if (shellDrag) Qt.callLater(win.shellDrag, rowDragProxy)
                                        Drag.onDragFinished: (action) => { rowDragProxy.x = 0; rowDragProxy.y = 0; fm.dragFinished(rowDragProxy.uris, action) }
                                    }
                                    MouseArea {
                                        id: rowMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        preventStealing: true
                                        drag.target: !Ic.isLocal(model.path) ? null : rowDragProxy
                                        drag.threshold: 12
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                                        onPressed: (m) => {
                                            // only the icon + name grab the file; the rest of the row starts a selection box
                                            if (m.button === Qt.LeftButton && m.x > 44 + rowName.contentWidth + 10) { m.accepted = false; return }
                                            if (m.button === Qt.LeftButton && !model.selected && !(m.modifiers & (Qt.ControlModifier | Qt.ShiftModifier)))
                                                files.click(index, false, false)
                                            rowDragProxy.uris = files.selectedUris()
                                        }
                                        onReleased: { rowDragProxy.x = 0; rowDragProxy.y = 0 }
                                        onClicked: (m) => win.onItemClicked(index, m, model.isDir, model.path)
                                        onDoubleClicked: (m) => { if (m.button === Qt.LeftButton && win.c.singleClick !== true) fm.activate(index) }
                                    }
                                    DropArea {
                                        id: rowDrop
                                        anchors.fill: parent
                                        enabled: model.isDir && !model.selected && !fm.isTrash && Ic.isLocal(model.path)
                                        keys: ["text/uri-list"]
                                        onDropped: (drop) => { win.handleDrop(Ic.urlList(drop.urls), model.path); drop.accept(Qt.CopyAction) }
                                    }
                                }
                            }

                            // ---------------- compact list: small icons and names in columns that fill
                            // top to bottom, then left to right (like File Explorer's List view)
                            GridView {
                                id: compact
                                visible: win.compactMode
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 12
                                anchors.topMargin: 8
                                anchors.bottomMargin: 10
                                model: win.compactMode ? files : null
                                flow: GridView.FlowTopToBottom
                                flickableDirection: Flickable.HorizontalFlick
                                boundsBehavior: Flickable.StopAtBounds
                                cacheBuffer: 800
                                cellHeight: 30
                                // as wide as the longest name in the folder (within limits)
                                cellWidth: Math.max(170, Math.min(440, widest + 52))
                                property real widest: 0
                                FontMetrics { id: compactMetrics; font.pixelSize: 13 }
                                function measure() {
                                    var texts = files.columnTexts("name"), w = 0
                                    for (var i = 0; i < texts.length && i < 5000; i++) w = Math.max(w, compactMetrics.advanceWidth(texts[i]))
                                    widest = Math.ceil(w)
                                }
                                Connections {
                                    target: files
                                    enabled: win.compactMode
                                    function onCountChanged() { Qt.callLater(compact.measure) }
                                }
                                onVisibleChanged: if (visible) measure()
                                ScrollBar.horizontal: ScrollBar { height: 8; z: 3; policy: ScrollBar.AsNeeded }

                                // the mouse wheel scrolls sideways here
                                WheelHandler {
                                    acceptedModifiers: Qt.NoModifier
                                    orientation: Qt.Vertical
                                    onWheel: (w) => {
                                        var maxX = Math.max(compact.originX, compact.originX + compact.contentWidth - compact.width)
                                        compact.contentX = Math.max(compact.originX, Math.min(maxX, compact.contentX - w.angleDelta.y))
                                    }
                                }

                                RubberBand {
                                    view: compact
                                    isGrid: true
                                    columnFlow: true
                                    onEmptyClicked: { files.clearSelection(); win.focusFiles() }
                                    onEmptyRightClicked: win.openBgMenu()
                                    onStartedPress: win.focusFiles()
                                    onRowClicked: (i, m) => { var e = files.get(i); win.onItemClicked(i, m, e.isDir === true, e.path) }
                                    onRowDoubleClicked: (i) => { if (win.c.singleClick !== true) fm.activate(i) }
                                }

                                delegate: Rectangle {
                                    id: crow
                                    property Item nameItem: crowName
                                    width: compact.cellWidth - 6
                                    height: compact.cellHeight - 2
                                    radius: 6
                                    color: crowDrop.containsDrag || model.selected ? win.t.accentSoft : (crowMa.containsMouse ? win.t.hover : "transparent")
                                    border.color: crowDrop.containsDrag ? win.t.accent : "transparent"
                                    FileIcon {
                                        id: crowIcon
                                        x: 6
                                        anchors.verticalCenter: parent.verticalCenter
                                        size: 20
                                        wide: false
                                        iconName: model.iconName
                                        url: model.thumb || model.url
                                        isDir: model.isDir
                                        isImage: model.isImage
                                        isPdf: model.isPdf === true && model.onNetwork !== true   // on a network share small rows keep the quick icon
                                        builtin: win.c.builtinFolders === true
                                        opacity: model.isCut ? 0.4 : (model.hidden ? 0.55 : 1)
                                    }
                                    Text {
                                        id: crowName
                                        x: 34
                                        width: parent.width - x - (model.starred ? 22 : 6)
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: model.name
                                        color: win.t.text
                                        font.pixelSize: 13
                                        elide: Text.ElideMiddle
                                    }
                                    Glyph { visible: model.starred; d: Ic.star; filled: true; size: 13; color: win.t.star; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter }
                                    Item {
                                        id: crowDragProxy
                                        property string uris: ""
                                        width: 1; height: 1
                                        Drag.dragType: Drag.Automatic
                                        Drag.supportedActions: Qt.CopyAction | Qt.MoveAction | Qt.LinkAction
                                        Drag.mimeData: ({ "text/uri-list": crowDragProxy.uris })
                                        Drag.imageSource: "image://icon/" + (model.isDir ? "folder" : model.iconName)
                                        Drag.hotSpot.x: 24
                                        Drag.hotSpot.y: 24
                                        Drag.active: crowMa.drag.active && !fm.shellDrags
                                        // Windows: Explorer's own drag instead (Office placeholders, Explorer's Move here)
                                        readonly property bool shellDrag: crowMa.drag.active && fm.shellDrags
                                        onShellDragChanged: if (shellDrag) Qt.callLater(win.shellDrag, crowDragProxy)
                                        Drag.onDragFinished: (action) => { crowDragProxy.x = 0; crowDragProxy.y = 0; fm.dragFinished(crowDragProxy.uris, action) }
                                    }
                                    MouseArea {
                                        id: crowMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        preventStealing: true
                                        drag.target: !Ic.isLocal(model.path) ? null : crowDragProxy
                                        drag.threshold: 12
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                                        onPressed: (m) => {
                                            // only the icon + name grab the file; past the name starts a selection box
                                            if (m.button === Qt.LeftButton && m.x > crowName.x + crowName.contentWidth + 8) { m.accepted = false; return }
                                            if (m.button === Qt.LeftButton && !model.selected && !(m.modifiers & (Qt.ControlModifier | Qt.ShiftModifier)))
                                                files.click(index, false, false)
                                            crowDragProxy.uris = files.selectedUris()
                                        }
                                        onReleased: { crowDragProxy.x = 0; crowDragProxy.y = 0 }
                                        onClicked: (m) => win.onItemClicked(index, m, model.isDir, model.path)
                                        onDoubleClicked: (m) => { if (m.button === Qt.LeftButton && win.c.singleClick !== true) fm.activate(index) }
                                    }
                                    DropArea {
                                        id: crowDrop
                                        anchors.fill: parent
                                        enabled: model.isDir && !model.selected && !fm.isTrash && Ic.isLocal(model.path)
                                        keys: ["text/uri-list"]
                                        onDropped: (drop) => { win.handleDrop(Ic.urlList(drop.urls), model.path); drop.accept(Qt.CopyAction) }
                                    }
                                }
                            }

                            // Ctrl + mouse wheel = bigger / smaller icons (plain wheel still scrolls)
                            MouseArea {
                                anchors.fill: parent
                                z: 60
                                acceptedButtons: Qt.NoButton
                                property real acc: 0
                                onWheel: (w) => {
                                    if (!(w.modifiers & Qt.ControlModifier)) { w.accepted = false; return }
                                    w.accepted = true
                                    acc += (w.angleDelta.y !== 0 ? w.angleDelta.y : w.angleDelta.x) / 120 * 8
                                    var step = acc > 0 ? Math.floor(acc) : Math.ceil(acc)
                                    if (step === 0) return
                                    acc -= step
                                    if (!win.gridMode) {
                                        if (step > 0) fm.setView("viewMode", "grid")
                                        return
                                    }
                                    var z = win.zoom + step
                                    if (z < 40) {           // smaller than the smallest size: switch to the list view
                                        win.zoomLive = -1
                                        fm.setView("zoom", 40)
                                        fm.setView("viewMode", "list")
                                        return
                                    }
                                    win.zoomLive = Math.min(160, z)
                                    zoomSave.restart()
                                }
                                Timer {
                                    id: zoomSave
                                    interval: 400
                                    onTriggered: if (win.zoomLive > 0) { fm.setView("zoom", win.zoomLive); win.zoomLive = -1 }
                                }
                            }

                            Column {
                                anchors.centerIn: parent
                                anchors.verticalCenterOffset: fm.isHome && win.gridMode && win.c.showQuickAccess === true ? 120 : 0
                                spacing: 12
                                visible: files.count === 0
                                Glyph {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    d: fm.searching ? Ic.search
                                     : fm.isTrash ? Ic.trash
                                     : fm.location === "starred:" ? Ic.star
                                     : fm.location.indexOf("network:") === 0 ? Ic.network : Ic.max
                                    size: 56; stroke: 1.2; color: win.t.dim
                                }
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: fm.searching ? (fm.location.indexOf("network:") === 0 ? "Looking for computers on your network…" : "Searching…") : fm.listing ? "Loading…" : fm.emptyText
                                    color: win.t.sub
                                    font.pixelSize: 15
                                }
                            }
                        }

                        // ---------------- status bar
                        Item {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 46
                            Rectangle { width: parent.width; height: 1; color: win.t.line }
                            Row {
                                x: 18
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 14
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: win.t.text
                                    font.pixelSize: 14
                                    text: files.selectedCount > 0
                                          ? files.selectedCount + " of " + files.count + " selected" + (files.selectedSizeText !== "" ? "  •  " + files.selectedSizeText : "")
                                          : files.count + (files.count === 1 ? " item" : " items") + (fm.searching ? "  •  searching…" : "")
                                }
                                Row {
                                    visible: fm.busy
                                    spacing: 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    Text { text: fm.opText; color: win.t.sub; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                                    Rectangle {
                                        width: 140; height: 5; radius: 2.5
                                        anchors.verticalCenter: parent.verticalCenter
                                        color: win.t.track
                                        Rectangle { width: parent.width * fm.progress; height: parent.height; radius: 2.5; color: win.t.accent }
                                    }
                                }
                            }
                            Row {
                                anchors.right: parent.right
                                anchors.rightMargin: 14
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 10
                                Text { text: "—"; color: win.t.sub; anchors.verticalCenter: parent.verticalCenter; visible: win.gridMode }
                                Slider {
                                    id: zoomSlider
                                    visible: win.gridMode
                                    width: 150
                                    anchors.verticalCenter: parent.verticalCenter
                                    from: 40; to: 160; stepSize: 4
                                    value: win.zoom
                                    onMoved: win.zoomLive = Math.round(value)
                                    onPressedChanged: if (!pressed && win.zoomLive > 0) { fm.setView("zoom", win.zoomLive); win.zoomLive = -1 }
                                    background: Rectangle {
                                        x: zoomSlider.leftPadding
                                        y: zoomSlider.topPadding + zoomSlider.availableHeight / 2 - height / 2
                                        width: zoomSlider.availableWidth; height: 4; radius: 2
                                        color: win.t.track
                                        Rectangle { width: zoomSlider.visualPosition * parent.width; height: parent.height; radius: 2; color: win.t.accent }
                                    }
                                    handle: Rectangle {
                                        x: zoomSlider.leftPadding + zoomSlider.visualPosition * (zoomSlider.availableWidth - width)
                                        y: zoomSlider.topPadding + zoomSlider.availableHeight / 2 - height / 2
                                        width: 16; height: 16; radius: 8
                                        color: win.t.accent
                                        border.color: "white"; border.width: 2
                                    }
                                }
                                Repeater {
                                    model: [{ v: "grid", tip: "Grid (Ctrl+1)" }, { v: "list", tip: "Details (Ctrl+2)" }, { v: "compact", tip: "Compact list (Ctrl+3)" }]
                                    delegate: IconBtn {
                                        required property var modelData
                                        glyph: win.viewGlyph(modelData.v)
                                        glyphSize: 18
                                        implicitWidth: 32
                                        active: modelData.v === "grid" ? win.gridMode : modelData.v === "compact" ? win.compactMode : win.detailsMode
                                        tip: modelData.tip
                                        onClicked: fm.setView("viewMode", modelData.v)
                                    }
                                }
                                IconBtn {
                                    glyph: Ic.info
                                    glyphSize: 18
                                    active: win.c.showDetails === true
                                    tip: "Details pane (F11)"
                                    onClicked: fm.setCfg("showDetails", !win.c.showDetails)
                                }
                            }
                        }
                    }

                    // ==================================================== DETAILS PANE
                    Rectangle {
                        id: detailsPane
                        visible: win.c.showDetails === true
                        Layout.preferredWidth: 340
                        Layout.fillHeight: true
                        color: win.t.panel
                        bottomRightRadius: Math.max(0, win.cornerRadius - 1)
                        Rectangle { width: 1; height: parent.height; color: win.t.line }
                        property var d: fm.details
                        readonly property bool has: d !== undefined && d !== null && d.path !== undefined
                        readonly property bool local: has && d.isRemote !== true

                        Text {
                            visible: !detailsPane.has
                            anchors.centerIn: parent
                            text: "Select a file to see details"
                            color: win.t.sub
                            font.pixelSize: 14
                        }

                        ColumnLayout {
                            visible: detailsPane.has
                            anchors.fill: parent
                            anchors.margins: 18
                            anchors.topMargin: 14
                            spacing: 0

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 206
                                radius: 12
                                color: win.t.card
                                FileIcon {
                                    visible: !(detailsPane.d.isImage === true) && !(detailsPane.d.isPdf === true && pdfPrev.status === Image.Ready && pdfPrev.implicitWidth > 1)
                                    anchors.centerIn: parent
                                    size: 128
                                    iconName: detailsPane.d.iconName || "text-x-generic"
                                    isDir: detailsPane.d.isDir === true
                                    isImage: false
                                    builtin: win.c.builtinFolders === true
                                }
                                RoundImage {
                                    visible: detailsPane.d.isImage === true
                                    anchors.fill: parent
                                    anchors.margins: 12
                                    fit: true
                                    radius: 8
                                    source: detailsPane.d.isImage === true ? (detailsPane.d.thumb || detailsPane.d.url) : ""
                                    sourceSize: Qt.size(700, 480)
                                }
                                Image {                      // a PDF's first page
                                    id: pdfPrev
                                    visible: detailsPane.d.isPdf === true && status === Image.Ready && implicitWidth > 1
                                    anchors.fill: parent
                                    anchors.margins: 12
                                    fillMode: Image.PreserveAspectFit
                                    asynchronous: true
                                    source: detailsPane.d.isPdf === true ? (detailsPane.d.thumb || "") : ""
                                    sourceSize.width: 480
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.topMargin: 22
                                Text {
                                    Layout.fillWidth: true
                                    text: detailsPane.d.name || ""
                                    color: win.t.text
                                    font.pixelSize: 22
                                    font.weight: Font.DemiBold
                                    elide: Text.ElideMiddle
                                }
                                Glyph {
                                    d: Ic.star
                                    filled: detailsPane.d.starred === true
                                    size: 22
                                    color: detailsPane.d.starred === true ? win.t.star : win.t.sub
                                    visible: !fm.isTrash
                                    MouseArea {
                                        anchors.fill: parent; anchors.margins: -6
                                        onClicked: {
                                            if (!detailsPane.d.isCurrentFolder) files.selectPath(detailsPane.d.path)
                                            fm.toggleStarSelected()
                                        }
                                    }
                                }
                            }
                            Text {
                                Layout.topMargin: 6
                                text: detailsPane.d.typeLine || ""
                                color: win.t.sub
                                font.pixelSize: 15
                            }
                            Rectangle { Layout.fillWidth: true; Layout.topMargin: 18; Layout.bottomMargin: 14; Layout.preferredHeight: 1; color: win.t.line }

                            GridLayout {
                                Layout.fillWidth: true
                                columns: 2
                                columnSpacing: 18
                                rowSpacing: 14
                                Text { text: fm.isTrash ? "From" : "Location"; color: win.t.sub; font.pixelSize: 15; Layout.preferredWidth: 110 }
                                Text {
                                    Layout.fillWidth: true
                                    text: detailsPane.d.location || ""
                                    color: locMa.containsMouse ? win.t.accentText : win.t.text
                                    font.pixelSize: 15
                                    elide: Text.ElideMiddle
                                    MouseArea { id: locMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                                onClicked: if (!fm.isTrash && detailsPane.d.locationPath) fm.showInFolder(detailsPane.d.path) }
                                }
                                Text { visible: detailsPane.local; text: fm.isTrash ? "Deleted" : "Modified"; color: win.t.sub; font.pixelSize: 15 }
                                Text { visible: detailsPane.local; text: detailsPane.d.modifiedText || ""; color: win.t.text; font.pixelSize: 15; Layout.fillWidth: true; elide: Text.ElideRight }
                                Text { visible: detailsPane.local; text: "Created"; color: win.t.sub; font.pixelSize: 15 }
                                Text { visible: detailsPane.local; text: detailsPane.d.createdText || "—"; color: win.t.text; font.pixelSize: 15; Layout.fillWidth: true; elide: Text.ElideRight }
                                Text { visible: (detailsPane.d.dimensions || "") !== ""; text: "Dimensions"; color: win.t.sub; font.pixelSize: 15 }
                                Text { visible: (detailsPane.d.dimensions || "") !== ""; text: detailsPane.d.dimensions || ""; color: win.t.text; font.pixelSize: 15 }
                                Text { visible: detailsPane.d.isDir === true; text: "Contains"; color: win.t.sub; font.pixelSize: 15 }
                                Text { visible: detailsPane.d.isDir === true; text: detailsPane.d.contains || ""; color: win.t.text; font.pixelSize: 15 }
                                Text { visible: !fm.isTrash && detailsPane.local; text: "Tags"; color: win.t.sub; font.pixelSize: 15; Layout.alignment: Qt.AlignTop; Layout.topMargin: 6 }
                                Flow {
                                    visible: !fm.isTrash && detailsPane.local
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Repeater {
                                        model: detailsPane.d.tags || []
                                        delegate: Rectangle {
                                            required property var modelData
                                            height: 30
                                            width: chipText.implicitWidth + 26
                                            radius: 15
                                            color: "transparent"
                                            border.color: modelData.color
                                            Rectangle { anchors.fill: parent; radius: 15; color: modelData.color; opacity: 0.35 }
                                            Text { id: chipText; anchors.centerIn: parent; text: modelData.name; color: win.t.text; font.pixelSize: 14 }
                                            MouseArea { anchors.fill: parent; onClicked: fm.navigate("tag:" + modelData.name) }
                                        }
                                    }
                                    Rectangle {
                                        width: 30; height: 30; radius: 15
                                        color: addTagMa.containsMouse ? win.t.press : win.t.hover
                                        Glyph { anchors.centerIn: parent; d: Ic.plus; size: 16 }
                                        MouseArea { id: addTagMa; anchors.fill: parent; hoverEnabled: true; onClicked: { tagPopup.path = detailsPane.d.path; tagPopup.open() } }
                                    }
                                }
                            }

                            Item { Layout.fillHeight: true; Layout.minimumHeight: 12 }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                GButton {
                                    Layout.fillWidth: true
                                    visible: !fm.isTrash
                                    accent: true
                                    glyph: detailsPane.d.isCurrentFolder ? Ic.terminal : (detailsPane.d.isDir ? Ic.max : Ic.image)
                                    text: detailsPane.d.isCurrentFolder ? "Open Terminal Here" : "Open"
                                    onClicked: detailsPane.d.isCurrentFolder ? fm.openTerminal(detailsPane.d.path) : fm.openPath(detailsPane.d.path)
                                }
                                GButton {
                                    Layout.fillWidth: true
                                    visible: !fm.isTrash && detailsPane.d.isArchive === true
                                    glyph: Ic.download
                                    text: "Extract Here"
                                    enabled: !fm.busy
                                    onClicked: fm.extractPath(detailsPane.d.path, "here")
                                }
                                GButton {
                                    id: owButton
                                    Layout.fillWidth: true
                                    visible: !fm.isTrash && detailsPane.local
                                    text: "Open with"
                                    chevron: true
                                    onClicked: {
                                        win.menuPath = detailsPane.d.path
                                        win.owApps = fm.appsFor(detailsPane.d.path)
                                        owMenu.popup(owButton, 0, owButton.height + 4)
                                    }
                                }
                                GButton {
                                    id: shareButton
                                    Layout.fillWidth: true
                                    visible: !fm.isTrash && detailsPane.local
                                    text: "Share"
                                    glyph: Ic.share
                                    onClicked: { win.menuPath = detailsPane.d.path; shareMenu.popup(shareButton, 0, shareButton.height + 4) }
                                }
                                GButton {
                                    Layout.fillWidth: true
                                    visible: fm.isTrash
                                    accent: true
                                    text: "Restore"
                                    glyph: Ic.refresh
                                    enabled: files.selectedCount > 0
                                    onClicked: fm.restoreSelected()
                                }
                                GButton {
                                    Layout.fillWidth: true
                                    visible: fm.isTrash
                                    text: "Restore To…"
                                    glyph: Ic.folderOpen
                                    enabled: files.selectedCount > 0
                                    onClicked: restoreToDialog.open()
                                }
                                GButton {
                                    Layout.fillWidth: true
                                    visible: detailsPane.local
                                    text: "Properties"
                                    glyph: Ic.info
                                    onClicked: win.showProperties(detailsPane.d.path)
                                }
                            }
                        }
                    }
                }
            }
        }
        }

        // ------------------------------------------------------------ resize edges (frameless)
        Repeater {
            model: win.framed ? [
                { e: Qt.LeftEdge, x: 0, y: 8, w: 6, h: -16, c: Qt.SizeHorCursor },
                { e: Qt.RightEdge, x: -6, y: 8, w: 6, h: -16, c: Qt.SizeHorCursor },
                { e: Qt.TopEdge, x: 8, y: 0, w: -16, h: 5, c: Qt.SizeVerCursor },
                { e: Qt.BottomEdge, x: 8, y: -6, w: -16, h: 6, c: Qt.SizeVerCursor },
                { e: Qt.LeftEdge | Qt.TopEdge, x: 0, y: 0, w: 10, h: 10, c: Qt.SizeFDiagCursor },
                { e: Qt.RightEdge | Qt.BottomEdge, x: -10, y: -10, w: 10, h: 10, c: Qt.SizeFDiagCursor },
                { e: Qt.RightEdge | Qt.TopEdge, x: -10, y: 0, w: 10, h: 10, c: Qt.SizeBDiagCursor },
                { e: Qt.LeftEdge | Qt.BottomEdge, x: 0, y: -10, w: 10, h: 10, c: Qt.SizeBDiagCursor }
            ] : []
            delegate: MouseArea {
                required property var modelData
                x: modelData.x < 0 ? frame.width + modelData.x : modelData.x
                y: modelData.y < 0 ? frame.height + modelData.y : modelData.y
                width: modelData.w <= 0 ? frame.width + modelData.w : modelData.w
                height: modelData.h <= 0 ? frame.height + modelData.h : modelData.h
                cursorShape: modelData.c
                onPressed: win.startSystemResize(modelData.e)
            }
        }

        // ------------------------------------------------------------ type-to-jump
        Item {
            id: keyCatcher
            focus: true
            property string buffer: ""
            property bool miss: false
            Keys.onPressed: (e) => {
                if (win.handleKey(e)) { e.accepted = true; return }
                if (e.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)) return
                var ch = e.text
                if (!ch || ch.length !== 1 || ch.charCodeAt(0) < 32 || ch.charCodeAt(0) === 127) return
                if (ch === " " && buffer === "") return
                buffer += ch
                typeTimer.restart()
                miss = files.findPrefix(buffer) < 0
                e.accepted = true
            }
            Timer { id: typeTimer; interval: 1000; onTriggered: keyCatcher.buffer = "" }
        }
        Rectangle {
            visible: keyCatcher.buffer !== ""
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.rightMargin: (win.c.showDetails === true ? 360 : 20)
            anchors.bottomMargin: 60
            width: hintText.implicitWidth + 28
            height: 34
            radius: 17
            color: win.t.toast
            border.color: keyCatcher.miss ? win.t.danger : win.t.accent
            Text { id: hintText; anchors.centerIn: parent; text: keyCatcher.buffer; color: win.t.text; font.pixelSize: 15 }
        }

        // ------------------------------------------------------------ toast
        Rectangle {
            id: toastBox
            property bool error: false
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 64
            width: toastText.implicitWidth + 36
            height: 40
            radius: 20
            color: error ? "#5a2329" : win.t.toast
            border.color: error ? win.t.danger : win.t.border
            opacity: 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 180 } }
            Text { id: toastText; anchors.centerIn: parent; color: toastBox.error ? "white" : win.t.text; font.pixelSize: 14 }
            Timer { id: toastTimer; interval: 3500; onTriggered: toastBox.opacity = 0 }
        }
    }

    // ------------------------------------------------------------ home header (quick access)
    Component {
        id: homeHeader
        Item {
            readonly property bool show: fm.isHome && win.c.showQuickAccess === true
            width: grid.width
            height: show ? qaCol.implicitHeight + 8 : 0
            visible: show
            Column {
                id: qaCol
                width: parent.width - 6
                spacing: 14
                Text { text: "Quick access"; color: win.t.text; font.pixelSize: 20; font.weight: Font.DemiBold; topPadding: 2 }
                Row {
                    id: qaRow
                    spacing: 18
                    width: parent.width
                    readonly property int n: Math.max(1, fm.quickAccess.length)
                    readonly property real cardW: Math.min(230, (width - spacing * (n - 1)) / n)
                    Repeater {
                        model: fm.quickAccess
                        delegate: Rectangle {
                            id: card
                            required property var modelData
                            width: qaRow.cardW
                            height: 148
                            radius: 10
                            clip: true
                            readonly property var tint: win.t.tints[modelData.key] || [win.t.card, win.t.card]
                            gradient: Gradient {
                                GradientStop { position: 0; color: card.tint[0] }
                                GradientStop { position: 1; color: card.tint[1] }
                            }
                            border.color: cardDrop.containsDrag ? win.t.accent : (cardMa.containsMouse ? win.t.press : win.t.border)
                            border.width: cardDrop.containsDrag ? 2 : 1
                            RoundImage {
                                visible: card.modelData.image !== ""
                                width: parent.width; height: 78
                                radius: 10
                                source: card.modelData.image
                                sourceSize: Qt.size(480, 200)
                            }
                            Item {
                                visible: card.modelData.image === ""
                                x: 20; y: 18; width: 48; height: 48
                                Rectangle {
                                    visible: card.modelData.key === "VIDEOS"
                                    anchors.centerIn: parent
                                    width: 44; height: 44; radius: 22
                                    color: "#6d5cf5"
                                    Glyph { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1; d: Ic.play; filled: true; size: 26; color: "white" }
                                }
                                Glyph {
                                    visible: card.modelData.key !== "VIDEOS"
                                    anchors.centerIn: parent
                                    size: 46
                                    stroke: 2.2
                                    d: card.modelData.key === "MUSIC" ? Ic.music
                                     : card.modelData.key === "DOWNLOAD" ? Ic.download
                                     : card.modelData.key === "DOCUMENTS" ? Ic.doc : Ic.image
                                    color: card.modelData.key === "DOWNLOAD" ? "#22b8a0" : "#4a90f5"
                                }
                            }
                            Column {
                                x: 18
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: 16
                                spacing: 6
                                Text { text: card.modelData.name; color: win.t.text; font.pixelSize: 16; font.weight: Font.DemiBold }
                                Text { text: card.modelData.rel; color: win.t.sub; font.pixelSize: 14 }
                            }
                            MouseArea { id: cardMa; anchors.fill: parent; hoverEnabled: true; onClicked: fm.navigate(card.modelData.path) }
                            DropArea {
                                id: cardDrop
                                anchors.fill: parent
                                keys: ["text/uri-list"]
                                onDropped: (drop) => { win.handleDrop(Ic.urlList(drop.urls), card.modelData.path); drop.accept(Qt.CopyAction) }
                            }
                        }
                    }
                }
                Text { text: "Your files"; color: win.t.text; font.pixelSize: 20; font.weight: Font.DemiBold; topPadding: 20; bottomPadding: 2 }
            }
        }
    }

    // ------------------------------------------------------------ menus

    GMenu {
        id: itemMenu
        objectName: "itemMenu"
        GMenuItem { glyph: Ic.folderOpen; text: win.menuPaths.length > 1 ? "Open " + win.menuPaths.length + " items" : "Open"; onTriggered: fm.openSelected() }
        GMenuItem {
            glyph: Ic.folderOpen
            text: fm.isWindows ? "Open in File Explorer" : "Open in Dolphin"
            visible: win.menuEntry.isDir === true && win.menuPaths.length === 1 && Ic.isLocal(win.menuPath)
            onTriggered: fm.openInDolphin(win.menuPath)
        }
        GMenuItem {
            glyph: Ic.newTab
            text: win.menuPaths.length > 1 ? "Open in New Tabs" : "Open in New Tab"
            visible: win.menuEntry.isDir === true && win.menuPaths.length <= 10
            onTriggered: win.menuPaths.forEach(p => fm.openTab(p, false))
        }
        GMenuItem {
            glyph: Ic.newTab
            text: "Open in New Window"
            visible: win.menuEntry.isDir === true && win.menuPaths.length === 1
            onTriggered: fm.openInNewWindow(win.menuPath)
        }
        GMenu {
            id: owSub
            title: "Open With"
            glyph: Ic.openWith
            enabled: win.menuPaths.length === 1
            Instantiator {
                model: win.owApps
                delegate: GMenuItem {
                    required property var modelData
                    text: modelData.name
                    themeIcon: modelData.icon
                    onTriggered: fm.openWith(modelData.id, win.menuPath)
                }
                onObjectAdded: (index, object) => owSub.insertItem(index, object)
                onObjectRemoved: (index, object) => owSub.removeItem(object)
            }
        }
        GMenuItem { glyph: Ic.terminal; text: "Run in Terminal"; visible: win.menuPaths.length === 1 && win.menuRunnable; onTriggered: fm.runInTerminal(win.menuPath) }
        GMenuItem {
            glyph: Ic.terminal
            text: win.menuEntry.isDir === true ? "Open Terminal Here" : "Open Terminal in Folder"
            visible: win.menuPaths.length === 1 && Ic.isLocal(win.menuPath)
            onTriggered: fm.openTerminal(win.menuPath)
        }
        GMenuItem { glyph: Ic.folderOpen; text: "Show in Folder"; visible: !fm.isRealDir || fm.searchQuery !== ""; onTriggered: fm.showInFolder(win.menuPath) }
        GSep { id: itemCtxAnchor; visible: win.ctxMain.length + win.ctxMenus.main.length > 0 }
        Instantiator {
            model: win.ctxMain
            delegate: GMenuItem {
                required property var modelData
                text: modelData.name
                glyph: modelData.custom ? Ic.terminal : ""
                themeIcon: modelData.custom ? "" : (modelData.icon || "")
                onTriggered: fm.runContextAction(modelData.id, win.ctxPaths)
            }
            onObjectAdded: (index, object) => itemMenu.insertItem(win.menuIndexOf(itemMenu, itemCtxAnchor) + 1 + index, object)
            onObjectRemoved: (index, object) => itemMenu.removeItem(object)
        }
        Instantiator {          // apps' whole submenus, after the single entries
            model: win.ctxMenus.main
            delegate: ActionMenu {
                required property var modelData
                pinnedMenu: true
                title: modelData.name
                themeIcon: modelData.icon || ""
                paths: win.ctxPaths
                nodes: modelData.items
                Component.onCompleted: fill()
            }
            onObjectAdded: (index, object) => itemMenu.insertMenu(win.menuPlace(itemMenu, moreOptions), object)
            onObjectRemoved: (index, object) => itemMenu.takeMenu(win.menuPlace(itemMenu, object))
        }
        MoreOptionsMenu { id: moreOptions; objectName: "moreOptions"; actions: win.ctxActions; menus: win.ctxMenus; paths: win.ctxPaths; onEditRequested: settingsDialog.openPage(7) }
        GSep {}
        GMenuItem {
            visible: win.menuZip !== ""
            glyph: Ic.compress
            text: "Compress to “" + win.menuZip + "”"
            keys: win.shortcutOf("compressZip")
            onTriggered: fm.compressPaths(win.menuPaths, "zip")
        }
        GMenuItem {
            visible: win.menuPdfs > 0
            glyph: Ic.pdf
            text: (win.menuPdfs > 1 ? "Merge into “" : "Convert to “") + win.menuPdfName + "”"
            keys: win.shortcutOf("mergePdf")
            onTriggered: fm.mergeToPdf(win.menuPaths)
        }
        GMenu {
            id: compressSub
            title: "Compress To"
            glyph: Ic.compress
            enabled: win.menuZip !== ""
            readonly property string stem: win.menuZip.replace(/\.zip$/, "")
            GMenuItem { glyph: Ic.compress; text: compressSub.stem + ".zip"; onTriggered: fm.compressPaths(win.menuPaths, "zip") }
            GMenuItem { glyph: Ic.compress; text: compressSub.stem + ".tar.gz"; onTriggered: fm.compressPaths(win.menuPaths, "tar.gz") }
            GMenuItem { glyph: Ic.compress; text: compressSub.stem + ".tar.xz"; onTriggered: fm.compressPaths(win.menuPaths, "tar.xz") }
            GMenuItem { glyph: Ic.compress; text: compressSub.stem + ".7z"; visible: fm.has7z; onTriggered: fm.compressPaths(win.menuPaths, "7z") }
        }
        GMenuItem {
            visible: win.menuArchives > 0
            glyph: Ic.extract
            text: win.menuArchives > 1 ? "Extract " + win.menuArchives + " Archives Here" : "Extract Here"
            onTriggered: fm.extractSelected("here")
        }
        GMenuItem {
            visible: win.menuArchives > 0
            glyph: Ic.newFolder
            text: win.menuArchives > 1 ? "Extract Each to Its Own Folder" : "Extract to “" + fm.archiveStem(win.menuPath) + "/”"
            onTriggered: fm.extractSelected("folder")
        }
        GMenuItem {
            visible: win.menuArchives > 0
            glyph: Ic.trash
            text: win.menuArchives > 1 ? "Extract Here and Delete Archives" : "Extract Here and Delete Archive"
            onTriggered: fm.extractSelected("here+trash")
        }
        GSep {}
        GMenuItem { glyph: Ic.cut; text: "Cut"; onTriggered: fm.copySelected(true) }
        GMenuItem { glyph: Ic.copy; text: "Copy"; onTriggered: fm.copySelected(false) }
        GMenuItem { glyph: Ic.link; text: "Copy Path"; onTriggered: fm.copyText(win.menuPaths.join("\n")) }
        GSep {}
        GMenuItem { glyph: Ic.rename; text: win.menuPaths.length > 1 ? "Rename " + win.menuPaths.length + " Items…" : "Rename…"; onTriggered: win.renameSelected() }
        GMenuItem { glyph: Ic.star; text: win.menuEntry.starred === true ? "Remove from Starred" : "Add to Starred"; onTriggered: fm.toggleStarSelected() }
        GMenuItem {
            visible: win.menuEntry.isDir === true
            glyph: Ic.pin
            text: fm.pinned.length >= 0 && fm.isPinned(win.menuPath) ? "Remove from Places" : "Add to Places"
            onTriggered: fm.isPinned(win.menuPath) ? fm.unpin(win.menuPath) : fm.pinPaths(win.menuPaths)
        }
        GMenu {
            id: tagSub
            title: "Tags"
            glyph: Ic.tag
            Instantiator {
                model: fm.tags
                delegate: GMenuItem {
                    required property var modelData
                    text: modelData.name
                    checkable: true
                    checked: win.menuTags.indexOf(modelData.name) >= 0
                    onTriggered: fm.toggleTag(win.menuPath, modelData.name)
                }
                onObjectAdded: (index, object) => tagSub.insertItem(index, object)
                onObjectRemoved: (index, object) => tagSub.removeItem(object)
            }
        }
        GSep {}
        GMenuItem { glyph: Ic.trash; text: ("Move to Trash").replace(/Trash/g, fm.trashName); onTriggered: fm.trashSelected() }
        GMenuItem {
            glyph: Ic.deleteForever
            danger: true
            text: "Delete Permanently…"
            onTriggered: win.confirm("Delete permanently?", (win.menuPaths.length === 1 ? "“" + win.menuEntry.name + "”" : win.menuPaths.length + " items") + " will be deleted and can't be recovered.", "Delete", () => fm.deleteSelected())
        }
        GSep {}
        GMenuItem { glyph: Ic.info; text: "Properties"; onTriggered: win.showProperties(win.menuPath) }
    }

    GMenu {
        id: trashMenu
        GMenuItem { glyph: Ic.undo; text: "Restore"; onTriggered: fm.restoreSelected() }
        GMenuItem { glyph: Ic.folderOpen; text: "Restore To…"; onTriggered: restoreToDialog.open() }
        GMenuItem {
            glyph: Ic.deleteForever
            danger: true
            text: "Delete Permanently…"
            onTriggered: win.confirm("Delete permanently?", win.menuPaths.length + " item(s) will be deleted and can't be recovered.", "Delete", () => fm.deleteSelected())
        }
        GSep {}
        GMenuItem { glyph: Ic.info; text: "Properties"; onTriggered: win.showProperties(win.menuPath) }
    }

    // shared "Sort By" / "View" entries for the empty-space menu and the title-bar filter menu
    component SortMenu: GMenu {
        title: "Sort By"
        glyph: Ic.sort
        GMenuItem { text: "Name"; checkable: true; checked: fm.sortKey === "name"; onTriggered: fm.setSortKey("name") }
        GMenuItem { text: "Date Modified"; checkable: true; checked: fm.sortKey === "modified"; onTriggered: fm.setSortKey("modified") }
        GMenuItem { text: "Size"; checkable: true; checked: fm.sortKey === "size"; onTriggered: fm.setSortKey("size") }
        GMenuItem { text: "Type"; checkable: true; checked: fm.sortKey === "type"; onTriggered: fm.setSortKey("type") }
        GSep {}
        GMenuItem { text: "Ascending"; checkable: true; checked: !fm.sortDescending; onTriggered: if (fm.sortDescending) fm.setSortKey(fm.sortKey) }
        GMenuItem { text: "Descending"; checkable: true; checked: fm.sortDescending; onTriggered: if (!fm.sortDescending) fm.setSortKey(fm.sortKey) }
        GSep {}
        GMenuItem { text: "Folders on Top"; checkable: true; checked: fm.cfg.foldersFirst === true; onTriggered: fm.setCfg("foldersFirst", !fm.cfg.foldersFirst) }
    }
    component ViewMenu: GMenu {
        title: "View"
        glyph: Ic.view
        GMenuItem { glyph: Ic.grid; text: "Grid"; checkable: true; checked: win.gridMode; onTriggered: fm.setView("viewMode", "grid") }
        GMenuItem { glyph: Ic.list; text: "Details"; checkable: true; checked: fm.view.viewMode === "list"; onTriggered: fm.setView("viewMode", "list") }
        GMenuItem { glyph: Ic.compact; text: "Compact List"; checkable: true; checked: fm.view.viewMode === "compact"; onTriggered: fm.setView("viewMode", "compact") }
        GSep {}
        GMenuItem { text: "Small Icons"; checkable: true; checked: fm.view.zoom <= 56; onTriggered: { fm.setView("viewMode", "grid"); fm.setView("zoom", 48) } }
        GMenuItem { text: "Medium Icons"; checkable: true; checked: fm.view.zoom > 56 && fm.view.zoom <= 84; onTriggered: { fm.setView("viewMode", "grid"); fm.setView("zoom", 72) } }
        GMenuItem { text: "Large Icons"; checkable: true; checked: fm.view.zoom > 84 && fm.view.zoom <= 116; onTriggered: { fm.setView("viewMode", "grid"); fm.setView("zoom", 100) } }
        GMenuItem { text: "Huge Icons"; checkable: true; checked: fm.view.zoom > 116; onTriggered: { fm.setView("viewMode", "grid"); fm.setView("zoom", 136) } }
    }

    SortMenu { id: sortPopup }

    GMenu {
        id: bgMenu
        objectName: "bgMenu"
        GMenuItem { glyph: Ic.newFolder; text: "New Folder"; onTriggered: fm.newFolder() }
        GMenuItem { glyph: Ic.newFile; text: "New Text File"; onTriggered: fm.newFile() }
        GSep {}
        GMenuItem { glyph: Ic.paste; text: "Paste"; enabled: fm.canPaste; onTriggered: fm.paste() }
        GMenuItem { glyph: Ic.selectAll; text: "Select All"; onTriggered: files.selectAll() }
        GMenuItem { visible: fm.undoRenameCount > 0; glyph: Ic.undo; text: "Undo Rename of " + fm.undoRenameCount + (fm.undoRenameCount === 1 ? " Item" : " Items"); onTriggered: fm.undoBulkRename() }
        GSep { id: bgCtxAnchor; visible: win.ctxMain.length + win.ctxMenus.main.length > 0 }
        Instantiator {
            model: win.ctxMain
            delegate: GMenuItem {
                required property var modelData
                text: modelData.name
                glyph: modelData.custom ? Ic.terminal : ""
                themeIcon: modelData.custom ? "" : (modelData.icon || "")
                onTriggered: fm.runContextAction(modelData.id, win.ctxPaths)
            }
            onObjectAdded: (index, object) => bgMenu.insertItem(win.menuIndexOf(bgMenu, bgCtxAnchor) + 1 + index, object)
            onObjectRemoved: (index, object) => bgMenu.removeItem(object)
        }
        Instantiator {          // apps' whole submenus, after the single entries
            model: win.ctxMenus.main
            delegate: ActionMenu {
                required property var modelData
                pinnedMenu: true
                title: modelData.name
                themeIcon: modelData.icon || ""
                paths: win.ctxPaths
                nodes: modelData.items
                Component.onCompleted: fill()
            }
            onObjectAdded: (index, object) => bgMenu.insertMenu(win.menuPlace(bgMenu, moreOptionsBg), object)
            onObjectRemoved: (index, object) => bgMenu.takeMenu(win.menuPlace(bgMenu, object))
        }
        MoreOptionsMenu { id: moreOptionsBg; objectName: "moreOptionsBg"; actions: win.ctxActions; menus: win.ctxMenus; paths: win.ctxPaths; onEditRequested: settingsDialog.openPage(7) }
        GSep {}
        SortMenu {}
        ViewMenu {}
        GMenuItem { glyph: Ic.hiddenEye; text: "Show Hidden Files"; checkable: true; checked: fm.showHidden; onTriggered: fm.setShowHidden(!fm.showHidden) }
        GMenuItem { glyph: Ic.refresh; text: "Refresh"; onTriggered: fm.refresh() }
        GSep {}
        GMenuItem { glyph: Ic.pin; text: fm.pinned.length >= 0 && fm.isPinned(fm.location) ? "Remove from Places" : "Add to Places"; onTriggered: fm.isPinned(fm.location) ? fm.unpin(fm.location) : fm.pinPaths([fm.location]) }
        GMenuItem { glyph: Ic.newTab; text: "Duplicate Tab"; onTriggered: fm.duplicateTab() }
        GMenuItem { glyph: Ic.terminal; text: "Open Terminal Here"; onTriggered: fm.openTerminal(fm.location) }
        GMenuItem { glyph: Ic.folderOpen; text: fm.isWindows ? "Open in File Explorer" : "Open in Dolphin"; onTriggered: fm.openInDolphin(fm.location) }
        GMenuItem { glyph: Ic.link; text: "Copy Location"; onTriggered: fm.copyText(fm.location) }
        GSep {}
        GMenuItem { glyph: Ic.info; text: "Properties"; onTriggered: win.showProperties(fm.location) }
        GMenuItem { glyph: Ic.gear; text: "Settings…"; onTriggered: settingsDialog.openPage(0) }
    }

    GMenu {
        id: bgTrashMenu
        GMenuItem { glyph: Ic.deleteForever; danger: true; text: ("Empty Trash…").replace(/Trash/g, fm.trashName); enabled: files.count > 0
                    onTriggered: win.confirm(("Empty Trash?").replace(/Trash/g, fm.trashName), ("All items in the Trash will be permanently deleted.").replace(/Trash/g, fm.trashName), ("Empty Trash").replace(/Trash/g, fm.trashName), () => fm.emptyTrash()) }
        GSep {}
        SortMenu {}
        GMenuItem { glyph: Ic.refresh; text: "Refresh"; onTriggered: fm.refresh() }
    }

    GMenu {
        id: owMenu
        Instantiator {
            model: win.owApps
            delegate: GMenuItem {
                required property var modelData
                text: modelData.name
                themeIcon: modelData.icon
                onTriggered: fm.openWith(modelData.id, win.menuPath)
            }
            onObjectAdded: (index, object) => owMenu.insertItem(index, object)
            onObjectRemoved: (index, object) => owMenu.removeItem(object)
        }
        GSep {}
        GMenuItem { glyph: Ic.openWith; text: "Default Application"; onTriggered: fm.openPath(win.menuPath) }
    }

    GMenu {
        id: shareMenu
        GMenuItem { glyph: Ic.link; text: "Copy Path"; onTriggered: fm.copyText(win.menuPath) }
        GMenuItem { glyph: Ic.copy; text: "Copy File"; onTriggered: { files.selectPath(win.menuPath); fm.copySelected(false) } }
        GMenuItem { glyph: Ic.share; text: "Send with KDE Connect…"; visible: fm.hasKdeConnect; onTriggered: fm.shareKdeConnect(win.menuPath) }
    }

    Timer { id: dropMenuTimer; interval: 60; onTriggered: dropMenu.popup() }
    GMenu {
        id: dropMenu
        property var urls: []
        property string dest: ""
        GMenuItem { glyph: Ic.cut; text: "Move Here"; onTriggered: fm.dropUrlsTo(dropMenu.urls, dropMenu.dest, "move") }
        GMenuItem { glyph: Ic.copy; text: "Copy Here"; onTriggered: fm.dropUrlsTo(dropMenu.urls, dropMenu.dest, "copy") }
        GMenuItem { glyph: Ic.link; text: "Link Here"; onTriggered: fm.dropUrlsTo(dropMenu.urls, dropMenu.dest, "link") }
        GSep {}
        GMenu {
            title: "Don't Ask Again"
            glyph: Ic.check
            GMenuItem { text: "Always Move"; onTriggered: { fm.setCfg("dropAction", "move"); fm.dropUrlsTo(dropMenu.urls, dropMenu.dest, "move"); win.toast("Dropped files will be moved — change in Settings › Behaviour") } }
            GMenuItem { text: "Always Copy"; onTriggered: { fm.setCfg("dropAction", "copy"); fm.dropUrlsTo(dropMenu.urls, dropMenu.dest, "copy"); win.toast("Dropped files will be copied — change in Settings › Behaviour") } }
            GMenuItem { text: "Move on Same Drive, Copy Otherwise"; onTriggered: { fm.setCfg("dropAction", "auto"); fm.dropUrlsTo(dropMenu.urls, dropMenu.dest, "auto"); win.toast("Smart drop is on — change in Settings › Behaviour") } }
        }
        GMenuItem { glyph: Ic.x; text: "Cancel" }
    }

    GMenu {
        id: netMenu
        GMenuItem { glyph: Ic.folderOpen; text: "Open"; onTriggered: fm.navigate(win.menuPath) }
        GMenuItem {
            glyph: Ic.network
            text: "Connect as…"
            visible: win.menuPath.indexOf("network:") !== 0
            onTriggered: win.openConnect(win.menuPath)
        }
        GMenuItem { glyph: Ic.link; text: "Copy Address"; onTriggered: fm.copyText(win.menuPath.replace(/^network:/, "")) }
        GSep {}
        GMenuItem {
            glyph: Ic.pin
            text: fm.isSavedServer(win.menuPath) ? "Forget Server" : "Save Server"
            visible: win.menuPath.indexOf("network:") !== 0
            onTriggered: fm.isSavedServer(win.menuPath) ? fm.forgetServer(win.menuPath) : fm.saveServer(win.menuPath)
        }
    }

    GMenu {
        id: netBgMenu
        GMenuItem { glyph: Ic.plus; text: "Connect to Server…"; onTriggered: win.openConnect("") }
        GMenuItem { glyph: Ic.refresh; text: "Look Again"; onTriggered: fm.refresh() }
        GMenuItem { glyph: Ic.folderOpen; text: fm.isWindows ? "Browse in File Explorer" : "Browse in Dolphin"; onTriggered: fm.openInDolphin("remote:/") }
    }

    GMenu {
        id: deviceMenu
        GMenuItem { glyph: Ic.folderOpen; text: "Open"; visible: win.menuDevice.mounted === true; onTriggered: fm.navigate(win.menuDevice.path) }
        GMenuItem { glyph: Ic.download; text: "Mount and Open"; visible: win.menuDevice.mounted !== true; onTriggered: fm.mountDevice(win.menuDevice.device) }
        GMenuItem { glyph: Ic.terminal; text: "Open Terminal Here"; visible: win.menuDevice.mounted === true; onTriggered: fm.openTerminal(win.menuDevice.path) }
        GMenuItem { glyph: Ic.pin; text: "Add to Places"; visible: win.menuDevice.mounted === true; onTriggered: fm.pinPaths([win.menuDevice.path]) }
        GSep { visible: win.menuDevice.canUnmount === true }
        GMenuItem { glyph: Ic.eject; text: "Unmount"; visible: win.menuDevice.canUnmount === true && !fm.isWindows; onTriggered: fm.unmountDevice(win.menuDevice.device, win.menuDevice.path, false) }
        GMenuItem { glyph: Ic.eject; text: fm.isWindows ? "Eject" : "Safely Remove"; visible: win.menuDevice.canUnmount === true && win.menuDevice.removable === true; onTriggered: fm.unmountDevice(win.menuDevice.device, win.menuDevice.path, true) }
        GSep { visible: win.menuDevice.mounted === true }
        GMenuItem { glyph: Ic.info; text: "Properties"; visible: win.menuDevice.mounted === true; onTriggered: win.showProperties(win.menuDevice.path) }
    }

    GMenu {
        id: placeMenu
        property var place: ({})
        readonly property bool real: Ic.isLocal(place.path)
        GMenuItem { glyph: Ic.folderOpen; text: "Open"; onTriggered: fm.navigate(placeMenu.place.path) }
        GMenuItem { glyph: Ic.newTab; text: "Open in New Tab"; visible: placeMenu.place.missing !== true; onTriggered: fm.openTab(placeMenu.place.path, true) }
        GMenuItem { glyph: Ic.terminal; text: "Open Terminal Here"; visible: placeMenu.real; onTriggered: fm.openTerminal(placeMenu.place.path) }
        GMenuItem {
            glyph: Ic.deleteForever; danger: true; text: ("Empty Trash…").replace(/Trash/g, fm.trashName)
            visible: placeMenu.place.kind === "trash"
            onTriggered: win.confirm(("Empty Trash?").replace(/Trash/g, fm.trashName), ("All items in the Trash will be permanently deleted.").replace(/Trash/g, fm.trashName), ("Empty Trash").replace(/Trash/g, fm.trashName), () => fm.emptyTrash())
        }
        GSep {}
        GMenu {
            id: placeColourSub
            title: "Colour"
            glyph: Ic.palette
            GMenuItem {
                text: "Default"
                dot: win.t.icon
                checkable: true
                checked: !placeMenu.place.color
                onTriggered: fm.setPlaceColor(placeMenu.place.path, "")
            }
            Instantiator {
                model: fm.folderColours
                delegate: GMenuItem {
                    required property var modelData
                    text: modelData.name
                    dot: modelData.color
                    checkable: true
                    checked: placeMenu.place.color === modelData.color
                    onTriggered: fm.setPlaceColor(placeMenu.place.path, modelData.color)
                }
                onObjectAdded: (index, object) => placeColourSub.insertItem(index + 1, object)
                onObjectRemoved: (index, object) => placeColourSub.removeItem(object)
            }
        }
        GMenuItem { glyph: Ic.rename; text: "Rename…"; onTriggered: { placeRenameDialog.path = placeMenu.place.path; placeRenameField.text = placeMenu.place.name; placeRenameDialog.open(); placeRenameField.forceActiveFocus(); placeRenameField.selectAll() } }
        GMenuItem { glyph: Ic.arrowUp2; text: "Move Up"; onTriggered: fm.movePin(placeMenu.place.path, -1) }
        GMenuItem { glyph: Ic.arrowDown2; text: "Move Down"; onTriggered: fm.movePin(placeMenu.place.path, 1) }
        GMenuItem { glyph: Ic.x; text: "Remove from Places"; onTriggered: fm.unpin(placeMenu.place.path) }
        GSep {}
        GMenuItem { glyph: Ic.gear; text: "Edit Places…"; onTriggered: settingsDialog.openPage(2) }
    }

    GMenu {
        id: placesHeaderMenu
        GMenuItem { glyph: Ic.plus; text: "Add Current Folder"; enabled: fm.isRealDir; onTriggered: fm.pinPaths([fm.location]) }
        GMenuItem { glyph: Ic.gear; text: "Edit Places…"; onTriggered: settingsDialog.openPage(2) }
        GMenuItem { glyph: Ic.undo; text: "Reset Places…"; onTriggered: win.confirm("Reset Places?", ("Places will go back to Home, Desktop, Documents, Downloads, Music, Pictures, Videos and Trash. Folders you added will be removed from the list (not deleted).").replace(/Trash/g, fm.trashName), "Reset", () => fm.resetPlaces()) }
    }

    GMenu {
        id: tagSideMenu
        property string tagName: ""
        GMenuItem { glyph: Ic.tag; text: "Show “" + tagSideMenu.tagName + "”"; onTriggered: fm.navigate("tag:" + tagSideMenu.tagName) }
        GMenuItem {
            glyph: Ic.deleteForever
            danger: true
            text: "Remove Tag…"
            onTriggered: win.confirm("Remove tag?", "The tag “" + tagSideMenu.tagName + "” will be removed from all files.", "Remove", () => fm.removeTag(tagSideMenu.tagName))
        }
    }

    GMenu {
        id: viewMenu
        SortMenu {}
        ViewMenu {}
        GMenu {
            title: "Show Only"
            glyph: Ic.filter
            GMenuItem { text: "Everything"; checkable: true; checked: fm.typeFilter === "all"; onTriggered: fm.setTypeFilter("all") }
            GMenuItem { text: "Folders"; checkable: true; checked: fm.typeFilter === "folders"; onTriggered: fm.setTypeFilter("folders") }
            GMenuItem { text: "Images"; checkable: true; checked: fm.typeFilter === "images"; onTriggered: fm.setTypeFilter("images") }
            GMenuItem { text: "Documents"; checkable: true; checked: fm.typeFilter === "documents"; onTriggered: fm.setTypeFilter("documents") }
            GMenuItem { text: "Audio"; checkable: true; checked: fm.typeFilter === "audio"; onTriggered: fm.setTypeFilter("audio") }
            GMenuItem { text: "Video"; checkable: true; checked: fm.typeFilter === "video"; onTriggered: fm.setTypeFilter("video") }
            GMenuItem { text: "Archives"; checkable: true; checked: fm.typeFilter === "archives"; onTriggered: fm.setTypeFilter("archives") }
        }
        GSep {}
        GMenuItem { glyph: Ic.hiddenEye; text: "Show Hidden Files"; checkable: true; checked: fm.showHidden; onTriggered: fm.setShowHidden(!fm.showHidden) }
        GMenuItem { glyph: Ic.info; text: "Details Pane"; checkable: true; checked: win.c.showDetails === true; onTriggered: fm.setCfg("showDetails", !win.c.showDetails) }
        GSep {}
        GMenuItem { glyph: Ic.view; text: "Remember View for Each Folder"; checkable: true; checked: win.c.perFolderView === true; onTriggered: fm.setCfg("perFolderView", !win.c.perFolderView) }
        GMenuItem {
            glyph: Ic.undo
            visible: win.c.perFolderView === true
            enabled: fm.view.custom === true
            text: fm.view.inheritedFrom ? "Use the View of “" + fm.view.inheritedFrom.split("/").pop() + "”" : "Reset This Folder's View"
            onTriggered: fm.resetFolderView()
        }
        GMenuItem { glyph: Ic.check; text: "Use This View for All Folders"; onTriggered: win.confirm("Use this view everywhere?", "Every folder will use this layout, icon size and sorting. Views you saved for individual folders will be cleared.", "Apply", () => fm.useViewAsDefault()) }
        GSep {}
        GMenuItem { glyph: Ic.gear; text: "Settings…"; onTriggered: settingsDialog.openPage(0) }
    }

    // ------------------------------------------------------------ dialogs

    SettingsDialog { id: settingsDialog; objectName: "settingsDialog" }

    // ------------------------------------------------------------ running actions
    // one window (not inside the main window) listing every copy, move, delete … that's running,
    // each with Pause/Resume, Stop and a speed graph
    TransfersWindow { owner: win }

    GDialog {
        id: placeRenameDialog
        property string path: ""
        width: 380
        ColumnLayout {
            anchors.fill: parent
            spacing: 14
            Text { text: "Rename place"; color: win.t.text; font.pixelSize: 18; font.weight: Font.DemiBold }
            GField {
                id: placeRenameField
                Layout.fillWidth: true
                onAccepted: { fm.renamePlace(placeRenameDialog.path, text); placeRenameDialog.close() }
                Keys.onEscapePressed: placeRenameDialog.close()
            }
            Text { text: "Only the name in the sidebar changes; the folder itself isn't renamed."; color: win.t.sub; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                GButton { text: "Cancel"; onClicked: placeRenameDialog.close() }
                GButton { text: "Rename"; accent: true; onClicked: { fm.renamePlace(placeRenameDialog.path, placeRenameField.text); placeRenameDialog.close() } }
            }
        }
    }

    FolderDialog {
        id: restoreToDialog
        title: "Restore to…"
        currentFolder: fm.homeUrl
        onAccepted: fm.restoreSelectedTo(selectedFolder.toString())
    }

    GDialog {
        id: connectDialog
        width: 460
        function go() {
            fm.connectServer(connectAddr.text, connectUser.text, connectPass.text, rememberSw.checked)
            connectPass.text = ""
            connectDialog.close()
        }
        ColumnLayout {
            anchors.fill: parent
            spacing: 10
            Text { text: "Connect to Server"; color: win.t.text; font.pixelSize: 18; font.weight: Font.DemiBold }
            Text {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: win.t.sub
                font.pixelSize: 13
                text: "Examples: smb://nas/media · \\\\server\\share · sftp://user@homeserver/ · ftp://host/"
            }
            GField { id: connectAddr; Layout.fillWidth: true; Layout.topMargin: 6; placeholderText: "Server address"; onAccepted: connectDialog.go() }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                GField { id: connectUser; Layout.fillWidth: true; placeholderText: "Username (optional)"; onAccepted: connectDialog.go() }
                GField { id: connectPass; Layout.fillWidth: true; placeholderText: "Password"; echoMode: TextInput.Password; onAccepted: connectDialog.go() }
            }
            GSwitch { id: rememberSw; text: "Save in Network"; desc: "The address is saved, the password isn't"; checked: true; onToggled: (on) => checked = on }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                GButton { text: "Cancel"; onClicked: connectDialog.close() }
                GButton { text: "Connect"; accent: true; enabled: connectAddr.text.trim() !== ""; onClicked: connectDialog.go() }
            }
        }
    }

    GField {
        id: inlineRename
        objectName: "inlineRename"
        visible: false
        z: 100
        property string path: ""
        property bool busy: false
        leftPadding: 6; rightPadding: 6
        font.pixelSize: win.gridMode ? 15 : (win.compactMode ? 13 : 14)
        background: Rectangle { radius: 5; color: win.t.field; border.color: win.t.accent; border.width: 1 }
        property int row: -1
        readonly property var view: win.gridMode ? grid : (win.compactMode ? compact : list)
        // sits over the item's name and follows it when the view scrolls
        function place() {
            if (!visible || row < 0) return
            var item = view.itemAtIndex(row)
            if (!item || !item.nameItem) { y = -1000; return }
            var name = item.nameItem
            var p = name.mapToItem(viewArea, 0, 0)
            height = win.gridMode ? 30 : 26
            if (win.gridMode) { var c = item.mapToItem(viewArea, 0, 0); x = c.x + 6; width = item.width - 12; y = p.y - 4 }
            else {
                x = p.x - 7
                width = Math.max(160, Math.min(viewArea.width - x - 8, Math.max(name.width + 14, 260)))
                y = p.y + (name.height - height) / 2
            }
        }
        Connections {
            target: inlineRename.visible ? inlineRename.view : null
            function onContentYChanged() { inlineRename.place() }
            function onContentXChanged() { inlineRename.place() }
            function onWidthChanged() { inlineRename.place() }
        }
        function begin(p) {
            var r = files.rowOf(p)
            if (r < 0) return false
            view.positionViewAtIndex(r, win.gridMode || win.compactMode ? GridView.Contain : ListView.Contain)
            view.forceLayout()
            var item = view.itemAtIndex(r)
            if (!item || !item.nameItem) return false
            path = p
            row = r
            parent = viewArea
            var n = p.substring(p.lastIndexOf("/") + 1)
            text = n
            horizontalAlignment = win.gridMode ? TextInput.AlignHCenter : TextInput.AlignLeft
            visible = true
            place()
            forceActiveFocus()
            var dot = n.lastIndexOf(".")
            select(0, dot > 0 && !files.get(r).isDir ? dot : n.length)
            return true
        }
        function finish(save) {
            if (!visible || busy) return
            busy = true
            var ok = !save || text === path.substring(path.lastIndexOf("/") + 1) || fm.rename(path, text)
            busy = false
            if (!ok) { forceActiveFocus(); return }            // keep editing after an error (the toast says why)
            visible = false
            row = -1
            win.focusFiles()
        }
        onAccepted: finish(true)
        Keys.onEscapePressed: finish(false)
        onActiveFocusChanged: if (!activeFocus && visible && !busy) finish(true)
        Connections {
            target: fm
            function onLocationChanged() { if (inlineRename.visible) inlineRename.finish(false) }
        }
    }

    GDialog {
        id: renameDialog
        objectName: "renameDialog"
        property string path: ""
        property string newIn: ""          // set: name something new in this protected folder instead
        property bool newDir: true
        function save() {
            if (newIn !== "" ? fm.newWithPermission(newIn, renameField.text, newDir) : fm.rename(path, renameField.text)) close()
        }
        width: 420
        ColumnLayout {
            anchors.fill: parent
            spacing: 16
            Text {
                text: renameDialog.newIn === "" ? "Rename" : (renameDialog.newDir ? "New Folder" : "New Text File")
                color: win.t.text; font.pixelSize: 18; font.weight: Font.DemiBold
            }
            Text {
                visible: renameDialog.newIn !== ""
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "This folder is protected, so Windows will ask for permission."
                color: win.t.sub; font.pixelSize: 13
            }
            GField {
                id: renameField
                objectName: "renameField"
                Layout.fillWidth: true
                onAccepted: renameDialog.save()
                Keys.onEscapePressed: renameDialog.close()
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                GButton { text: "Cancel"; onClicked: renameDialog.close() }
                GButton { text: renameDialog.newIn === "" ? "Rename" : "Create"; accent: true; onClicked: renameDialog.save() }
            }
        }
    }

    BulkRenameDialog { id: bulkRenameDialog }

    GDialog {
        id: confirmDialog
        objectName: "confirmDialog"
        property string title: ""
        property string message: ""
        property string yesText: "OK"
        property var action: null
        width: 440
        focus: true                     // Enter and Esc answer it
        function accept() { close(); if (action) action() }
        onOpened: confirmKeys.forceActiveFocus()
        ColumnLayout {
            id: confirmKeys
            anchors.fill: parent
            spacing: 14
            focus: true
            Keys.onPressed: (e) => {
                if (e.key !== Qt.Key_Return && e.key !== Qt.Key_Enter) return
                e.accepted = true
                if (!e.isAutoRepeat) confirmDialog.accept()
            }
            Text { text: confirmDialog.title; color: win.t.text; font.pixelSize: 18; font.weight: Font.DemiBold }
            Text { text: confirmDialog.message; color: win.t.sub; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Layout.topMargin: 6
                spacing: 8
                GButton { text: "Cancel"; onClicked: confirmDialog.close() }
                GButton {
                    danger: true
                    text: confirmDialog.yesText
                    onClicked: confirmDialog.accept()
                }
            }
        }
    }

    GDialog {
        id: tagPopup
        property string path: ""
        width: 320
        ColumnLayout {
            anchors.fill: parent
            spacing: 6
            Text { text: "Tags"; color: win.t.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.bottomMargin: 6 }
            Repeater {
                model: fm.tags
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: 38
                    radius: 7
                    readonly property bool on: (fm.details.tags || []).some(x => x.name === modelData.name)
                    color: tma.containsMouse ? win.t.hover : "transparent"
                    Rectangle { x: 12; width: 12; height: 12; radius: 6; color: modelData.color; anchors.verticalCenter: parent.verticalCenter }
                    Text { x: 36; text: modelData.name; color: win.t.text; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter }
                    Glyph { visible: parent.on; d: Ic.check; size: 18; color: win.t.accentText; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter }
                    MouseArea { id: tma; anchors.fill: parent; hoverEnabled: true; onClicked: fm.toggleTag(tagPopup.path, modelData.name) }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 10
                spacing: 8
                GField {
                    id: newTagField
                    Layout.fillWidth: true
                    placeholderText: "New tag"
                    onAccepted: addTagBtn.clicked()
                }
                GButton {
                    id: addTagBtn
                    text: "Add"
                    accent: true
                    onClicked: {
                        var n = fm.addTag(newTagField.text)
                        if (n !== "") { fm.toggleTag(tagPopup.path, n); newTagField.text = "" }
                    }
                }
            }
        }
    }

    GDialog {
        id: propsDialog
        property var info: ({})
        property string sizeText: ""
        width: 500
        onInfoChanged: sizeText = info.sizeLong || ""
        ColumnLayout {
            anchors.fill: parent
            spacing: 16
            RowLayout {
                spacing: 16
                FileIcon {
                    size: 56
                    wide: false
                    iconName: propsDialog.info.iconName || "text-x-generic"
                    url: propsDialog.info.url || ""
                    isDir: propsDialog.info.isDir === true
                    isImage: propsDialog.info.isImage === true
                    builtin: win.c.builtinFolders === true
                }
                Column {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { text: propsDialog.info.name || ""; color: win.t.text; font.pixelSize: 18; font.weight: Font.DemiBold; width: 360; elide: Text.ElideMiddle }
                    Text { text: propsDialog.info.mimeComment || ""; color: win.t.sub; font.pixelSize: 14 }
                }
            }
            Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: win.t.line }
            GridLayout {
                columns: 2
                columnSpacing: 18
                rowSpacing: 10
                Layout.fillWidth: true
                Text { text: "Location"; color: win.t.sub; font.pixelSize: 14 }
                Text { text: fm.nativePath(propsDialog.info.fullPath || ""); color: win.t.text; font.pixelSize: 14; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
                Text { text: "Size"; color: win.t.sub; font.pixelSize: 14 }
                Text { text: propsDialog.sizeText; color: win.t.text; font.pixelSize: 14; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                Text { visible: propsDialog.info.isLink === true; text: "Points to"; color: win.t.sub; font.pixelSize: 14 }
                Text { visible: propsDialog.info.isLink === true; text: propsDialog.info.linkTarget || ""; color: win.t.text; font.pixelSize: 14; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere }
                Text { text: "Created"; color: win.t.sub; font.pixelSize: 14 }
                Text { text: propsDialog.info.createdText || "—"; color: win.t.text; font.pixelSize: 14 }
                Text { text: "Modified"; color: win.t.sub; font.pixelSize: 14 }
                Text { text: propsDialog.info.modifiedText || ""; color: win.t.text; font.pixelSize: 14 }
                Text { text: "Accessed"; color: win.t.sub; font.pixelSize: 14 }
                Text { text: propsDialog.info.accessedText || ""; color: win.t.text; font.pixelSize: 14 }
                Text { text: "Owner"; color: win.t.sub; font.pixelSize: 14 }
                Text { text: propsDialog.info.owner || ""; color: win.t.text; font.pixelSize: 14 }
                Text { text: "Permissions"; color: win.t.sub; font.pixelSize: 14 }
                Text { text: propsDialog.info.permissions || ""; color: win.t.text; font.family: "monospace"; font.pixelSize: 14 }
            }
            GSwitch {
                visible: propsDialog.info.isDir !== true && propsDialog.info.writable === true
                text: "Allow executing as program"
                checked: propsDialog.info.executable === true
                onToggled: (on) => {
                    fm.setExecutable(propsDialog.info.fullPath, on)
                    propsDialog.info = fm.properties(propsDialog.info.fullPath)
                }
            }
            GButton { Layout.alignment: Qt.AlignRight; text: "Close"; accent: true; onClicked: propsDialog.close() }
        }
    }

    // ------------------------------------------------------------ shortcuts

    Shortcut { sequences: ["Alt+Left", StandardKey.Back]; onActivated: fm.back() }
    Shortcut { sequences: ["Alt+Right", StandardKey.Forward]; onActivated: fm.forward() }
    Shortcut { sequence: "Alt+Up"; onActivated: fm.up() }
    Shortcut { sequence: "Backspace"; enabled: !win.typing; onActivated: fm.up() }
    Shortcut { sequence: "Alt+Home"; onActivated: fm.navigate(fm.homePath) }
    Shortcut { sequences: ["F5", "Ctrl+R"]; onActivated: fm.refresh() }
    Shortcut { sequences: ["Ctrl+L", "F6"]; onActivated: win.editLocation() }
    Shortcut { sequence: "Ctrl+F"; onActivated: win.editSearch() }
    Shortcut { sequences: ["Ctrl+H", "Alt+."]; onActivated: fm.setShowHidden(!fm.showHidden) }
    Shortcut { sequence: "Ctrl+,"; onActivated: settingsDialog.openPage(0) }
    Shortcut { sequences: ["F1", "Ctrl+/"]; onActivated: settingsDialog.openPage(5) }
    Shortcut { sequence: "Home"; enabled: !win.typing; onActivated: files.moveCurrent(-files.count, false) }
    Shortcut { sequence: "End"; enabled: !win.typing; onActivated: files.moveCurrent(files.count, false) }
    Shortcut { sequence: "Shift+Home"; enabled: !win.typing; onActivated: files.moveCurrent(-files.count, true) }
    Shortcut { sequence: "Shift+End"; enabled: !win.typing; onActivated: files.moveCurrent(files.count, true) }
    Shortcut { sequence: "Ctrl+Shift+C"; enabled: !win.typing && files.selectedCount > 0; onActivated: fm.copyText(files.selectedPaths().join("\n")) }
    Shortcut { sequence: "Ctrl+A"; enabled: !win.typing; onActivated: files.selectAll() }
    Shortcut { sequence: "Ctrl+C"; enabled: !win.typing; onActivated: fm.copySelected(false) }
    Shortcut { sequence: "Ctrl+X"; enabled: !win.typing; onActivated: fm.copySelected(true) }
    Shortcut { sequence: "Ctrl+V"; enabled: !win.typing; onActivated: fm.paste() }
    Shortcut { sequence: "Delete"; enabled: !win.typing && files.selectedCount > 0
               onActivated: fm.isTrash ? win.confirm("Delete permanently?", files.selectedCount + " item(s) will be deleted and can't be recovered.", "Delete", () => fm.deleteSelected()) : fm.trashSelected() }
    Shortcut { sequence: "Shift+Delete"; enabled: !win.typing && files.selectedCount > 0
               onActivated: win.confirm("Delete permanently?", files.selectedCount + " item(s) will be deleted and can't be recovered.", "Delete", () => fm.deleteSelected()) }
    Shortcut { sequence: "F2"; enabled: !win.typing && files.selectedCount > 0 && !fm.isTrash; onActivated: win.renameSelected() }
    // not while one of your own shortcuts uses these keys: two on the same keys stop each other
    Shortcut { sequence: "Ctrl+Z"; enabled: !win.typing && fm.undoRenameCount > 0 && Object.values(win.c.shortcuts || {}).indexOf("Ctrl+Z") < 0; onActivated: fm.undoBulkRename() }
    Shortcut { sequences: ["Return", "Enter"]; enabled: !win.typing && files.selectedCount > 0; onActivated: fm.isTrash ? fm.restoreSelected() : fm.openSelected() }
    Shortcut { sequence: "Escape"; enabled: !win.typing; onActivated: { if (fm.searchQuery !== "") win.clearSearch(); else files.clearSelection() } }
    Shortcut { sequence: "Ctrl+Shift+N"; enabled: fm.isRealDir; onActivated: fm.newFolder() }
    Shortcut { sequence: "Ctrl+D"; enabled: !win.typing; onActivated: fm.toggleStarSelected() }
    Shortcut { sequence: "Alt+Return"; enabled: files.selectedCount > 0; onActivated: win.showProperties(files.selectedPaths()[0]) }
    Shortcut { sequence: "F11"; onActivated: fm.setCfg("showDetails", !win.c.showDetails) }
    Shortcut { sequence: "F4"; onActivated: fm.openTerminal(fm.isRealDir ? fm.location : fm.homePath) }
    Shortcut { sequence: "Ctrl+1"; onActivated: fm.setView("viewMode", "grid") }
    Shortcut { sequence: "Ctrl+2"; onActivated: fm.setView("viewMode", "list") }
    Shortcut { sequence: "Ctrl+3"; onActivated: fm.setView("viewMode", "compact") }
    Shortcut { sequences: ["Ctrl+=", "Ctrl++"]; onActivated: fm.setView("zoom", Math.min(160, win.zoom + 8)) }
    Shortcut { sequence: "Ctrl+-"; onActivated: fm.setView("zoom", Math.max(40, win.zoom - 8)) }
    Shortcut { sequence: "Ctrl+W"; onActivated: fm.tabs.length > 1 ? fm.closeTab(fm.currentTab) : win.close() }
    Shortcut { sequence: "Ctrl+T"; onActivated: fm.newTab(fm.isRealDir ? fm.location : "") }
    Shortcut { sequence: "Ctrl+Shift+T"; enabled: fm.canReopenTab; onActivated: fm.reopenClosedTab() }
    Shortcut { sequences: ["Ctrl+Tab", "Ctrl+PgDown"]; onActivated: fm.cycleTab(1) }
    Shortcut { sequences: ["Ctrl+Shift+Tab", "Ctrl+Backtab", "Ctrl+PgUp"]; onActivated: fm.cycleTab(-1) }
    Shortcut { sequence: "Ctrl+Shift+PgDown"; onActivated: fm.moveTab(fm.currentTab, fm.currentTab + 1) }
    Shortcut { sequence: "Ctrl+Shift+PgUp"; onActivated: fm.moveTab(fm.currentTab, fm.currentTab - 1) }
    Shortcut { sequence: "Alt+1"; onActivated: fm.switchTab(0) }
    Shortcut { sequence: "Alt+2"; onActivated: fm.switchTab(1) }
    Shortcut { sequence: "Alt+3"; onActivated: fm.switchTab(2) }
    Shortcut { sequence: "Alt+4"; onActivated: fm.switchTab(3) }
    Shortcut { sequence: "Alt+5"; onActivated: fm.switchTab(4) }
    Shortcut { sequence: "Alt+6"; onActivated: fm.switchTab(5) }
    Shortcut { sequence: "Alt+7"; onActivated: fm.switchTab(6) }
    Shortcut { sequence: "Alt+8"; onActivated: fm.switchTab(7) }
    Shortcut { sequence: "Alt+9"; onActivated: fm.switchTab(fm.tabs.length - 1) }
    Shortcut { sequence: "Left"; enabled: !win.typing; onActivated: files.moveCurrent(-win.stepAcross, false) }
    Shortcut { sequence: "Right"; enabled: !win.typing; onActivated: files.moveCurrent(win.stepAcross, false) }
    Shortcut { sequence: "Up"; enabled: !win.typing; onActivated: files.moveCurrent(-win.stepDown, false) }
    Shortcut { sequence: "Down"; enabled: !win.typing; onActivated: files.moveCurrent(win.stepDown, false) }
    Shortcut { sequence: "Shift+Left"; enabled: !win.typing; onActivated: files.moveCurrent(-win.stepAcross, true) }
    Shortcut { sequence: "Shift+Right"; enabled: !win.typing; onActivated: files.moveCurrent(win.stepAcross, true) }
    Shortcut { sequence: "Shift+Up"; enabled: !win.typing; onActivated: files.moveCurrent(-win.stepDown, true) }
    Shortcut { sequence: "Shift+Down"; enabled: !win.typing; onActivated: files.moveCurrent(win.stepDown, true) }

    // keep the current item scrolled into view (after the view has laid out any new rows)
    function showCurrent() {
        if (files.currentRow < 0 || files.currentRow >= files.count) return
        if (win.gridMode) grid.positionViewAtIndex(files.currentRow, GridView.Contain)
        else if (win.compactMode) compact.positionViewAtIndex(files.currentRow, GridView.Contain)
        else list.positionViewAtIndex(files.currentRow, ListView.Contain)
    }
    Connections {
        target: files
        function onSelectionChanged() { Qt.callLater(win.showCurrent) }
    }
}
