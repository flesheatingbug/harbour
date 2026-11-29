import QtQuick

Item {
    id: fi
    property string iconName: "text-x-generic"
    property string url: ""
    property bool isDir: false
    property bool isImage: false
    property real size: 64
    property bool builtin: true
    property bool wide: true
    implicitWidth: isImage && wide ? Math.round(size * 1.45) : size
    implicitHeight: size
    FolderGlyph {
        visible: fi.isDir && fi.builtin
        size: fi.size
        kind: fi.iconName
        anchors.centerIn: parent
    }
    Image {
        visible: !(fi.isDir && fi.builtin) && (!fi.isImage || thumb.status !== Image.Ready)
        anchors.centerIn: parent
        width: fi.size; height: fi.size
        sourceSize: Qt.size(fi.size * 2, fi.size * 2)
        source: visible ? "image://icon/" + fi.iconName : ""
        asynchronous: true
        smooth: true
    }
    RoundImage {
        id: thumb
        visible: fi.isImage
        anchors.fill: parent
        radius: Math.max(4, fi.size / 10)
        source: fi.isImage ? fi.url : ""
        sourceSize: Qt.size(fi.width * 2, fi.height * 2)
    }
}
