import QtQuick
import QtQuick.Controls

TextField {
    id: f
    color: fm.theme.text
    placeholderTextColor: fm.theme.dim
    selectionColor: fm.theme.accent
    selectedTextColor: "white"
    font.pixelSize: 14
    leftPadding: 12
    background: Rectangle {
        implicitHeight: 38
        radius: 8
        color: fm.theme.field
        border.color: f.activeFocus ? fm.theme.accent : fm.theme.fieldBorder
    }
}
