import QtQuick
import QtQuick.Window
import "Icons.js" as Ic

// One running operation (copy, move, delete …) in a small window of its own, like Windows 10's
// copy dialogs: several can run side by side, each with Pause / Resume and Stop. It isn't part of
// the main window, so it stays (and the work carries on) when Harbour's window is closed.
Window {
    id: jw
    required property int index
    required property int jobId
    required property string kind
    required property string heading
    required property string subtitle
    required property string file
    required property real progress
    required property string detail
    required property bool paused
    required property bool cancelling
    required property bool canPause
    required property bool quick
    required property bool waiting
    property var owner: null
    readonly property var t: fm.theme

    transientParent: null
    flags: Qt.Window | Qt.WindowTitleHint | Qt.WindowMinimizeButtonHint | Qt.WindowCloseButtonHint
    width: 460
    height: col.implicitHeight + 36
    minimumWidth: 380
    color: t.bg
    title: (progress > 0 ? Math.round(progress * 100) + "% · " : "") + jw.heading
    visible: false

    // quick jobs only show up if they take a moment; transfers straight away
    Timer {
        interval: jw.quick ? 700 : 150
        running: true
        onTriggered: jw.reveal()
    }
    property bool shownOnce: false
    // bottom right of the screen (above the taskbar), stacked upwards when there are several
    function reveal() {
        var o = jw.owner
        var g = o && o.visible ? fm.workArea(o.x + o.width / 2, o.y + o.height / 2)   // the screen without the taskbar
                               : fm.workArea(jw.x + jw.width / 2, jw.y + jw.height / 2)
        jw.x = Math.round(g.x + g.width - jw.width - 20)
        jw.y = Math.round(g.y + g.height - (jw.index + 1) * (jw.height + 14) - 6)
        jw.visible = true
        jw.shownOnce = true
    }
    // closing the window doesn't stop the work; it just hides (Stop does that), and it comes
    // back by itself when Harbour's main window is closed
    onClosing: (close) => { }
    Connections {
        target: jw.owner
        function onVisibleChanged() { if (jw.owner && !jw.owner.visible && jw.shownOnce && !jw.visible) jw.reveal() }
    }

    Column {
        id: col
        x: 20; y: 18
        width: jw.width - 40
        spacing: 9

        Row {
            spacing: 12
            width: parent.width
            Image { source: fm.appIcon; sourceSize: Qt.size(64, 64); width: 30; height: 30; anchors.verticalCenter: parent.verticalCenter }
            Column {
                width: parent.width - 42
                anchors.verticalCenter: parent.verticalCenter
                Text { width: parent.width; text: jw.heading; color: jw.t.text; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideMiddle }
                Text { visible: jw.subtitle !== ""; width: parent.width; text: jw.subtitle; color: jw.t.sub; font.pixelSize: 12; elide: Text.ElideMiddle }
            }
        }
        Item {
            width: parent.width; height: 18
            Text {
                anchors.left: parent.left; anchors.right: pct.left; anchors.rightMargin: 8
                text: jw.waiting ? "Waiting for your answer in Harbour…" : jw.file
                color: jw.waiting ? jw.t.accentText : jw.t.sub; font.pixelSize: 13; elide: Text.ElideMiddle
            }
            Text { id: pct; anchors.right: parent.right; text: jw.progress > 0 ? Math.round(jw.progress * 100) + "%" : ""; color: jw.t.sub; font.pixelSize: 13 }
        }
        Rectangle {
            width: parent.width; height: 6; radius: 3
            color: jw.t.track
            clip: true
            Rectangle {
                visible: jw.progress > 0
                width: parent.width * jw.progress; height: parent.height; radius: 3
                color: jw.paused ? jw.t.sub : jw.t.accent
                Behavior on width { NumberAnimation { duration: 150 } }
            }
            Rectangle {   // still counting what to copy
                visible: jw.progress <= 0 && !jw.paused
                width: parent.width * 0.3; height: parent.height; radius: 3
                color: jw.t.accent
                SequentialAnimation on x {
                    running: jw.visible && jw.progress <= 0 && !jw.paused
                    loops: Animation.Infinite
                    NumberAnimation { from: -col.width * 0.3; to: col.width; duration: 1100 }
                }
            }
        }
        Text { width: parent.width; text: jw.detail; color: jw.t.sub; font.pixelSize: 12; elide: Text.ElideRight }
        Row {
            anchors.right: parent.right
            spacing: 8
            GButton {
                visible: jw.canPause
                enabled: !jw.cancelling
                implicitHeight: 32
                glyph: jw.paused ? "M8 5.5v13l10.5-6.5z" : "M8 5.5v13 M16 5.5v13"
                text: jw.paused ? "Resume" : "Pause"
                onClicked: jw.paused ? fm.resumeJob(jw.jobId) : fm.pauseJob(jw.jobId)
            }
            GButton {
                enabled: !jw.cancelling
                implicitHeight: 32
                glyph: Ic.close
                text: jw.cancelling ? "Stopping…" : "Stop"
                onClicked: fm.cancelJob(jw.jobId)
            }
        }
    }
}
