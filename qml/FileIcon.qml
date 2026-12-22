import QtQuick

Item {
    id: fi
    property string iconName: "text-x-generic"
    property string url: ""
    property bool isDir: false
    property bool isImage: false
    property bool isPdf: false             // a PDF: url is its first-page thumbnail
    readonly property bool hasThumb: isImage || isPdf
    // a PDF that can't be read comes back as a 1x1 clear picture: show the icon then
    readonly property bool thumbOk: hasThumb && thumb.status === Image.Ready && thumb.imageWidth > 1
    property real size: 64
    property bool builtin: true
    property bool wide: true
    // the box a picture or PDF page has to fit in; it keeps its own shape inside it
    implicitWidth: hasThumb && wide ? Math.round(size * 1.45) : size
    // how wide what you see is
    readonly property real shownWidth: thumbOk ? thumb.shownWidth : size
    implicitHeight: size
    FolderGlyph {
        visible: fi.isDir && fi.builtin
        size: fi.size
        kind: fi.iconName
        anchors.centerIn: parent
    }
    Image {
        visible: !(fi.isDir && fi.builtin) && !fi.thumbOk
        anchors.centerIn: parent
        width: fi.size; height: fi.size
        sourceSize: Qt.size(fi.size * 2, fi.size * 2)
        source: visible ? "image://icon/" + fi.iconName : ""
        asynchronous: true
        smooth: true
    }
    RoundImage {
        id: thumb
        objectName: "thumb"
        visible: fi.thumbOk
        fit: true
        anchors.fill: parent
        radius: fi.isPdf ? Math.max(2, fi.size / 24) : Math.max(4, fi.size / 10)
        source: fi.hasThumb ? fi.url : ""
        // a PDF is drawn at the width of an upright page
        sourceSize: Qt.size((fi.isPdf ? Math.round(fi.size * 0.78) : fi.width) * 2, fi.height * 2)
    }
    Rectangle {                            // a hairline so a white page shows on a light theme
        visible: fi.isPdf && fi.thumbOk
        anchors.centerIn: parent
        width: thumb.shownWidth; height: thumb.shownHeight
        radius: thumb.radius
        color: "transparent"
        border.color: Qt.rgba(0, 0, 0, 0.18)
    }
}
