import QtQuick
import QtQuick.Layouts

// The question a copy or move asks about a name clash: both versions and what to do. It is part of
// that action in the transfers window (whose heading says what clashes), so it can't end up behind it.
ColumnLayout {
    id: cp
    objectName: "conflictPanel"
    property var info: ({})
    signal answered(string choice, bool applyAll)
    readonly property var t: fm.theme
    readonly property bool folder: info.isDir === true
    spacing: 8
    onInfoChanged: applyAll.checked = false

    function answer(choice) { answered(choice, applyAll.checked) }

    component VersionRow: Rectangle {
        id: vr
        property string heading: ""
        property var v: ({})
        property bool highlight: false
        Layout.fillWidth: true
        implicitHeight: 60
        radius: 10
        color: cp.t.card
        border.color: highlight ? cp.t.accentBorder : cp.t.border
        FileIcon {
            x: 12; anchors.verticalCenter: parent.verticalCenter
            size: 40; wide: false
            iconName: vr.v.icon || "text-x-generic"
            url: vr.v.url || ""
            isImage: vr.v.isImage === true
            isDir: cp.folder
            builtin: fm.cfg.builtinFolders === true
        }
        Column {
            x: 66; anchors.verticalCenter: parent.verticalCenter
            width: vr.width - 80
            spacing: 2
            Text { text: vr.heading; color: cp.t.text; font.pixelSize: 14; font.weight: Font.DemiBold; width: parent.width; elide: Text.ElideMiddle }
            Text {
                width: parent.width; elide: Text.ElideRight
                text: (vr.v.size || "") + "  ·  modified " + (vr.v.date || "") + (vr.highlight ? "  ·  newer" : "")
                color: cp.t.sub; font.pixelSize: 13
            }
        }
    }

    Text {
        Layout.fillWidth: true; wrapMode: Text.WordWrap; color: cp.t.sub; font.pixelSize: 13
        text: cp.folder
              ? "Merge combines the two folders, asking about any files that clash. Keep Both adds the incoming folder with a new name."
              : "Replace overwrites the existing file (only after the new copy has finished). Keep Both saves the incoming file with a new name."
    }
    VersionRow { heading: "Already in “" + (cp.info.existingIn || "") + "”"; v: cp.info.existing || ({}); highlight: cp.info.incomingNewer === false && !cp.folder }
    VersionRow { heading: "Incoming from “" + (cp.info.incomingFrom || "") + "”"; v: cp.info.incoming || ({}); highlight: cp.info.incomingNewer === true && !cp.folder }
    GSwitch {
        id: applyAll
        objectName: "conflictApplyAll"
        text: cp.folder ? "Do this for all folder clashes" : "Do this for all file clashes"
        onToggled: (on) => checked = on
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        GButton { text: "Cancel"; onClicked: cp.answer("cancel") }
        Item { Layout.fillWidth: true }
        GButton { text: "Skip"; onClicked: cp.answer("skip") }
        GButton { text: "Keep Both"; onClicked: cp.answer("rename") }
        GButton {
            accent: true
            text: cp.folder ? "Merge" : "Replace"
            onClicked: cp.answer(cp.folder ? "merge" : "replace")
        }
    }
}
