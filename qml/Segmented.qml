import QtQuick

// Segmented choice: model = [{value, label}]
Rectangle {
    id: seg
    property var options: []
    property string value: ""
    signal picked(string value)
    readonly property var t: fm.theme
    implicitHeight: 36
    implicitWidth: row.implicitWidth + 6
    radius: 9
    color: t.field
    border.color: t.border
    Row {
        id: row
        x: 3; y: 3
        spacing: 2
        Repeater {
            model: seg.options
            delegate: Rectangle {
                required property var modelData
                height: 30
                width: lbl.implicitWidth + 28
                radius: 7
                color: seg.value === modelData.value ? seg.t.accent : (sma.containsMouse ? seg.t.hover : "transparent")
                Text {
                    id: lbl
                    anchors.centerIn: parent
                    text: modelData.label
                    font.pixelSize: 13
                    color: seg.value === modelData.value ? "white" : seg.t.text
                }
                MouseArea { id: sma; anchors.fill: parent; hoverEnabled: true; onClicked: seg.picked(modelData.value) }
            }
        }
    }
}
