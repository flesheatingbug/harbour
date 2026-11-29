import QtQuick

Rectangle {
    id: gb
    property string text: ""
    property string glyph: ""
    property bool accent: false
    property bool danger: false
    property bool chevron: false
    signal clicked()
    readonly property var t: fm.theme
    readonly property color fg: (accent || danger) ? "white" : t.text
    implicitHeight: 38
    implicitWidth: row.implicitWidth + 32
    radius: 8
    color: danger ? (ma.containsMouse ? t.dangerHover : t.danger)
         : accent ? (ma.pressed ? t.accentPress : ma.containsMouse ? t.accentHover : t.accent)
         : (ma.pressed ? t.press : ma.containsMouse ? t.hover : t.field)
    border.color: (accent || danger) ? "transparent" : t.border
    opacity: enabled ? 1 : 0.45
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 8
        Glyph { visible: gb.glyph !== ""; d: gb.glyph; size: 18; anchors.verticalCenter: parent.verticalCenter; color: gb.fg }
        Text { text: gb.text; color: gb.fg; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter }
        Glyph { visible: gb.chevron; d: "M7 10l5 5 5-5"; size: 14; anchors.verticalCenter: parent.verticalCenter; color: gb.t.sub }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; enabled: gb.enabled; onClicked: gb.clicked() }
}
