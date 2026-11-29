import QtQuick
import QtQuick.Controls

Rectangle {
    id: ib
    property string glyph: ""
    property real glyphSize: 20
    property bool active: false
    property bool danger: false
    property bool filled: false
    property bool badge: false
    property bool underline: false
    property string tip: ""
    signal clicked()
    readonly property var t: fm.theme
    implicitWidth: 38
    implicitHeight: 36
    radius: 8
    opacity: enabled ? 1 : 0.35
    color: ma.pressed ? t.press
         : ma.containsMouse ? (danger ? t.danger : t.hover)
         : (active ? t.accentSoft : "transparent")
    Glyph {
        anchors.centerIn: parent
        d: ib.glyph
        size: ib.glyphSize
        filled: ib.filled
        color: ib.danger && ma.containsMouse ? "white" : (ib.active ? ib.t.accentText : ib.t.icon)
    }
    Rectangle {
        visible: ib.underline
        width: 18; height: 3; radius: 1.5
        color: ib.t.accent
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: -9
    }
    Rectangle {
        visible: ib.badge
        width: 9; height: 9; radius: 4.5
        color: ib.t.danger
        border.color: ib.t.bg; border.width: 2
        anchors.right: parent.right; anchors.top: parent.top
        anchors.margins: 5
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        onClicked: ib.clicked()
    }
    ToolTip.visible: tip !== "" && ma.containsMouse
    ToolTip.delay: 600
    ToolTip.text: tip
}
