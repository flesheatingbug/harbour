import QtQuick
import QtQuick.Shapes

Item {
    id: fg
    property real size: 64
    property string kind: "folder"
    implicitWidth: size
    implicitHeight: size
    readonly property var emblems: ({
        "folder-pictures": "M21 25h22v15H21z M21 37l6-6 5 5 3-3 8 8",
        "folder-music": "M29 40V27l11-2v12 M26 40a3 3 0 1 0 6 0a3 3 0 1 0-6 0z M37 37a3 3 0 1 0 6 0a3 3 0 1 0-6 0z",
        "folder-videos": "M26 25v17l14-8.5z",
        "folder-download": "M32 24v15 M25.5 33l6.5 6.5 6.5-6.5 M24 43h16",
        "folder-documents": "M26 24h9l5 5v14H26z M29 33h8 M29 37h8",
        "user-desktop": "M22 25h20v13H22z M28 43h8 M32 38v5",
        "folder-templates": "M24 25h16v18H24z M24 31h16 M30 31v12",
        "folder-publicshare": "M28 30a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0z M23 43c1-5 4.5-7 8.5-7s7.5 2 8.5 7",
        "user-home": "M23 34l9-8 9 8 M26 32v10h12V32"
    })
    Shape {
        width: 64; height: 64
        scale: fg.size / 64
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: 0; strokeColor: "transparent"
            fillColor: "#2f6fe0"
            PathSvg { path: "M5 15a4 4 0 0 1 4-4h14l5 5h27a4 4 0 0 1 4 4v28a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z" }
        }
        ShapePath {
            strokeWidth: 0; strokeColor: "transparent"
            fillGradient: LinearGradient {
                x1: 0; y1: 20; x2: 0; y2: 54
                GradientStop { position: 0; color: "#63a8ff" }
                GradientStop { position: 1; color: "#3a83f4" }
            }
            PathSvg { path: "M5 24a4 4 0 0 1 4-4h46a4 4 0 0 1 4 4v24a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z" }
        }
        ShapePath {
            strokeColor: fg.emblems[fg.kind] ? Qt.rgba(1, 1, 1, 0.85) : "transparent"
            strokeWidth: 2.4
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: fg.emblems[fg.kind] || "M0 0" }
        }
    }
}
