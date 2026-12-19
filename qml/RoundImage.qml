import QtQuick
import QtQuick.Effects

Item {
    id: ri
    property alias source: img.source
    property alias status: img.status
    property alias sourceSize: img.sourceSize
    readonly property real imageWidth: img.implicitWidth
    property real radius: 8
    property int fillMode: Image.PreserveAspectCrop
    Image {
        id: img
        anchors.fill: parent
        fillMode: ri.fillMode
        asynchronous: true
        cache: true
        smooth: true
        mipmap: true
        visible: false
    }
    Rectangle {
        id: msk
        anchors.fill: parent
        radius: ri.radius
        visible: false
        layer.enabled: true
        layer.smooth: true
    }
    MultiEffect {
        anchors.fill: parent
        source: img
        maskEnabled: true
        maskSource: msk
        maskThresholdMin: 0.5
        maskSpreadAtMin: 1.0
    }
}
