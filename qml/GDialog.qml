import QtQuick
import QtQuick.Controls

Popup {
    modal: true
    anchors.centerIn: Overlay.overlay
    padding: 22
    Overlay.modal: Rectangle { color: fm.theme.scrim }
    background: Rectangle {
        color: fm.theme.dialog
        radius: 14
        border.color: fm.theme.border
    }
}
