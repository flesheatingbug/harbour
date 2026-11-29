import QtQuick
import QtQuick.Controls

Menu {
    delegate: GMenuItem {}
    padding: 6
    background: Rectangle {
        implicitWidth: 240
        color: fm.theme.menu
        radius: 10
        border.color: fm.theme.border
    }
}
