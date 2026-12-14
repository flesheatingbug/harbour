import QtQuick

Item {
    id: fi
    property string iconName: "text-x-generic"
    property string url: ""
    property bool isDir: false
    property bool isImage: false
    property bool isPdf: false             // a PDF: url is its first-page thumbnail
    readonly property bool hasThumb: isImage || isPdf
    property real size: 64
    property bool builtin: true
    property bool wide: true
    implicitWidth: isPdf ? Math.round(size * 0.78) : isImage && wide ? Math.round(size * 1.45) : size
    implicitHeight: size
    FolderGlyph {
        visible: fi.isDir && fi.builtin
        size: fi.size
        kind: fi.iconName
        anchors.centerIn: parent
    }
    Image {
        visible: !(fi.isDir && fi.builtin) && (!fi.hasThumb || thumb.status !== Image.Ready)
        anchors.centerIn: parent
        width: fi.size; height: fi.size
        sourceSize: Qt.size(fi.size * 2, fi.size * 2)
        source: visible ? "image://icon/" + fi.iconName : ""
        asynchronous: true
        smooth: true
    }
    RoundImage {
        id: thumb
        visible: fi.hasThumb
        anchors.fill: parent
        radius: fi.isPdf ? Math.max(2, fi.size / 24) : Math.max(4, fi.size / 10)
        source: fi.hasThumb ? fi.url : ""
        sourceSize: Qt.size(fi.width * 2, fi.height * 2)
    }
    Rectangle {                            // a hairline so a white page shows on a light theme
        visible: fi.isPdf && thumb.status === Image.Ready
        anchors.fill: parent
        radius: thumb.radius
        color: "transparent"
        border.color: Qt.rgba(0, 0, 0, 0.18)
    }
}
