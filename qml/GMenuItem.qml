import QtQuick
import QtQuick.Controls

MenuItem {
    id: mi
    readonly property var t: fm.theme
    // small icon: an SVG path (glyph), or a theme icon name or data: address (themeIcon, used for apps)
    property string glyph: subMenu && subMenu.glyph !== undefined ? subMenu.glyph : ""
    property string themeIcon: subMenu && subMenu.themeIcon !== undefined ? subMenu.themeIcon : ""
    property bool danger: false
    property color dot: "transparent"      // a colour swatch in place of the icon
    property string keys: ""               // a keyboard shortcut shown on the right
    implicitWidth: 250
    implicitHeight: visible ? 34 : 0
    height: visible ? implicitHeight : 0
    contentItem: Text {
        leftPadding: 30
        rightPadding: (mi.checkable ? 34 : 18) + (mi.keys !== "" ? keyText.implicitWidth + 14 : 0)
        text: mi.text
        color: !mi.enabled ? mi.t.dim : (mi.danger ? mi.t.danger : mi.t.text)
        font.pixelSize: 14
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    Text {
        id: keyText
        visible: mi.keys !== ""
        text: mi.keys
        color: mi.t.dim
        font.pixelSize: 12
        anchors.right: parent.right
        anchors.rightMargin: 16
        anchors.verticalCenter: parent.verticalCenter
    }
    Rectangle {
        visible: mi.dot.a > 0
        width: 14; height: 14; radius: 7
        color: mi.dot
        x: 13
        anchors.verticalCenter: parent.verticalCenter
    }
    Glyph {
        visible: mi.glyph !== "" && mi.themeIcon === ""
        d: mi.glyph
        size: 17
        stroke: 1.6
        x: 12
        anchors.verticalCenter: parent.verticalCenter
        color: !mi.enabled ? mi.t.dim : (mi.danger ? mi.t.danger : mi.t.icon)
    }
    Image {
        visible: mi.themeIcon !== ""
        source: !visible ? "" : mi.themeIcon.startsWith("data:") ? mi.themeIcon : "image://icon/" + mi.themeIcon
        sourceSize: Qt.size(36, 36)
        width: 18; height: 18
        x: 11
        anchors.verticalCenter: parent.verticalCenter
    }
    indicator: Text {
        visible: mi.checkable && mi.checked
        text: "✓"
        color: mi.t.accentText
        font.pixelSize: 14
        x: mi.width - width - 14
        anchors.verticalCenter: parent.verticalCenter
    }
    arrow: Text {
        visible: mi.subMenu !== null
        text: "›"
        color: mi.t.sub
        font.pixelSize: 18
        x: mi.width - width - 12
        anchors.verticalCenter: parent.verticalCenter
    }
    background: Rectangle {
        radius: 6
        color: mi.highlighted && mi.enabled ? mi.t.hover : "transparent"
    }
}
