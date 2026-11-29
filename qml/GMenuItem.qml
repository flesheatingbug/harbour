import QtQuick
import QtQuick.Controls

MenuItem {
    id: mi
    readonly property var t: fm.theme
    implicitWidth: 240
    implicitHeight: visible ? 34 : 0
    height: visible ? implicitHeight : 0
    contentItem: Text {
        leftPadding: 6
        rightPadding: mi.checkable ? 34 : 18
        text: mi.text
        color: mi.enabled ? mi.t.text : mi.t.dim
        font.pixelSize: 14
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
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
