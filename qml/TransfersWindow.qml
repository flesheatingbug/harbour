import QtQuick
import QtQuick.Window
import "Icons.js" as Ic

// Every running copy, move, delete … in one window of its own, like Windows' "Running actions"
// dialog: each one has a heading, its % complete, Pause/Resume and Stop, and (with More details)
// a speed graph with the name, time remaining and items remaining. It isn't part of the main
// window, so it stays (and the work carries on) when Harbour's window is closed.
Window {
    id: tw
    objectName: "transfers"
    property var owner: null
    readonly property var t: fm.theme
    readonly property bool details: fm.cfg.transferDetails !== false
    readonly property int count: jobs.count
    property bool shownOnce: false
    property real firstProgress: 0
    // a name clash one of the actions is asking about: shown as part of that action
    property var ask: ({})
    readonly property int askJob: ask.jobId || 0
    readonly property bool asking: askJob > 0 && fm.conflict.jobId === askJob

    transientParent: null
    flags: Qt.Window | Qt.WindowTitleHint | Qt.WindowMinimizeButtonHint | Qt.WindowCloseButtonHint
    width: 500
    minimumWidth: 400
    height: Math.min(body.implicitHeight, maxH)
    property real maxH: 700
    color: t.bg
    title: asking ? "“" + ask.name + "” already exists"
         : count > 1 ? count + " running actions"
                     : (count === 1 ? (firstProgress > 0 ? Math.round(firstProgress * 100) + "% · " : "")
                                      + (rep.count ? rep.itemAt(0).headingText : "") : "Harbour")
    visible: false

    function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }

    // bottom right of the screen, above the taskbar
    function place() {
        var o = tw.owner
        var g = o && o.visible ? fm.workArea(o.x + o.width / 2, o.y + o.height / 2)
                               : fm.workArea(tw.x + tw.width / 2, tw.y + tw.height / 2)
        tw.maxH = Math.max(240, g.height - 40)
        tw.x = Math.round(g.x + g.width - tw.width - 20)
        tw.y = Math.round(g.y + g.height - tw.height - 20)
    }
    // a new action brings the window back (shown, not minimised, in front), with the new one on top
    function reveal() {
        if (tw.count === 0) return
        if (!tw.visible || tw.visibility === Window.Minimized) {
            place()
            tw.showNormal()
        }
        tw.raise()
        tw.shownOnce = true
    }
    onHeightChanged: if (visible) Qt.callLater(place)
    onCountChanged: if (count === 0) { visible = false; shownOnce = false }
    // closing hides it (Stop is what stops the work); it comes back when Harbour's window closes
    Connections {
        target: tw.owner
        function onVisibleChanged() { if (tw.owner && !tw.owner.visible && tw.shownOnce && !tw.visible) tw.reveal() }
    }
    // … unless there's a question on it: then it stays on the taskbar, or the copy would wait unseen
    onClosing: if (asking) Qt.callLater(tw.showMinimized)
    Connections {
        target: fm
        function onConflictChanged() {
            if (!fm.conflict.jobId) { askDone.restart(); return }
            askDone.stop()
            tw.ask = fm.conflict
            tw.reveal()
            tw.requestActivate()
        }
    }
    // the next clash often follows at once: keep the space so the window doesn't shrink and grow
    Timer { id: askDone; interval: 300; onTriggered: tw.ask = ({}) }
    // with several actions running, bring the one that asks into view
    function showAsk(item) {
        var most = Math.max(0, flick.contentHeight - flick.height)
        flick.contentY = Math.max(0, Math.min(item.y, most))
    }

    // a transfer shows straight away, a quick job (delete, trash …) only if it takes a moment
    Instantiator {
        model: jobs
        delegate: QtObject {
            required property bool quick
            property Timer timer: Timer {
                interval: quick ? 700 : 150
                running: true
                onTriggered: tw.reveal()
            }
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: body.implicitHeight
        clip: true
        interactive: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: body
            width: tw.width
            topPadding: 16
            bottomPadding: 6

            Text {
                visible: tw.count > 1
                x: 20
                width: tw.width - 40
                bottomPadding: 6
                text: tw.count + " running actions"
                color: tw.t.text; font.pixelSize: 18; font.weight: Font.DemiBold
            }

            Repeater {
                id: rep
                model: jobs
                delegate: Item {
                    id: jd
                    required property int index
                    required property int jobId
                    required property string kind
                    required property string heading
                    required property string verbText
                    required property string what
                    required property string fromName
                    required property string toName
                    required property string file
                    required property real progress
                    required property bool paused
                    required property bool cancelling
                    required property bool canPause
                    required property var graph
                    required property real speed
                    required property string speedText
                    required property string timeLeft
                    required property string itemsLeft
                    readonly property string headingText: heading
                    readonly property bool asking: tw.askJob === jobId
                    width: tw.width
                    height: jc.y + jc.implicitHeight + 14
                    onProgressChanged: if (index === 0) tw.firstProgress = progress
                    Component.onCompleted: if (index === 0) tw.firstProgress = progress
                    onIndexChanged: if (index === 0) tw.firstProgress = progress

                    Rectangle {   // separator between actions
                        visible: jd.index > 0
                        x: 20; width: parent.width - 40; height: 1
                        color: tw.t.line
                    }

                    Column {
                        id: jc
                        x: 20; y: jd.index > 0 ? 12 : 0
                        width: parent.width - 40
                        spacing: 6

                        Text {
                            width: parent.width
                            textFormat: Text.StyledText
                            elide: Text.ElideMiddle
                            color: tw.t.sub; font.pixelSize: 13
                            linkColor: tw.t.accentText
                            text: {
                                var a = tw.t.accentText
                                var s = tw.esc(jd.verbText) + " " + tw.esc(jd.what)
                                if (jd.fromName) s += " from <font color='" + a + "'>" + tw.esc(jd.fromName) + "</font>"
                                if (jd.toName) s += " to <font color='" + a + "'>" + tw.esc(jd.toName) + "</font>"
                                return s
                            }
                        }
                        Item {
                            width: parent.width
                            height: 34
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left
                                anchors.right: btns.left; anchors.rightMargin: 8
                                elide: jd.asking ? Text.ElideMiddle : Text.ElideRight
                                textFormat: Text.PlainText
                                text: jd.cancelling ? "Stopping…"
                                    : jd.asking ? (tw.ask.isDir === true ? "A folder named “" : "“") + tw.ask.name + "” already exists"
                                    : jd.paused ? (jd.progress > 0 ? Math.round(jd.progress * 100) + "% complete · Paused" : "Paused")
                                    : jd.progress > 0 ? Math.round(jd.progress * 100) + "% complete"
                                    : (jd.kind === "copy" || jd.kind === "move" ? "Getting ready…" : "Working…")
                                color: tw.t.text
                                font.pixelSize: tw.details ? 18 : 15
                                font.weight: Font.Normal
                            }
                            Row {
                                id: btns
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                IconBtn {
                                    objectName: "pauseBtn"
                                    visible: jd.canPause && !jd.asking
                                    enabled: !jd.cancelling
                                    implicitWidth: 34; implicitHeight: 32
                                    glyph: jd.paused ? Ic.play : "M9 6.5v11 M15 6.5v11"
                                    filled: jd.paused
                                    glyphSize: 18
                                    tip: jd.paused ? "Resume" : "Pause"
                                    onClicked: jd.paused ? fm.resumeJob(jd.jobId) : fm.pauseJob(jd.jobId)
                                }
                                IconBtn {
                                    enabled: !jd.cancelling
                                    implicitWidth: 34; implicitHeight: 32
                                    glyph: Ic.close
                                    glyphSize: 18
                                    danger: true
                                    tip: "Stop"
                                    onClicked: fm.cancelJob(jd.jobId)
                                }
                            }
                        }

                        // ---- a name clash: the question takes the place of the graph and details
                        Loader {
                            active: jd.asking
                            visible: active
                            width: parent.width
                            sourceComponent: ConflictPanel {
                                info: tw.ask
                                enabled: tw.asking && !jd.cancelling
                                onAnswered: (choice, applyAll) => fm.resolveConflict(choice, applyAll)
                            }
                            onLoaded: Qt.callLater(tw.showAsk, jd)
                        }

                        // ---- speed graph: filled up to how far along the copy is, with the
                        // current speed as a line across it
                        Rectangle {
                            id: graphBox
                            visible: tw.details && !jd.asking && (jd.kind === "copy" || jd.kind === "move" || jd.kind === "extract")
                            width: parent.width
                            height: 78
                            radius: 6
                            color: tw.t.card
                            border.color: tw.t.border
                            clip: true
                            Canvas {
                                id: cv
                                anchors.fill: parent
                                anchors.margins: 1
                                property var g: jd.graph
                                property real p: jd.progress
                                property real sp: jd.speed
                                property bool pz: jd.paused
                                property var th: tw.t
                                onGChanged: requestPaint()
                                onPChanged: requestPaint()
                                onSpChanged: requestPaint()
                                onPzChanged: requestPaint()
                                onThChanged: requestPaint()
                                onWidthChanged: requestPaint()
                                onPaint: {
                                    var ctx = getContext("2d")
                                    var W = width, H = height
                                    ctx.reset()
                                    // faint grid
                                    ctx.strokeStyle = tw.t.line
                                    ctx.lineWidth = 1
                                    for (var gx = 1; gx < 10; gx++) {
                                        var xx = Math.round(W * gx / 10) + 0.5
                                        ctx.beginPath(); ctx.moveTo(xx, 0); ctx.lineTo(xx, H); ctx.stroke()
                                    }
                                    for (var gy = 1; gy < 4; gy++) {
                                        var yy = Math.round(H * gy / 4) + 0.5
                                        ctx.beginPath(); ctx.moveTo(0, yy); ctx.lineTo(W, yy); ctx.stroke()
                                    }
                                    var pts = g || []
                                    var pw = Math.max(0, Math.min(1, p)) * W
                                    // the part that's done
                                    ctx.fillStyle = tw.t.accentSoft
                                    ctx.fillRect(0, 0, pw, H)
                                    var mx = 0
                                    for (var i = 0; i < pts.length; i++) mx = Math.max(mx, pts[i][1])
                                    if (mx <= 0) return
                                    mx *= 1.25
                                    var top = 8
                                    function yOf(v) { return H - (H - top) * v / mx }
                                    ctx.beginPath()
                                    ctx.moveTo(0, H)
                                    ctx.lineTo(0, yOf(pts[0][1]))
                                    for (i = 0; i < pts.length; i++) ctx.lineTo(pts[i][0] * W, yOf(pts[i][1]))
                                    ctx.lineTo(pw, yOf(pts[pts.length - 1][1]))
                                    ctx.lineTo(pw, H)
                                    ctx.closePath()
                                    ctx.fillStyle = Qt.rgba(tw.t.accent.r, tw.t.accent.g, tw.t.accent.b, pz ? 0.25 : 0.55)
                                    ctx.fill()
                                    ctx.beginPath()
                                    ctx.moveTo(0, yOf(pts[0][1]))
                                    for (i = 0; i < pts.length; i++) ctx.lineTo(pts[i][0] * W, yOf(pts[i][1]))
                                    ctx.lineTo(pw, yOf(pts[pts.length - 1][1]))
                                    ctx.strokeStyle = tw.t.accent
                                    ctx.lineWidth = 1.5
                                    ctx.stroke()
                                    // current speed across the whole graph
                                    if (sp > 0 && !pz) {
                                        var ly = Math.round(yOf(sp)) + 0.5
                                        ctx.beginPath(); ctx.moveTo(0, ly); ctx.lineTo(W, ly)
                                        ctx.strokeStyle = tw.t.text
                                        ctx.lineWidth = 1
                                        ctx.stroke()
                                    }
                                }
                            }
                            Text {
                                visible: jd.speedText !== ""
                                anchors.right: parent.right; anchors.rightMargin: 8
                                y: 4
                                text: "Speed: " + jd.speedText
                                color: tw.t.text; font.pixelSize: 12
                                style: Text.Outline; styleColor: tw.t.card
                            }
                        }
                        // ---- the simple bar (Fewer details, or jobs without a byte count)
                        Rectangle {
                            visible: !graphBox.visible && !jd.asking
                            width: parent.width; height: 6; radius: 3
                            color: tw.t.track
                            clip: true
                            Rectangle {
                                visible: jd.progress > 0
                                width: parent.width * jd.progress; height: parent.height; radius: 3
                                color: jd.paused ? tw.t.sub : tw.t.accent
                                Behavior on width { NumberAnimation { duration: 150 } }
                            }
                            Rectangle {   // still counting what to do
                                visible: jd.progress <= 0 && !jd.paused
                                width: parent.width * 0.3; height: parent.height; radius: 3
                                color: tw.t.accent
                                SequentialAnimation on x {
                                    running: tw.visible && jd.progress <= 0 && !jd.paused
                                    loops: Animation.Infinite
                                    NumberAnimation { from: -jc.width * 0.3; to: jc.width; duration: 1100 }
                                }
                            }
                        }
                        Grid {
                            visible: tw.details && !jd.asking
                            columns: 2
                            columnSpacing: 14
                            rowSpacing: 3
                            width: parent.width
                            Text { visible: jd.file !== ""; text: "Name:"; color: tw.t.sub; font.pixelSize: 13 }
                            Text { visible: jd.file !== ""; width: jc.width - 130; text: jd.file; color: tw.t.text; font.pixelSize: 13; elide: Text.ElideMiddle }
                            Text { visible: jd.timeLeft !== ""; text: "Time remaining:"; color: tw.t.sub; font.pixelSize: 13 }
                            Text { visible: jd.timeLeft !== ""; width: jc.width - 130; text: jd.timeLeft; color: tw.t.text; font.pixelSize: 13; elide: Text.ElideRight }
                            Text { visible: jd.itemsLeft !== ""; text: "Items remaining:"; color: tw.t.sub; font.pixelSize: 13 }
                            Text { visible: jd.itemsLeft !== ""; width: jc.width - 130; text: jd.itemsLeft; color: tw.t.text; font.pixelSize: 13; elide: Text.ElideRight }
                        }
                    }
                }
            }

            // ---- More / Fewer details
            Item {
                visible: tw.askJob === 0 || tw.count > 1      // nothing to fold away under a lone question
                width: tw.width
                height: 40
                Rectangle { x: 0; width: parent.width; height: 1; color: tw.t.line }
                Rectangle {
                    x: 12; anchors.verticalCenter: parent.verticalCenter
                    width: tg.implicitWidth + 16; height: 28; radius: 6
                    color: tma.pressed ? tw.t.press : tma.containsMouse ? tw.t.hover : "transparent"
                    Row {
                        id: tg
                        x: 6; anchors.verticalCenter: parent.verticalCenter
                        spacing: 6
                        Glyph {
                            anchors.verticalCenter: parent.verticalCenter
                            d: tw.details ? "M7 14l5-5 5 5" : Ic.chevDown
                            size: 16
                            color: tw.t.sub
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: tw.details ? "Fewer details" : "More details"
                            color: tw.t.sub; font.pixelSize: 13
                        }
                    }
                    MouseArea {
                        id: tma
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: fm.setCfg("transferDetails", !tw.details)
                    }
                }
            }
        }
    }
}
