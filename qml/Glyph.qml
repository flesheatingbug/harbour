import QtQuick
import QtQuick.Shapes

// Resolution-independent stroke icon drawn from a 24x24 SVG path
Item {
    id: g
    property string d: ""
    property color color: fm.theme.icon
    property bool filled: false
    property real stroke: 1.7
    property real size: 20
    implicitWidth: size
    implicitHeight: size
    Shape {
        width: 24; height: 24
        scale: g.size / 24
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: g.filled ? "transparent" : g.color
            strokeWidth: g.filled ? 0 : g.stroke
            fillColor: g.filled ? g.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: g.d || "M0 0" }
        }
    }
}
