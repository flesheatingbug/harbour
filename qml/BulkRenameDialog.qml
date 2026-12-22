import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "Icons.js" as Ic

// Rename several items at once: find and replace, new names with numbers, or text added in front or behind,
// with a list of the new names that follows what you type. fm.bulkRename does the work.
GDialog {
    id: dlg
    objectName: "bulkRename"
    readonly property var t: fm.theme
    property int count: 0
    property string mode: "replace"
    property string scope: "name"
    property string letters: "keep"
    property bool matchCase: false
    property bool regex: false
    property bool tidy: false
    property bool busy: false
    property string failed: ""
    property var plan: ({ rows: [], changed: 0, problems: 0, error: "" })
    readonly property bool ready: !busy && plan.changed > 0 && plan.problems === 0 && plan.error === ""

    width: Math.min(820, (parent ? parent.width : 860) - 40)
    height: Math.min(680, (parent ? parent.height : 720) - 40)
    closePolicy: busy ? Popup.NoAutoClose : Popup.CloseOnEscape

    function start(paths) {
        findField.text = ""; replaceField.text = ""; beforeField.text = ""; afterField.text = ""
        startField.text = "1"
        letters = "keep"; tidy = false; failed = ""; busy = false
        fm.bulkRenameBegin(paths)
        count = paths.length
        var n = paths[0].substring(paths[0].lastIndexOf("/") + 1), dot = n.lastIndexOf(".")
        patternField.text = (dot > 0 ? n.substring(0, dot) : n) + " {n}"
        rows.contentY = 0
        refresh()
        open()
        focusField()
    }
    function focusField() {
        var f = mode === "replace" ? findField : mode === "number" ? patternField : beforeField
        f.forceActiveFocus()
        f.selectAll()
    }
    function options() {
        return { mode: mode, find: findField.text, replace: replaceField.text, matchCase: matchCase, regex: regex,
                 scope: scope, pattern: patternField.text, start: startField.text,
                 before: beforeField.text, after: afterField.text, "case": letters, tidy: tidy }
    }
    function refresh() {
        soon.stop()
        var y = rows.contentY
        plan = fm.bulkRenamePreview(options())
        rows.contentY = Math.max(0, Math.min(y, rows.contentHeight - rows.height))
    }
    function changed() { failed = ""; soon.restart() }
    function apply() {
        if (busy) return
        refresh()
        if (!ready) return
        failed = ""
        busy = fm.bulkRename(options())
    }
    onModeChanged: if (opened) { changed(); focusField() }
    onScopeChanged: changed()
    onLettersChanged: changed()
    onMatchCaseChanged: changed()
    onRegexChanged: changed()
    onTidyChanged: changed()

    Timer { id: soon; interval: 40; onTriggered: dlg.refresh() }
    Connections {
        target: fm
        enabled: dlg.visible
        function onBulkRenameReady() { dlg.refresh() }
        function onBulkRenameDone(error) {
            if (!dlg.busy) return
            dlg.busy = false
            dlg.failed = error
            if (error === "") dlg.close()
        }
    }

    component Field: GField {
        Layout.fillWidth: true
        Layout.preferredWidth: 100       // two in a row share the width equally
        enabled: !dlg.busy
        onTextChanged: dlg.changed()
        onAccepted: dlg.apply()
    }
    component Label: Text {
        color: dlg.t.sub
        font.pixelSize: 13
        Layout.minimumWidth: 86
    }
    component Check: Item {
        id: chk
        property string text: ""
        property bool checked: false
        signal toggled()
        implicitWidth: chkRow.implicitWidth
        implicitHeight: 30
        Row {
            id: chkRow
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            Rectangle {
                width: 18; height: 18; radius: 5
                anchors.verticalCenter: parent.verticalCenter
                color: chk.checked ? dlg.t.accent : dlg.t.field
                border.color: chk.checked ? dlg.t.accent : dlg.t.fieldBorder
                Glyph { visible: chk.checked; anchors.centerIn: parent; d: "M5 12.5l4.5 4.5L19 7.5"; size: 14; color: "white" }
            }
            Text { text: chk.text; color: dlg.t.text; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
        }
        MouseArea { anchors.fill: parent; enabled: !dlg.busy; onClicked: chk.toggled() }
    }
    // puts {n}, {date}… where the cursor is
    component Token: Rectangle {
        id: tk
        property string text: ""
        property string token: ""
        property var field: null
        implicitWidth: tkText.implicitWidth + 20
        implicitHeight: 28
        radius: 14
        color: tkArea.containsMouse ? dlg.t.hover : dlg.t.field
        border.color: dlg.t.border
        Text { id: tkText; anchors.centerIn: parent; text: tk.text; color: dlg.t.text; font.pixelSize: 12 }
        MouseArea {
            id: tkArea
            anchors.fill: parent
            hoverEnabled: true
            enabled: !dlg.busy
            onClicked: {
                tk.field.remove(tk.field.selectionStart, tk.field.selectionEnd)
                tk.field.insert(tk.field.cursorPosition, tk.token)
                tk.field.forceActiveFocus()
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 14
        Flow {
            Layout.fillWidth: true
            spacing: 12
            Text { text: "Rename " + dlg.count + " Items"; height: 36; verticalAlignment: Text.AlignVCenter; color: dlg.t.text; font.pixelSize: 18; font.weight: Font.DemiBold }
            Segmented {
                enabled: !dlg.busy
                options: [{ value: "replace", label: "Find and Replace" }, { value: "number", label: "New Names" }, { value: "add", label: "Add Text" }]
                value: dlg.mode
                onPicked: v => dlg.mode = v
            }
        }

        GridLayout {
            visible: dlg.mode === "replace"
            Layout.fillWidth: true
            columns: 4
            columnSpacing: 10
            rowSpacing: 10
            Label { text: "Find" }
            Field { id: findField; objectName: "bulkFind"; placeholderText: dlg.regex ? "Regular expression" : "Text in the names" }
            Label { text: "Replace with"; Layout.leftMargin: 8 }
            Field { id: replaceField; objectName: "bulkReplace"; placeholderText: "Nothing (removes it)" }
            Label { text: "Look in" }
            Flow {
                Layout.columnSpan: 3
                Layout.fillWidth: true
                spacing: 18
                Segmented {
                    enabled: !dlg.busy
                    options: [{ value: "name", label: "Name" }, { value: "ext", label: "Extension" }, { value: "all", label: "Both" }]
                    value: dlg.scope
                    onPicked: v => dlg.scope = v
                }
                Check { height: 36; text: "Match case"; checked: dlg.matchCase; onToggled: dlg.matchCase = !dlg.matchCase }
                Check { height: 36; text: "Regular expression"; checked: dlg.regex; onToggled: dlg.regex = !dlg.regex }
            }
        }

        GridLayout {
            visible: dlg.mode === "number"
            Layout.fillWidth: true
            columns: 4
            columnSpacing: 10
            rowSpacing: 10
            Label { text: "New name" }
            Field { id: patternField; objectName: "bulkPattern" }
            Label { text: "Start at"; Layout.leftMargin: 8; Layout.minimumWidth: 0 }
            Field { id: startField; Layout.fillWidth: false; Layout.preferredWidth: 80; validator: IntValidator { bottom: 0; top: 99999999 } }
            Label { text: "Insert" }
            Flow {
                Layout.columnSpan: 3
                Layout.fillWidth: true
                spacing: 8
                Token { text: "Number"; token: "{n}"; field: patternField }
                Token { text: "Number, 3 digits"; token: "{nnn}"; field: patternField }
                Token { text: "Old name"; token: "{name}"; field: patternField }
                Token { text: "Date modified"; token: "{date}"; field: patternField }
            }
        }

        GridLayout {
            visible: dlg.mode === "add"
            Layout.fillWidth: true
            columns: 4
            columnSpacing: 10
            rowSpacing: 10
            Label { text: "In front" }
            Field { id: beforeField; objectName: "bulkBefore" }
            Label { text: "At the end"; Layout.leftMargin: 8 }
            Field { id: afterField; objectName: "bulkAfter" }
            Label { text: "Insert" }
            Flow {
                id: addTokens
                Layout.columnSpan: 3
                Layout.fillWidth: true
                spacing: 8
                // into the box used last
                property var field: beforeField
                Connections { target: beforeField; function onActiveFocusChanged() { if (beforeField.activeFocus) addTokens.field = beforeField } }
                Connections { target: afterField; function onActiveFocusChanged() { if (afterField.activeFocus) addTokens.field = afterField } }
                Token { text: "Number"; token: "{n}"; field: addTokens.field }
                Token { text: "Number, 3 digits"; token: "{nnn}"; field: addTokens.field }
                Token { text: "Date modified"; token: "{date}"; field: addTokens.field }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Label { text: "Letters" }
            Flow {
                Layout.fillWidth: true
                spacing: 18
                Segmented {
                    enabled: !dlg.busy
                    options: [{ value: "keep", label: "Keep" }, { value: "lower", label: "lower" }, { value: "upper", label: "UPPER" },
                              { value: "title", label: "Title Case" }, { value: "sentence", label: "Sentence case" }]
                    value: dlg.letters
                    onPicked: v => dlg.letters = v
                }
                Check { height: 36; text: "Tidy spaces (_ and %20 too)"; checked: dlg.tidy; onToggled: dlg.tidy = !dlg.tidy }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 90
            radius: 10
            color: dlg.t.field
            border.color: dlg.t.border
            ListView {
                id: rows
                objectName: "bulkRows"
                anchors.fill: parent
                anchors.margins: 6
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                model: dlg.plan.rows
                ScrollBar.vertical: ScrollBar { width: 8; policy: ScrollBar.AsNeeded }
                delegate: Item {
                    id: row
                    required property var modelData
                    width: rows.width
                    height: 30
                    readonly property real half: (width - 60) / 2
                    Text {
                        x: 8; width: row.half
                        anchors.verticalCenter: parent.verticalCenter
                        text: row.modelData.old
                        textFormat: Text.PlainText
                        color: row.modelData.changed ? dlg.t.sub : dlg.t.dim
                        font.pixelSize: 13
                        elide: Text.ElideMiddle
                    }
                    Glyph {
                        visible: row.modelData.changed
                        x: row.half + 16
                        anchors.verticalCenter: parent.verticalCenter
                        d: Ic.fwd; size: 14
                        color: row.modelData.problem !== "" ? dlg.t.danger : dlg.t.accentText
                    }
                    Text {
                        id: newName
                        visible: row.modelData.changed
                        x: row.half + 40
                        width: Math.min(implicitWidth, row.half - (why.visible ? Math.min(why.implicitWidth, row.half * 0.6) + 12 : 0))
                        anchors.verticalCenter: parent.verticalCenter
                        text: row.modelData.new
                        textFormat: Text.PlainText
                        color: dlg.t.text
                        font.pixelSize: 13
                        elide: Text.ElideMiddle
                    }
                    Text {
                        id: why
                        visible: row.modelData.problem !== ""
                        anchors.right: parent.right; anchors.rightMargin: 14
                        width: Math.min(implicitWidth, row.half * 0.6)
                        anchors.verticalCenter: parent.verticalCenter
                        text: row.modelData.problem
                        color: dlg.t.danger
                        font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text {
                objectName: "bulkStatus"
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                maximumLineCount: 3
                elide: Text.ElideRight
                font.pixelSize: 13
                readonly property bool bad: dlg.failed !== "" || dlg.plan.error !== "" || dlg.plan.problems > 0
                color: bad ? dlg.t.danger : dlg.t.sub
                text: dlg.busy ? "Renaming…"
                    : dlg.failed !== "" ? dlg.failed
                    : dlg.plan.error !== "" ? dlg.plan.error
                    : dlg.plan.problems > 0 ? dlg.plan.problems + (dlg.plan.problems === 1 ? " name needs" : " names need") + " changing first"
                    : dlg.plan.changed === 0 ? "No names change yet"
                    : dlg.plan.changed + " of " + dlg.count + " will be renamed"
            }
            GButton { text: "Cancel"; enabled: !dlg.busy; onClicked: dlg.close() }
            GButton { objectName: "bulkApply"; text: "Rename"; accent: true; enabled: dlg.ready; onClicked: dlg.apply() }
        }
    }
}
