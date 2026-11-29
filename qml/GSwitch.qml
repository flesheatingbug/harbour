import QtQuick
import QtQuick.Layouts

// Settings row: title, optional description, toggle
Rectangle {
    id: sw
    property string text: ""
    property string desc: ""
    property bool checked: false
    signal toggled(bool on)
    readonly property var t: fm.theme
    Layout.fillWidth: true
    implicitHeight: Math.max(52, col.implicitHeight + 22)
    radius: 10
    color: ma.containsMouse ? t.hover : "transparent"
    Column {
        id: col
        x: 14
        width: sw.width - 90
        anchors.verticalCenter: parent.verticalCenter
        spacing: 3
        Text { text: sw.text; color: sw.t.text; font.pixelSize: 14; width: parent.width; elide: Text.ElideRight }
        Text { visible: sw.desc !== ""; text: sw.desc; color: sw.t.sub; font.pixelSize: 12; width: parent.width; wrapMode: Text.WordWrap }
    }
    Rectangle {
        width: 42; height: 24; radius: 12
        anchors.right: parent.right; anchors.rightMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        color: sw.checked ? sw.t.accent : sw.t.track
        Behavior on color { ColorAnimation { duration: 120 } }
        Rectangle {
            width: 18; height: 18; radius: 9
            y: 3
            x: sw.checked ? parent.width - width - 3 : 3
            color: "white"
            Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
        }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: sw.toggled(!sw.checked) }
}
