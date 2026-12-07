import QtQuick

// Click-and-drag on empty space in a GridView/ListView to select a box of items.
// Layering inside the view: items (contentItem, z 1) > this area (z 0) > the Flickable itself.
// (A negative z would put this *under* the Flickable, which then swallows every press.)
MouseArea {
    id: rb
    property Flickable view
    property bool isGrid: true
    property bool columnFlow: false     // a grid that fills top to bottom, then left to right (scrolls sideways)
    property real rowHeight: 40
    onViewChanged: if (view) view.contentItem.z = 1
    signal emptyClicked()
    signal emptyRightClicked()
    signal rowClicked(int index, var mouse)        // click on an item's blank area (not its icon/name)
    signal rowDoubleClicked(int index)
    signal startedPress()

    function indexAtPoint(x, y) {
        var p = mapToItem(view.contentItem, x, y)
        return view.indexAt(p.x, p.y)
    }

    parent: view
    anchors.fill: parent
    z: 0
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    preventStealing: true

    property point start: Qt.point(0, 0)       // in view.contentItem coordinates
    property point cur: Qt.point(0, 0)
    property point lastPos: Qt.point(0, 0)     // in view coordinates
    property bool banding: false
    property bool justBanded: false
    property bool additive: false

    function select() {
        var x0 = Math.min(start.x, cur.x), x1 = Math.max(start.x, cur.x)
        var y0 = Math.min(start.y, cur.y), y1 = Math.max(start.y, cur.y)
        var rows = []
        var n = files.count
        if (isGrid) {
            var cw = view.cellWidth, ch = view.cellHeight
            if (cw <= 0 || ch <= 0) return
            var cols = Math.max(1, Math.floor(view.width / cw))
            var perCol = Math.max(1, Math.floor(view.height / ch))
            var c0 = Math.max(0, Math.floor(x0 / cw)), c1 = columnFlow ? Math.floor(x1 / cw) : Math.min(cols - 1, Math.floor(x1 / cw))
            var r0 = Math.max(0, Math.floor(y0 / ch)), r1 = columnFlow ? Math.min(perCol - 1, Math.floor(y1 / ch)) : Math.floor(y1 / ch)
            for (var r = r0; r <= r1; r++)
                for (var c = c0; c <= c1; c++) {
                    // only count cells the box actually reaches into (ignore the 4px gutters)
                    if (x1 < c * cw + 6 || x0 > (c + 1) * cw - 6 || y1 < r * ch + 6 || y0 > (r + 1) * ch - 6) continue
                    var i = columnFlow ? c * perCol + r : r * cols + c
                    if (i >= 0 && i < n) rows.push(i)
                }
        } else {
            var a = Math.max(0, Math.floor(y0 / rowHeight)), b = Math.min(n - 1, Math.floor(y1 / rowHeight))
            if (y1 >= 0) for (var k = a; k <= b; k++) rows.push(k)
        }
        files.bandSelect(rows)
    }

    onPressed: (m) => {
        startedPress()
        if (m.button !== Qt.LeftButton) return
        start = mapToItem(view.contentItem, m.x, m.y)
        cur = start
        lastPos = Qt.point(m.x, m.y)
        additive = !!(m.modifiers & (Qt.ControlModifier | Qt.ShiftModifier))
        banding = false
    }
    onPositionChanged: (m) => {
        if (!(pressedButtons & Qt.LeftButton)) return
        lastPos = Qt.point(m.x, m.y)
        cur = mapToItem(view.contentItem, m.x, m.y)
        if (!banding && Math.abs(cur.x - start.x) + Math.abs(cur.y - start.y) > 6) {
            banding = true
            files.beginBand(additive)
        }
        if (banding) select()
    }
    onReleased: {
        if (banding) { banding = false; justBanded = true }
    }
    onClicked: (m) => {
        if (justBanded) { justBanded = false; return }
        var i = indexAtPoint(m.x, m.y)
        if (i >= 0 && m.button === Qt.LeftButton) { rowClicked(i, m); return }
        if (m.button === Qt.RightButton) emptyRightClicked()
        else if (!(m.modifiers & (Qt.ControlModifier | Qt.ShiftModifier))) emptyClicked()
    }
    onDoubleClicked: (m) => {
        var i = indexAtPoint(m.x, m.y)
        if (i >= 0 && m.button === Qt.LeftButton) rowDoubleClicked(i)
    }

    // scroll while dragging near the top/bottom edge
    Timer {
        interval: 30
        repeat: true
        running: rb.banding
        onTriggered: {
            var v = rb.view, step = 0
            if (rb.columnFlow) {        // sideways near the left/right edge
                if (rb.lastPos.x < 40) step = -Math.max(4, (40 - rb.lastPos.x) / 2)
                else if (rb.lastPos.x > v.width - 40) step = Math.max(4, (rb.lastPos.x - v.width + 40) / 2)
                if (step === 0) return
                var maxX = v.originX + v.contentWidth - v.width
                var nx = Math.max(v.originX, Math.min(maxX, v.contentX + step))
                if (nx === v.contentX) return
                v.contentX = nx
                rb.cur = rb.mapToItem(v.contentItem, rb.lastPos.x, rb.lastPos.y)
                rb.select()
                return
            }
            if (rb.lastPos.y < 40) step = -Math.max(4, (40 - rb.lastPos.y) / 2)
            else if (rb.lastPos.y > v.height - 40) step = Math.max(4, (rb.lastPos.y - v.height + 40) / 2)
            if (step === 0) return
            var maxY = v.originY + v.contentHeight - v.height
            var ny = Math.max(v.originY, Math.min(maxY, v.contentY + step))
            if (ny === v.contentY) return
            v.contentY = ny
            rb.cur = rb.mapToItem(v.contentItem, rb.lastPos.x, rb.lastPos.y)
            rb.select()
        }
    }

    // the selection box, drawn above the items
    Rectangle {
        parent: rb.view
        z: 50
        visible: rb.banding
        readonly property point a: { rb.view.contentY; rb.view.contentX; return rb.mapFromItem(rb.view.contentItem, rb.start.x, rb.start.y) }
        readonly property point b: { rb.view.contentY; rb.view.contentX; return rb.mapFromItem(rb.view.contentItem, rb.cur.x, rb.cur.y) }
        x: Math.min(a.x, b.x)
        y: Math.min(a.y, b.y)
        width: Math.abs(b.x - a.x)
        height: Math.abs(b.y - a.y)
        radius: 4
        color: fm.theme.accentSoft
        border.color: fm.theme.accent
        border.width: 1
    }
}
