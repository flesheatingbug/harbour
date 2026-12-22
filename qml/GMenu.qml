import QtQuick
import QtQuick.Controls

Menu {
    property string glyph: ""      // icon shown on the parent item when this is a submenu
    property string themeIcon: ""  // or a theme icon name (an app's)
    delegate: GMenuItem {}
    padding: 6
    background: Rectangle {
        implicitWidth: 250
        color: fm.theme.menu
        radius: 10
        border.color: fm.theme.border
    }
}
