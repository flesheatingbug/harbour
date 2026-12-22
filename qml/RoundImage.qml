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
    // fit: the picture keeps its own shape, as large as fits and centred, instead of being cut to
    // fill this item. A very long one stops at a sliver (minSide) you can still see and is cut there.
    property bool fit: false
    property real minSide: Math.min(width, height) / 6
    readonly property bool _shaped: fit && img.implicitWidth > 0 && img.implicitHeight > 0
    readonly property real _scale: _shaped ? Math.min(width / img.implicitWidth, height / img.implicitHeight) : 1
    readonly property real shownWidth: _shaped ? Math.round(Math.min(width, Math.max(minSide, img.implicitWidth * _scale))) : width
    readonly property real shownHeight: _shaped ? Math.round(Math.min(height, Math.max(minSide, img.implicitHeight * _scale))) : height
    Item {
        id: pic
        width: ri.shownWidth
        height: ri.shownHeight
        x: Math.round((ri.width - width) / 2)
        y: Math.round((ri.height - height) / 2)
        Image {
            id: img
            anchors.fill: parent
            fillMode: ri.fillMode
            autoTransform: true            // phone photos: the right way up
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
}
