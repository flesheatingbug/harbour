#!/usr/bin/env python3
"""Make the README / website screenshots without a desktop: Harbour runs off-screen on a
throw-away demo home (/tmp/harbour-shots/alex), so nothing of yours is shown or touched.

    python3 docs/make-screenshots.py [output folder]     (default: docs/)

Needs PySide6, Pillow and an icon theme (breeze / breeze-dark) installed."""
import json
import math
import os
import shutil
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else HERE
ROOT = "/tmp/harbour-shots"
DEMO = os.path.join(ROOT, "home", "alex")


def build_demo():
    shutil.rmtree(ROOT, ignore_errors=True)
    for d in ("Desktop", "Documents", "Downloads", "Music", "Pictures", "Public", "Templates", "Videos",
              "Projects", "Games", "Pictures/Camera", ".config/harbour", ".local/share", ".cache"):
        os.makedirs(os.path.join(DEMO, d), exist_ok=True)
    try:
        from PIL import Image, ImageDraw
        scenes = [("Holiday.jpg", ((255, 158, 94), (120, 60, 160))), ("Pictures/Mountains.jpg", ((70, 130, 200), (230, 240, 250))),
                  ("Pictures/Lake.jpg", ((20, 90, 120), (150, 210, 200))), ("Pictures/Sunset.jpg", ((250, 120, 60), (60, 30, 90))),
                  ("Pictures/Forest.jpg", ((30, 80, 50), (160, 200, 120))), ("Pictures/Beach.jpg", ((240, 220, 170), (60, 160, 210))),
                  ("Pictures/City at night.jpg", ((15, 20, 50), (90, 60, 140))), ("Pictures/Snow.jpg", ((210, 225, 240), (120, 150, 190))),
                  ("Desktop/Wallpaper.jpg", ((40, 60, 120), (200, 120, 180)))]
        for name, (a, b) in scenes:
            w, h = 960, 640
            im = Image.new("RGB", (w, h))
            dr = ImageDraw.Draw(im)
            for y in range(h):
                t = y / h
                dr.line([(0, y), (w, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
            # a few soft hills, so it reads as a photo at thumbnail size
            for k in range(3):
                pts = [(x, int(h * (0.55 + 0.12 * k) + 40 * math.sin(x / (90 + 30 * k) + k))) for x in range(0, w + 20, 20)]
                shade = tuple(max(0, int(c * (0.55 - 0.12 * k))) for c in b)
                dr.polygon(pts + [(w, h), (0, h)], fill=shade)
            im.save(os.path.join(DEMO, name), quality=88)
    except ImportError:
        pass
    files = {"Notes.txt": "Shopping list\n- milk\n- bread\n", "Project Plan.pdf": "%PDF-1.4\n% demo\n",
             "Budget.xlsx": "demo", "Documents/Report.docx": "demo", "Documents/Invoice 2026-11.pdf": "%PDF-1.4\n",
             "Documents/CV.odt": "demo", "Documents/Meeting notes.md": "# Notes\n", "Documents/Tax return.pdf": "%PDF-1.4\n",
             "Music/Track 01.mp3": "demo", "Music/Track 02.mp3": "demo", "Videos/Birthday.mp4": "demo",
             "Downloads/setup.AppImage": "demo", "Downloads/harbour.zip": "demo", "Projects/website/index.html": "<html></html>",
             "Projects/harbour/README.md": "# Harbour\n"}
    for name, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(DEMO, name)), exist_ok=True)
        open(os.path.join(DEMO, name), "w").write(text)
    os.makedirs(os.path.join(DEMO, "Documents", "Letters"), exist_ok=True)
    os.makedirs(os.path.join(DEMO, "Documents", "Receipts"), exist_ok=True)
    with zipfile.ZipFile(os.path.join(DEMO, "Backup.zip"), "w") as z:
        z.writestr("Backup/readme.txt", "demo backup")
    open(os.path.join(DEMO, ".config", "kdeglobals"), "w").write("[Icons]\nTheme=breeze-dark\n")
    state = {"pinned": [os.path.join(DEMO, "Projects"), os.path.join(DEMO, "Games")],
             "starred": [os.path.join(DEMO, "Holiday.jpg"), os.path.join(DEMO, "Documents")],
             "tagged": {os.path.join(DEMO, "Holiday.jpg"): ["Personal"], os.path.join(DEMO, "Project Plan.pdf"): ["Work"]},
             "cfg": {"autoCheckUpdates": False, "sbUnmounted": False, "showDetails": True, "viewMode": "grid",
                     "zoom": 72, "winW": 1360, "winH": 860, "reopenLast": False, "tabBar": "always"}}
    open(os.path.join(DEMO, ".config", "harbour", "state.json"), "w").write(json.dumps(state))


def main():
    build_demo()
    os.environ.update(HOME=DEMO, XDG_CONFIG_HOME=os.path.join(DEMO, ".config"),
                      XDG_DATA_HOME=os.path.join(DEMO, ".local/share"), XDG_CACHE_HOME=os.path.join(DEMO, ".cache"),
                      QT_QPA_PLATFORM=os.environ.get("QT_QPA_PLATFORM", "offscreen"), QT_SCALE_FACTOR=os.environ.get("QT_SCALE_FACTOR", "1.25"))
    os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
    sys.path.insert(0, os.path.dirname(HERE))
    sys.argv = [sys.argv[0], "--screenshots"]
    import harbour as H
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtQuickControls2 import QQuickStyle
    app = QGuiApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    QQuickStyle.setStyle("Basic")
    # off-screen Qt doesn't look in the system icon folders by itself
    QIcon.setThemeSearchPaths(QIcon.themeSearchPaths() + ["/usr/share/icons", "/usr/local/share/icons"])
    H.apply_kde_icon_theme()

    def spin(ms=600):
        end = time.monotonic() + ms / 1000
        while time.monotonic() < end:
            app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 30)
            time.sleep(0.01)

    engine, b, win = H.make_window(DEMO)
    win.setProperty("visible", True)
    win.setWidth(1360)
    win.setHeight(860)
    for d in ("Projects", "Documents", "Pictures"):           # each opens right after the current tab
        b.openTab(os.path.join(DEMO, d), False)
    spin(2500)                                   # thumbnails
    win.grabWindow().save(os.path.join(OUT, "screenshot-main.png"))

    b.switchTab(1)                               # Pictures, in a grid with thumbnails
    spin(2500)
    b.files.selectPath(os.path.join(DEMO, "Pictures", "Lake.jpg"))
    spin(1200)
    win.grabWindow().save(os.path.join(OUT, "screenshot-tabs.png"))

    b.switchTab(2)                               # Documents, details list
    b.setCfg("viewMode", "list")
    spin(1500)
    win.grabWindow().save(os.path.join(OUT, "screenshot-list.png"))

    # the transfers window, with two made-up copies running
    big = os.path.join(ROOT, "big")
    os.makedirs(big, exist_ok=True)
    for n in ("a.bin", "b.bin"):
        open(os.path.join(big, n), "wb").write(b"\0" * (1 << 20))
    os.makedirs(os.path.join(DEMO, "Backups"), exist_ok=True)
    b._start_op("copy", [os.path.join(DEMO, "Pictures")], os.path.join(DEMO, "Backups"))
    b._start_op("copy", [os.path.join(big, "a.bin")], os.path.join(DEMO, "Videos"))
    jids = list(b._jobs)[-2:]
    for jid in jids:
        b._jobs[jid]["run"].clear()
    spin(700)
    for k, jid in enumerate(jids):
        j = b._jobs[jid]
        f = (0.62, 0.37)[k]
        j.update({"total": 4.2e9 * (k + 1), "done": 4.2e9 * (k + 1) * f, "files_total": 226 + 150 * k,
                  "name": ("Lake.jpg", "Birthday.mp4")[k], "started": time.monotonic() - 40,
                  "graph": [(f * i / 60, 9.5e6 + 2.2e6 * math.sin(i / (4 + k)) + 1.2e6 * math.sin(i * 1.7)) for i in range(1, 61)],
                  "speed": (10.9e6, 7.4e6)[k]})
        if k == 1:
            j["srcs"] = [os.path.join(DEMO, "Downloads", "Birthday.mp4")]
        b._job_changed(j)
    spin(1200)
    for w in QGuiApplication.topLevelWindows():
        if w.objectName() == "transfers" and w.isVisible():
            w.grabWindow().save(os.path.join(OUT, "screenshot-transfers.png"))
    for jid in jids:
        b.cancelJob(jid)
    spin(800)
    print("screenshots written to", OUT)
    os._exit(0)


if __name__ == "__main__":
    main()
