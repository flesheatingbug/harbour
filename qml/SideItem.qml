import QtQuick
import QtQuick.Layouts
import "Icons.js" as Ic

Rectangle {
    id: si
    property string glyph: ""
    property string themeIcon: ""
    property bool folderIcon: false
    property string label: ""
    property string sub: ""
    property real usage: -1
    property color dot: "transparent"
    property bool active: false
    property bool muted: false
    property color glyphColor: "transparent"   // a colour the user picked for this place (none: the usual icon colour)
    property bool acceptDrops: false
    property string actionGlyph: ""
    property string actionTip: ""
    // middle-click opens this place in a new tab
    property string tabPath: ""
    signal clicked()
    signal rightClicked()
    signal actionClicked()
    signal filesDropped(var urls)
    readonly property var t: fm.theme
    readonly property bool dropHover: dropArea.containsDrag
    Layout.fillWidth: true
    implicitHeight: sub !== "" ? 62 : 42
    radius: 8
    color: dropHover ? t.accentSoft : active ? t.accent : (ma.containsMouse ? t.hover : "transparent")
    border.color: dropHover ? t.accent : "transparent"
    Behavior on color { ColorAnimation { duration: 110 } }

    Rectangle {
        visible: si.dot.a > 0
        width: 13; height: 13; radius: 6.5
        color: si.dot
        x: 21; anchors.verticalCenter: parent.verticalCenter
    }
    Glyph {
        visible: si.glyph !== ""
        d: si.glyph
        size: 21
        x: 18
        anchors.verticalCenter: parent.verticalCenter
        color: si.active ? "white" : (si.glyphColor.a > 0 ? si.glyphColor : si.t.icon)
        stroke: si.glyphColor.a > 0 ? 2 : 1.7
    }
    FolderGlyph {
        visible: si.folderIcon
        size: 24
        kind: si.themeIcon
        x: 17
        anchors.verticalCenter: parent.verticalCenter
    }
    Image {
        visible: si.themeIcon !== "" && !si.folderIcon
        source: visible ? "image://icon/" + si.themeIcon : ""
        sourceSize: Qt.size(64, 64)
        width: si.sub !== "" ? 32 : 24; height: width
        x: si.sub !== "" ? 14 : 17
        anchors.verticalCenter: parent.verticalCenter
        opacity: si.muted ? 0.5 : 1
    }
    Column {
        x: 56
        width: si.width - x - (si.actionGlyph !== "" ? 40 : 12)
        anchors.verticalCenter: parent.verticalCenter
        spacing: 5
        Text {
            text: si.label
            color: si.active ? "white" : (si.muted ? si.t.sub : si.t.text)
            font.pixelSize: 14
            elide: Text.ElideRight
            width: parent.width
        }
        Rectangle {
            visible: si.usage >= 0
            width: parent.width; height: 5; radius: 2.5
            color: si.active ? Qt.rgba(1, 1, 1, 0.3) : si.t.track
            Rectangle {
                width: parent.width * Math.max(0, Math.min(1, si.usage))
                height: parent.height; radius: 2.5
                color: si.active ? "white" : (si.usage > 0.9 ? si.t.danger : si.t.accent)
            }
        }
        Text {
            visible: si.sub !== ""
            text: si.sub
            color: si.active ? Qt.rgba(1, 1, 1, 0.85) : si.t.sub
            font.pixelSize: 12
            elide: Text.ElideRight
            width: parent.width
        }
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        onClicked: (m) => {
            if (m.button === Qt.MiddleButton) { if (si.tabPath !== "") fm.openTab(si.tabPath, false) }
            else if (m.button === Qt.RightButton) si.rightClicked()
            else si.clicked()
        }
    }
    Rectangle {
        visible: si.actionGlyph !== "" && (ma.containsMouse || actMa.containsMouse || si.active)
        width: 28; height: 28; radius: 6
        anchors.right: parent.right; anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        color: actMa.containsMouse ? (si.active ? Qt.rgba(1, 1, 1, 0.2) : si.t.press) : "transparent"
        Glyph { anchors.centerIn: parent; d: si.actionGlyph; size: 16; color: si.active ? "white" : si.t.icon }
        MouseArea { id: actMa; anchors.fill: parent; hoverEnabled: true; onClicked: si.actionClicked() }
    }
    DropArea {
        id: dropArea
        anchors.fill: parent
        enabled: si.acceptDrops
        keys: ["text/uri-list"]
        onDropped: (drop) => {
            si.filesDropped(Ic.urlList(drop.urls))
            drop.accept(Qt.CopyAction)
        }
    }
}
