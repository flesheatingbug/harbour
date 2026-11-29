import QtQuick
import QtQuick.Controls

Menu {
    property string glyph: ""      // icon shown on the parent item when this is a submenu
    delegate: GMenuItem {}
    padding: 6
    background: Rectangle {
        implicitWidth: 250
        color: fm.theme.menu
        radius: 10
        border.color: fm.theme.border
    }
}
