#!/usr/bin/env python3
"""Harbour - a modern file manager for KDE Plasma (PySide6 + QML)."""

import time
_T_START = time.time()            # for the start-up timings
import base64
import configparser
import errno
import datetime
import json
import os
import re
import shlex
import signal
import socket
import shutil
import stat
import subprocess
import tarfile
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

from PySide6.QtCore import (QAbstractListModel, QByteArray, QFileInfo,
                            QFileSystemWatcher, QMimeData, QMimeDatabase,
                            QModelIndex, QObject, QProcess, QStorageInfo, Qt,
                            QTimer, QUrl, Property, Signal, Slot)
from PySide6.QtCore import QFile, QProcessEnvironment
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon, QImage, QImageIOHandler, QImageReader, QWindow
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import (QQuickAsyncImageProvider, QQuickImageProvider, QQuickImageResponse,
                              QQuickTextureFactory, QQuickWindow)
from PySide6.QtQuickControls2 import QQuickStyle

IS_WIN = sys.platform == "win32"
APP_ID = "harbour"
APP_VERSION = "2.20.0"
DEFAULT_REPO = "flesheatingbug/harbour"
HOME = Path.home().as_posix() if IS_WIN else str(Path.home())
CONFIG_DIR = (Path(os.environ.get("APPDATA", HOME)) / "Harbour" if IS_WIN
              else Path(os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config"))) / APP_ID)
UID = os.getuid() if hasattr(os, "getuid") else 0
FROZEN = bool(getattr(sys, "frozen", False))          # the packaged Windows app
APP_DIR = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))


def np(p):
    """Paths the way Harbour keeps them: forward slashes on Windows too (C:/Users/…, //server/share)."""
    if IS_WIN and p:
        p = p.replace("\\", "/")
        if re.fullmatch(r"[A-Za-z]:", p):
            p += "/"
        if re.match(r"^[a-z]:/", p):
            p = p[0].upper() + p[1:]
    return p


def shown_path(p):
    """A path the way the user expects to see and type it: backslashes on Windows (C:\\Users\\…, \\\\server\\share)."""
    if IS_WIN and is_local(p):
        return p.replace("/", "\\")
    return p


def is_local(p):
    """A real folder or file path (not trash:, network:, tag:… places)."""
    return bool(p) and (p.startswith("/") or (IS_WIN and re.match(r"^[A-Za-z]:/", p) is not None))


def is_root(p):
    if p == "/":
        return True
    return IS_WIN and (re.fullmatch(r"[A-Za-z]:/?", p) is not None or re.fullmatch(r"//[^/]+/[^/]+/?", p) is not None)


def parent_dir(p):
    """The folder above p, or p itself at the top of a drive."""
    if is_root(p):
        return p
    return np(os.path.dirname(p.rstrip("/"))) or "/"
DATA_HOME = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local", "share"))
TRASH_DIR = os.path.join(DATA_HOME, "Trash")

DEFAULT_TAGS = [
    {"name": "Work", "color": "#3b82f6"},
    {"name": "Personal", "color": "#22c55e"},
    {"name": "Media", "color": "#a855f7"},
    {"name": "Important", "color": "#f59e0b"},
]
# colours a place in the sidebar can be given (right-click › Colour)
FOLDER_COLOURS = [{"name": "Blue", "color": "#3b82f6"}, {"name": "Green", "color": "#22c55e"},
                  {"name": "Teal", "color": "#14b8a6"}, {"name": "Purple", "color": "#a855f7"},
                  {"name": "Pink", "color": "#ec4899"}, {"name": "Red", "color": "#ef4444"},
                  {"name": "Orange", "color": "#f97316"}, {"name": "Yellow", "color": "#eab308"},
                  {"name": "Grey", "color": "#8b93a1"}]
TAG_PALETTE = ["#3b82f6", "#22c55e", "#a855f7", "#f59e0b", "#ef4444", "#14b8a6", "#ec4899", "#eab308"]

NETWORK_FS = {"cifs", "smb3", "smbfs", "nfs", "nfs4", "fuse.sshfs", "sshfs", "davfs", "fuse.davfs2", "9p"}
CLOUD_FS = {"fuse.rclone", "rclone"}
SKIP_FS = {"tmpfs", "devtmpfs", "squashfs", "overlay", "efivarfs", "proc", "sysfs", "autofs",
           "ramfs", "fuse.portal", "fuse.gvfsd-fuse", "cgroup", "cgroup2", "debugfs", "tracefs",
           "securityfs", "pstore", "bpf", "configfs", "mqueue", "hugetlbfs", "fusectl", "binfmt_misc",
           "nsfs", "fuse.kio-fuse", "vfat"}
THEMES = {
    "Dark Grey": {"bg": "#202020", "sidebar": "#1a1a1a", "panel": "#1c1c1c", "card": "#2b2b2b",
                  "field": "#292929", "menu": "#2c2c2c", "dialog": "#252525", "text": "#ececec",
                  "sub": "#a3a3a3", "dim": "#6e6e6e", "icon": "#d4d4d4", "dark": True},
    "Graphite": {"bg": "#2a2b2e", "sidebar": "#232427", "panel": "#26272a", "card": "#36373b",
                 "field": "#333438", "menu": "#37383c", "dialog": "#2f3033", "text": "#eeeeef",
                 "sub": "#a9aab0", "dim": "#75767c", "icon": "#dadbe0", "dark": True},
    "Midnight Blue": {"bg": "#1b2230", "sidebar": "#161c28", "panel": "#19202c", "card": "#243048",
                      "field": "#222a3a", "menu": "#232b3b", "dialog": "#202838", "text": "#e9eef6",
                      "sub": "#98a3b5", "dim": "#6b7587", "icon": "#dfe6f0", "dark": True},
    "Nord": {"bg": "#2e3440", "sidebar": "#292e39", "panel": "#2b313c", "card": "#3b4252",
             "field": "#3b4252", "menu": "#3b4252", "dialog": "#343a46", "text": "#eceff4",
             "sub": "#aab3c5", "dim": "#7b8496", "icon": "#d8dee9", "dark": True},
    "OLED Black": {"bg": "#000000", "sidebar": "#070707", "panel": "#0a0a0a", "card": "#161616",
                   "field": "#141414", "menu": "#171717", "dialog": "#111111", "text": "#f2f2f2",
                   "sub": "#9b9b9b", "dim": "#666666", "icon": "#dddddd", "dark": True},
    "Light": {"bg": "#f4f4f5", "sidebar": "#eaeaec", "panel": "#efeff1", "card": "#ffffff",
              "field": "#ffffff", "menu": "#ffffff", "dialog": "#fafafa", "text": "#1c1c1e",
              "sub": "#5f6368", "dim": "#9aa0a6", "icon": "#3c4043", "dark": False},
}
ACCENTS = ["#2d7ff9", "#0ea5e9", "#14b8a6", "#22c55e", "#a855f7", "#ec4899", "#ef4444",
           "#f97316", "#eab308", "#64748b"]
QA_COLORS = {"PICTURES": "#5b8def", "MUSIC": "#3b6cf0", "VIDEOS": "#7c5cf5",
             "DOWNLOAD": "#14b8a6", "DOCUMENTS": "#3b82f6"}

DEFAULT_CFG = {
    "theme": "Dark Grey", "accent": "#2d7ff9", "viewMode": "grid", "zoom": 72,
    "showDetails": True, "builtinFolders": True, "sidebarWidth": 250, "customTitlebar": True,
    "roundedCorners": True, "winW": 1400, "winH": 840, "maximized": False,
    "singleClick": False, "dropAction": "ask", "foldersFirst": True, "startIn": "home", "reopenLast": True,
    "lastLocation": "", "showQuickAccess": True,
    "lastTabs": [], "lastTab": 0,  # tabs to reopen next time (with reopenLast)
    "openFolders": "window",       # a folder opened from the desktop or another app: a new "window" or "tab"
    "transferDetails": True,       # the transfers window shows speed graphs (More/Fewer details)
    "tabBar": "always",            # tab bar: "always" or "multi" (only with two or more tabs)
    "sbRecent": True, "sbStarred": True, "sbNetwork": True, "sbPinned": True, "sbCloud": True,
    "sbTags": True, "sbUnmounted": True,
    "autoCheckUpdates": True, "updateRepo": DEFAULT_REPO, "perFolderView": True,
    "inheritView": True,
    "toolbarLeft": ["back", "forward", "up", "view"],   # top bar, left of the address bar (above the sidebar)
    "toolbar": ["filter", "hidden"],                   # top bar, right of the address bar
    "ctxPinned": [],
    "accentSystem": False,        # use the accent colour from KDE / Windows settings
    "winDefault": False,          # Windows: Harbour replaces File Explorer (kept in sync at start)
    "winResident": False,         # Windows: stay ready in the background (starts at sign-in, catches Win+E)
    "winMergeOutside": True,      # Windows: the merge shortcut also works on the desktop and in File Explorer
    "winResidentOffered": False,  # turned on once for people who made Harbour the default before it existed
    "searchContents": True,       # search also looks inside text files and documents              # right-click actions moved from More Options to the main menu
    "colName": 0, "colDate": 0, "colType": 0, "colSize": 0,      # Details column widths, 0 = automatic
    "useKioTransfers": False,
    "transferEngineV2": True,
    "shortcuts": {"mergePdf": "Ctrl+Shift+Z"},   # your own keys for commands (Settings › Shortcuts)
}
REMOTE_SCHEMES = ("smb", "sftp", "ftp", "ftps", "webdav", "webdavs", "nfs", "fish", "mtp", "afc")
REMOTE_RE = re.compile(r"^(%s)://" % "|".join(REMOTE_SCHEMES), re.I)


def _rgb(c):
    c = c.lstrip("#")[-6:]
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b)
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ra, rb))


def system_accent():
    """The accent colour chosen in KDE / Windows settings, as #rrggbb, or "" if unknown."""
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as k:
                v = int(winreg.QueryValueEx(k, "AccentColor")[0]) & 0xFFFFFFFF      # 0xAABBGGRR
                return "#%02x%02x%02x" % (v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF)
        except Exception:
            pass
    else:
        kg = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config")), "kdeglobals")
        cp = configparser.RawConfigParser(strict=False, delimiters=("=",), interpolation=None)
        try:
            cp.read(kg, encoding="utf-8")
            for sec, key in (("General", "AccentColor"), ("Colors:Selection", "BackgroundNormal"),
                             ("Colors:View", "DecorationFocus")):
                v = cp.get(sec, key, fallback="").strip()
                if v.startswith("#") and len(v) >= 7:
                    return v[:7].lower()
                parts = [p.strip() for p in v.split(",")]
                if len(parts) >= 3 and all(p.isdigit() for p in parts[:3]):
                    return "#%02x%02x%02x" % tuple(min(255, int(p)) for p in parts[:3])
        except Exception:
            pass
    try:     # whatever the platform theme reports
        from PySide6.QtGui import QPalette
        pal = QGuiApplication.palette()
        role = getattr(QPalette.ColorRole, "Accent", QPalette.ColorRole.Highlight)
        c = pal.color(role)
        if c.isValid():
            return c.name()
    except Exception:
        pass
    return ""


def build_theme(name, accent):
    t = dict(THEMES.get(name) or THEMES["Dark Grey"])
    dark = t["dark"]
    a = accent if re.fullmatch(r"#[0-9a-fA-F]{6}", accent or "") else "#2d7ff9"
    if dark:
        t.update({"line": "#16ffffff", "hover": "#10ffffff", "press": "#1fffffff",
                  "border": "#1cffffff", "track": "#26ffffff", "fieldBorder": "#1fffffff",
                  "scrim": "#80000000"})
    else:
        t.update({"line": "#16000000", "hover": "#0b000000", "press": "#18000000",
                  "border": "#1c000000", "track": "#22000000", "fieldBorder": "#26000000",
                  "scrim": "#59000000"})
    t.update({
        "name": name if name in THEMES else "Dark Grey",
        "accent": a,
        "accentHover": mix(a, "#ffffff", 0.15),
        "accentPress": mix(a, "#000000", 0.15),
        "accentSoft": "#" + ("40" if dark else "2e") + a[1:],
        "accentBorder": "#" + "99" + a[1:],
        "accentText": mix(a, "#ffffff", 0.25) if dark else mix(a, "#000000", 0.15),
        "danger": "#e5484d", "dangerHover": "#f05a5f", "star": "#f5c542",
        "toast": mix(t["card"], "#ffffff" if dark else "#000000", 0.06),
    })
    tints = {}
    for k, col in QA_COLORS.items():
        tints[k] = [mix(t["card"], col, 0.30 if dark else 0.16), mix(t["card"], col, 0.14 if dark else 0.07)]
    t["tints"] = tints
    return t


ARCHIVE_HINTS = ("zip", "tar", "compressed", "archive", "7z", "rar", "xz", "bzip", "gzip", "zstd")
DOC_HINTS = ("pdf", "document", "spreadsheet", "presentation", "msword", "ms-excel", "ms-powerpoint",
             "opendocument", "officedocument", "rtf", "epub")


# ----------------------------------------------------------------- helpers

def human_size(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
        if n < 1024 or unit == "PB":
            if unit == "B":
                return f"{int(n)} B"
            return f"{n:.1f} {unit}" if n < 10 else f"{n:.0f} {unit}"
        n /= 1024
    return ""


def rel_time(ts):
    if not ts:
        return ""
    d = time.time() - ts
    if d < 60:
        return "Just now"
    if d < 3600:
        m = int(d // 60)
        return f"{m} min ago"
    if d < 86400:
        h = int(d // 3600)
        return f"{h} hour{'s' if h != 1 else ''} ago"
    days = int(d // 86400)
    if days == 1:
        return "Yesterday"
    if days < 30:
        return f"{days} days ago"
    return datetime.datetime.fromtimestamp(ts).strftime("%d %b %Y")


def nice_date(ts):
    if not ts:
        return "—"
    dt = datetime.datetime.fromtimestamp(ts)
    today = datetime.date.today()
    if dt.date() == today:
        return "Today, " + dt.strftime("%H:%M")
    if dt.date() == today - datetime.timedelta(days=1):
        return "Yesterday, " + dt.strftime("%H:%M")
    return dt.strftime("%d %b %Y, %H:%M")


def natural_key(s):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s.casefold())]


def unique_path(path):
    if not os.path.lexists(path):
        return path
    base, name = os.path.split(path)
    stem, ext = os.path.splitext(name)
    if name.startswith(".") and stem == name:
        ext = ""
    i = 1
    while True:
        cand = os.path.join(base, f"{stem} ({i}){ext}")
        if not os.path.lexists(cand):
            return cand
        i += 1


def qba_str(x):
    try:
        return bytes(x.data()).decode(errors="ignore")
    except Exception:
        return str(x)


def read_user_dirs():
    dirs = {}
    f = Path(os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config"))) / "user-dirs.dirs"
    try:
        for line in f.read_text().splitlines():
            line = line.strip()
            if line.startswith("XDG_") and "=" in line:
                k, v = line.split("=", 1)
                v = v.strip().strip('"').replace("$HOME", HOME)
                dirs[k[4:-4]] = v.rstrip("/")
    except OSError:
        pass
    defaults = {"DESKTOP": "Desktop", "DOCUMENTS": "Documents", "DOWNLOAD": "Downloads",
                "MUSIC": "Music", "PICTURES": "Pictures", "VIDEOS": "Videos",
                "TEMPLATES": "Templates", "PUBLICSHARE": "Public"}
    if IS_WIN:
        try:
            import winreg
            names = {"DESKTOP": "Desktop", "DOCUMENTS": "Personal", "MUSIC": "My Music",
                     "PICTURES": "My Pictures", "VIDEOS": "My Video", "TEMPLATES": "Templates",
                     "DOWNLOAD": "{374DE290-123F-4565-9164-39C4925E467B}"}
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as key:
                for k, n in names.items():
                    try:
                        v = winreg.QueryValueEx(key, n)[0]
                        if v and os.path.isdir(v):
                            dirs[k] = np(v).rstrip("/")
                    except OSError:
                        pass
        except Exception:
            pass
        dirs.setdefault("PUBLICSHARE", np(os.environ.get("PUBLIC", "C:/Users/Public")))
    for k, d in defaults.items():
        dirs.setdefault(k, HOME + "/" + d)
    return dirs


USER_DIRS = read_user_dirs()
SPECIAL_ICONS = {
    HOME: "user-home",
    USER_DIRS["DESKTOP"]: "user-desktop",
    USER_DIRS["DOCUMENTS"]: "folder-documents",
    USER_DIRS["DOWNLOAD"]: "folder-download",
    USER_DIRS["MUSIC"]: "folder-music",
    USER_DIRS["PICTURES"]: "folder-pictures",
    USER_DIRS["VIDEOS"]: "folder-videos",
    USER_DIRS["TEMPLATES"]: "folder-templates",
    USER_DIRS["PUBLICSHARE"]: "folder-publicshare",
}


PLACE_KINDS = {"DESKTOP": "desktop", "DOCUMENTS": "documents", "DOWNLOAD": "downloads", "MUSIC": "music",
               "PICTURES": "pictures", "VIDEOS": "videos", "TEMPLATES": "templates", "PUBLICSHARE": "public"}


def default_places():
    out = [{"path": HOME, "name": "Home"}]
    for key, label in (("DESKTOP", "Desktop"), ("DOCUMENTS", "Documents"), ("DOWNLOAD", "Downloads"),
                       ("MUSIC", "Music"), ("PICTURES", "Pictures"), ("VIDEOS", "Videos")):
        out.append({"path": USER_DIRS[key], "name": label})
    out.append({"path": "trash:", "name": TRASH_NAME})
    return out


def place_kind(path):
    if path == HOME:
        return "home"
    if path == "trash:":
        return "trash"
    for key, kind in PLACE_KINDS.items():
        if USER_DIRS.get(key) == path:
            return kind
    return "folder"


def app_dirs():
    dirs = [DATA_HOME] + os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    out = []
    for d in dirs:
        if d:
            p = os.path.join(d, "applications")
            if p not in out and os.path.isdir(p):
                out.append(p)
    return out


def parse_desktop(path):
    cp = configparser.RawConfigParser(strict=False, delimiters=("=",), interpolation=None)
    cp.optionxform = str
    try:
        cp.read(path, encoding="utf-8")
    except Exception:
        return None
    if not cp.has_section("Desktop Entry"):
        return None
    s = cp["Desktop Entry"]
    if s.get("Hidden", "false").lower() == "true":
        return None
    return {"name": s.get("Name", os.path.basename(path)), "icon": s.get("Icon", ""),
            "exec": s.get("Exec", ""), "path": path}


def find_desktop(did):
    for d in app_dirs():
        p = os.path.join(d, did)
        if os.path.isfile(p):
            return p
        # vendor prefix: kde-foo.desktop -> kde/foo.desktop
        if "-" in did:
            p2 = os.path.join(d, *did.split("-", 1))
            if os.path.isfile(p2):
                return p2
    return None


def read_mime_lists():
    defaults, added, removed = {}, {}, {}
    cfg = os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config"))
    files = [os.path.join(cfg, "kde-mimeapps.list"), os.path.join(cfg, "mimeapps.list"),
             os.path.join(DATA_HOME, "applications", "mimeapps.list"), "/etc/xdg/mimeapps.list",
             "/usr/share/applications/mimeapps.list"]
    for f in files:
        cp = configparser.RawConfigParser(strict=False, delimiters=("=",), interpolation=None)
        cp.optionxform = str
        try:
            cp.read(f, encoding="utf-8")
        except Exception:
            continue
        for sec, target in (("Default Applications", defaults), ("Added Associations", added),
                            ("Removed Associations", removed)):
            if cp.has_section(sec):
                for k, v in cp[sec].items():
                    target.setdefault(k, [])
                    target[k] += [x for x in v.split(";") if x]
    return defaults, added, removed


def read_mime_cache():
    cache = {}
    for d in app_dirs():
        f = os.path.join(d, "mimeinfo.cache")
        cp = configparser.RawConfigParser(strict=False, delimiters=("=",), interpolation=None)
        cp.optionxform = str
        try:
            cp.read(f, encoding="utf-8")
        except Exception:
            continue
        if cp.has_section("MIME Cache"):
            for k, v in cp["MIME Cache"].items():
                cache.setdefault(k, [])
                cache[k] += [x for x in v.split(";") if x]
    return cache


def build_exec(exec_, path, name, icon, desktop_path):
    url = QUrl.fromLocalFile(path).toString()
    try:
        args = shlex.split(exec_)
    except ValueError:
        args = exec_.split()
    out, used = [], False
    for a in args:
        if a in ("%f", "%F"):
            out.append(path); used = True; continue
        if a in ("%u", "%U"):
            out.append(url); used = True; continue
        if a == "%i":
            if icon:
                out += ["--icon", icon]
            continue
        if a == "%c":
            out.append(name); continue
        if a == "%k":
            out.append(desktop_path); continue
        if len(a) == 2 and a.startswith("%") and a != "%%":
            continue
        if "%f" in a or "%u" in a:
            used = True
        a = a.replace("%f", path).replace("%F", path).replace("%u", url).replace("%U", url).replace("%%", "%")
        out.append(a)
    if not used:
        out.append(path)
    return out


# ----------------------------------------------------------------- right-click actions from apps

def expand_exec(exec_, paths):
    """Turn a .desktop Exec line into the commands to run for these files: one command when it
    takes several files (%F, %U), otherwise one per file."""
    try:
        args = shlex.split(exec_)
    except ValueError:
        args = exec_.split()
    many = any(a in ("%F", "%U") for a in args)
    runs = [paths] if many else [[p] for p in paths]
    out = []
    for group in runs:
        cmd, used = [], False
        for a in args:
            if a in ("%F", "%f"):
                cmd += group; used = True; continue
            if a in ("%U", "%u"):
                cmd += [QUrl.fromLocalFile(p).toString() for p in group]; used = True; continue
            if len(a) == 2 and a.startswith("%") and a != "%%":
                continue
            if any(c in a for c in ("%f", "%F", "%u", "%U")):
                used = True
                a = (a.replace("%f", group[0]).replace("%F", group[0])
                     .replace("%u", QUrl.fromLocalFile(group[0]).toString()).replace("%U", QUrl.fromLocalFile(group[0]).toString()))
            out_a = a.replace("%%", "%")
            cmd.append(out_a)
        if not used:
            cmd += group
        out.append(cmd)
    return out


# programs that only start something else: they don't say which app an action belongs to
_LAUNCHERS = {"sh", "bash", "zsh", "fish", "env", "sudo", "pkexec", "python", "python3", "perl", "qdbus", "qdbus6",
              "qdbus-qt5", "qdbus-qt6", "gdbus", "dbus-send", "busctl", "kdialog", "zenity", "konsole", "xterm",
              "xdg-open", "kioclient", "kioclient5", "kioclient6", "kde-open", "kde-open5", "kde-open6", "flatpak",
              "cmd", "powershell", "pwsh", "wscript", "cscript", "mshta", "rundll32", "regsvr32", "conhost"}


def program_app(prog):
    """(name, icon) of the installed app a program belongs to, from its .desktop file; ("", "") if unknown."""
    base = os.path.basename(prog).lower()
    if not base or base in _LAUNCHERS:
        return "", ""
    for d in app_dirs():
        try:
            names = sorted(os.listdir(d), key=len)
        except OSError:
            continue
        for n in names:                       # gimp.desktop, org.kde.ark.desktop
            if n.lower() == base + ".desktop" or n.lower().endswith("." + base + ".desktop"):
                de = parse_desktop(os.path.join(d, n))
                if de:
                    return de["name"], de["icon"]
    return "", ""


def action_tree(actions):
    """The More Options entries as a menu: the user's own actions, then a submenu per app (A to Z, Windows'
    own last), then the entries that are alone. Submenus an app made itself ("group") are kept.
    Returns nodes: an action, or {"name", "icon", "items": [nodes]}."""
    apps = {}
    for a in actions:
        if a.get("app") and not a.get("group"):
            apps[a["app"].lower()] = apps.get(a["app"].lower(), 0) + 1
    made = {a["group"].split(" › ")[0].lower() for a in actions if a.get("group")}
    own, menus, loose = [], [], []
    for a in actions:
        leaf = dict(a, name=a.get("label") or a["name"])
        app = a.get("app") or ""
        if a.get("group"):
            trail = a["group"].split(" › ")
        elif app and (apps[app.lower()] > 1 or app.lower() in made):
            trail = [app]                     # an app with a single entry doesn't need a submenu
        else:
            (own if a.get("custom") else loose).append(leaf)
            continue
        level = menus
        pics = a.get("menuIcons")             # what Windows shows at each submenu, else the app's icon
        for depth, name in enumerate(trail):
            node = next((n for n in level if "items" in n and n["name"].lower() == name.lower()), None)
            if node is None:
                node = {"name": name, "items": [],
                        "icon": (pics + [""] * len(trail))[depth] if pics is not None else a.get("appIcon") or a.get("icon", "")}
                level.append(node)
            level = node["items"]
        level.append(leaf)
    menus.sort(key=lambda n: (n["name"] == "Windows", n["name"].lower()))
    for n in menus:
        n["id"] = "menu:" + n["name"]         # a whole submenu can be in the main menu too
    return own + menus + loose


def tree_leaves(nodes):
    for n in nodes:
        if "items" in n:
            yield from tree_leaves(n["items"])
        else:
            yield n


def split_action_tree(actions, pinned):
    """(the whole submenus that are in the main menu, what is left for More Options)."""
    main = [n for n in action_tree(actions) if "items" in n and n["id"] in pinned]
    moved = {a["id"] for a in tree_leaves(main)}
    return main, action_tree([a for a in actions if a["id"] not in moved and not a.get("pinned")])


_SM_CACHE = {"key": None, "items": []}


def kde_service_menus():
    """Actions that installed apps add to Dolphin's right-click menu (KDE service menus)."""
    dirs = [os.path.join(DATA_HOME, "kio", "servicemenus")]
    dirs += [os.path.join(d, "kio", "servicemenus") for d in
             os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")]
    dirs += [os.path.join(DATA_HOME, "kservices5", "ServiceMenus"), "/usr/share/kservices5/ServiceMenus"]
    files = []
    for d in dirs:
        try:
            for n in sorted(os.listdir(d)):
                if n.endswith(".desktop"):
                    files.append(os.path.join(d, n))
        except OSError:
            pass
    key = tuple((f, os.path.getmtime(f)) for f in files if os.path.exists(f))
    if key == _SM_CACHE["key"]:
        return _SM_CACHE["items"]
    items, seen = [], set()
    for f in files:
        stem = os.path.basename(f)
        if stem in seen:                     # a user copy overrides the system one
            continue
        seen.add(stem)
        cp = configparser.RawConfigParser(strict=False, delimiters=("=",), interpolation=None)
        cp.optionxform = str
        try:
            cp.read(f, encoding="utf-8")
            de = cp["Desktop Entry"]
        except Exception:
            continue
        if de.get("Hidden", "").lower() == "true":
            continue
        protos = de.get("X-KDE-Protocols", "")
        if protos and "file" not in protos.split(","):
            continue
        tryexec = de.get("TryExec", "")
        if tryexec and not shutil.which(tryexec):
            continue
        mimes = [m.strip() for m in de.get("MimeType", "").split(";") if m.strip()]
        try:
            nmin = int(de.get("X-KDE-MinNumberOfUrls", de.get("X-KDE-RequiredNumberOfUrls", "0")) or 0)
            nmax = int(de.get("X-KDE-MaxNumberOfUrls", de.get("X-KDE-RequiredNumberOfUrls", "0")) or 0)
        except ValueError:
            nmin = nmax = 0
        whose = {}                           # program -> (app name, icon)
        for act in [a.strip() for a in de.get("Actions", "").split(";") if a.strip() and a.strip() != "_SEPARATOR_"]:
            sec = "Desktop Action " + act
            if sec not in cp:
                continue
            a = cp[sec]
            exec_ = a.get("Exec", "")
            if not exec_:
                continue
            try:
                prog = shlex.split(exec_)[0]
            except (ValueError, IndexError):
                continue
            if not (os.path.isabs(prog) and os.path.exists(prog)) and not shutil.which(prog):
                continue
            if prog not in whose:
                name, icon = program_app(prog)
                whose[prog] = (name or de.get("Name", "") or re.sub(r"[-_.]+", " ", stem[:-8]).strip().capitalize(),
                               icon or de.get("Icon", ""))
            items.append({"id": "kde:" + stem + "#" + act, "app": whose[prog][0], "appIcon": whose[prog][1], "name": a.get("Name", act), "icon": a.get("Icon", "") or de.get("Icon", ""),
                          "exec": exec_, "mimes": mimes, "min": nmin, "max": nmax,
                          "group": de.get("X-KDE-Submenu", "")})
    _SM_CACHE["key"], _SM_CACHE["items"] = key, items
    return items


def mime_matches(wanted, names, isdir):
    for w in wanted:
        if w in ("all/all", "application/octet-stream" if not isdir else "-") or (w == "all/allfiles" and not isdir):
            return True
        if w.endswith("/*") and any(n.startswith(w[:-1]) for n in names):
            return True
        if w in names:
            return True
    return False


_WIN_SKIP_VERBS = {"open", "opennewwindow", "openinharbour", "explore", "find", "print", "printto", "runas",
                   "runasuser", "properties", "pintohome", "pintostartscreen", "opennewprocess", "opennewtab",
                   "openas", "edit", "play", "preview"}


def _win_indirect(text):
    if not text.startswith("@"):
        return text
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(512)
        if ctypes.windll.shlwapi.SHLoadIndirectString(text, buf, 512, None) == 0:
            return buf.value
    except Exception:
        pass
    return ""


def win_command_exe(cmd):
    """The program a registry command line starts, "" if it can't be found."""
    cmd = os.path.expandvars(cmd).strip()
    if cmd.startswith('"'):
        tries = [cmd[1:].split('"', 1)[0]]
    else:                                     # C:\Program Files\App\app.exe %1, without quotes
        words = cmd.split(" ")
        tries = [" ".join(words[:i]) for i in range(1, len(words) + 1)]
    for t in tries:
        for exe in (t, t + ".exe"):
            if os.path.isabs(exe) and os.path.isfile(exe):
                return exe
    return (shutil.which(tries[0]) or "") if tries[0] else ""


_EXE_APPS = {}


def win_exe_app(exe):
    """The app name written in a Windows program ("Notepad++"), "" for programs that only start others."""
    if not exe or os.path.splitext(os.path.basename(exe))[0].lower() in _LAUNCHERS:
        return ""
    key = os.path.normcase(os.path.abspath(exe))
    if key in _EXE_APPS:
        return _EXE_APPS[key]
    name = ""
    if key.startswith(os.path.normcase(os.environ.get("SystemRoot", "C:\\Windows")) + os.sep):
        name = "Windows"
    else:
        try:
            import ctypes
            ver = ctypes.WinDLL("version")    # an own handle: its argtypes don't touch other users of the DLL
            ver.VerQueryValueW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p),
                                           ctypes.POINTER(ctypes.c_uint)]
            size = ver.GetFileVersionInfoSizeW(ctypes.c_wchar_p(exe), None)
            buf = ctypes.create_string_buffer(size or 1)
            if size and ver.GetFileVersionInfoW(ctypes.c_wchar_p(exe), 0, size, buf):
                ptr, n = ctypes.c_void_p(), ctypes.c_uint()
                langs = []
                if ver.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(n)) and n.value >= 4:
                    lang, page = (ctypes.c_uint16 * 2).from_address(ptr.value)
                    langs.append(f"{lang:04x}{page:04x}")
                for field in ("ProductName", "FileDescription"):
                    for lp in langs + ["040904b0", "040904e4"]:
                        if not name and ver.VerQueryValueW(buf, f"\\StringFileInfo\\{lp}\\{field}", ctypes.byref(ptr),
                                                           ctypes.byref(n)) and n.value:
                            name = re.sub("[®™©]", "", ctypes.wstring_at(ptr.value)).strip()
        except Exception as ex:
            print(f"app name of {exe}: {ex}", file=sys.stderr)
        name = name or os.path.splitext(os.path.basename(exe))[0]
    _EXE_APPS[key] = name
    return name


def win_shell_verbs(path, isdir):
    """Classic right-click entries other apps registered for this file or folder (Windows)."""
    import winreg
    keys = []
    if isdir:
        keys = ["Directory\\shell", "Folder\\shell", "AllFilesystemObjects\\shell"]
        if is_root(path):
            keys.insert(0, "Drive\\shell")
    else:
        ext = os.path.splitext(path)[1].lower()
        keys = ["*\\shell", "AllFilesystemObjects\\shell"]
        if ext:
            keys.append("SystemFileAssociations\\" + ext + "\\shell")
            try:
                with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, ext) as k:
                    progid = winreg.QueryValueEx(k, "")[0]
                    if progid:
                        keys.append(progid + "\\shell")
                    try:
                        perceived = winreg.QueryValueEx(k, "PerceivedType")[0]
                        keys.append("SystemFileAssociations\\" + perceived + "\\shell")
                    except OSError:
                        pass
            except OSError:
                pass
    out, seen = [], set()
    for base in keys:
        try:
            root = winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, base)
        except OSError:
            continue
        with root:
            i = 0
            while True:
                try:
                    verb = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                if verb.lower() in _WIN_SKIP_VERBS or verb.lower() in seen:
                    continue
                try:
                    with winreg.OpenKey(root, verb) as vk:
                        vals = {}
                        j = 0
                        while True:
                            try:
                                n, v, _t = winreg.EnumValue(vk, j)
                            except OSError:
                                break
                            vals[n] = v
                            j += 1
                        if "ProgrammaticAccessOnly" in vals or "LegacyDisable" in vals:
                            continue
                        with winreg.OpenKey(vk, "command") as ck:
                            cmd = winreg.QueryValueEx(ck, "")[0]
                except OSError:
                    continue
                if not cmd:
                    continue
                name = _win_indirect(str(vals.get("MUIVerb") or vals.get("") or verb)).replace("&", "")
                if not name:
                    continue
                seen.add(verb.lower())
                out.append({"id": "win:" + base + "\\" + verb, "name": name, "icon": "", "exec": cmd,
                            "verb": verb.lower(), "app": win_exe_app(win_command_exe(cmd))})
    return out


# What Harbour's own menu already does: left out of the Windows menu under More Options
_WIN_MENU_SKIP_VERBS = {"open", "opennewwindow", "opennewtab", "opennewprocess", "explore", "openinharbour",
                        "cut", "copy", "paste", "delete", "rename"}
# Windows' own entries: together in one "Windows" submenu
_WIN_MENU_OWN_VERBS = {"copyaspath", "link", "properties", "previousversions", "runas", "runasuser", "print", "edit",
                       "pintohome", "pintohomefile", "pintostartscreen", "taskbarpin", "taskbarunpin",
                       "windows.modernshare", "windows.share"}


class WinFolderSite:
    """Tells a menu extension which folder it was opened in, as Explorer's window does: a COM object with
    IServiceProvider and IFolderView::GetFolder. New+ (PowerToys) makes nothing without it."""
    _alive = {}                                # COM pointer -> site, for as long as someone holds a reference

    def __init__(self, folder):
        import ctypes as ct
        self.folder, self.refs = folder, 1
        P, HR = ct.c_void_p, ct.c_long
        ole, shell = ct.windll.ole32, ct.windll.shell32
        E_NOINTERFACE, E_NOTIMPL = ct.c_long(0x80004002).value, ct.c_long(0x80004001).value

        def iid(ptr):
            return ct.string_at(ptr, 16)

        def raw(text):
            buf = ct.create_string_buffer(16)
            ole.CLSIDFromString(ct.c_wchar_p(text), buf)
            return buf.raw
        unknown, provider, view = (raw("{00000000-0000-0000-C000-000000000046}"), raw("{6D5140C1-7436-11CE-8034-00AA006009FA}"),
                                   raw("{CDE725B0-CCC9-4519-917E-325D72FAB4CE}"))

        def query(_this, riid, out):
            want = iid(riid)
            at = 0 if want in (unknown, provider) else 1 if want == view else None
            ct.cast(out, ct.POINTER(P))[0] = None if at is None else self.ptr(at)
            if at is None:
                return E_NOINTERFACE
            self.refs += 1
            return 0

        def add(_this):
            self.refs += 1
            return self.refs

        def release(_this):
            self.refs -= 1
            if self.refs <= 0:
                WinFolderSite._alive.pop(self.ptr(0), None)
            return max(0, self.refs)

        def service(_this, _sid, riid, out):
            return query(_this, riid, out)

        def get_folder(_this, riid, out):
            pidl = P()
            hr = shell.SHParseDisplayName(ct.c_wchar_p(self.folder.replace("/", "\\")), None, ct.byref(pidl), 0, None)
            if hr == 0:
                shell.SHBindToObject.argtypes = [P, P, P, P, P]
                hr = shell.SHBindToObject(None, pidl, None, riid, out)
                ole.CoTaskMemFree(pidl)
            return hr

        def fn(res, f, *args):
            return ct.WINFUNCTYPE(res, P, *args)(f)
        base = [fn(HR, query, P, P), fn(ct.c_ulong, add), fn(ct.c_ulong, release)]
        no = lambda *args: fn(HR, lambda *_a: E_NOTIMPL, *args)
        I = ct.c_int
        # IFolderView: Get/SetCurrentViewMode, GetFolder, Item, ItemCount, Items, GetSelectionMarkedItem, GetFocusedItem,
        # GetItemPosition, GetSpacing, GetDefaultSpacing, GetAutoArrange, SelectItem, SelectAndPositionItems
        self._methods = (base + [fn(HR, service, P, P, P)],
                         base + [no(P), no(ct.c_uint), fn(HR, get_folder, P, P), no(I, P), no(ct.c_uint, P),
                                 no(ct.c_uint, P, P), no(P), no(P), no(P, P), no(P), no(P), no(), no(I, ct.c_ulong),
                                 no(ct.c_uint, P, P, ct.c_ulong)])
        self._tables = [(P * len(m))(*[ct.cast(f, P).value for f in m]) for m in self._methods]
        self._objects = (P * 2)(*[ct.addressof(t) for t in self._tables])
        WinFolderSite._alive[self.ptr(0)] = self

    def ptr(self, which=0):
        import ctypes as ct
        return ct.addressof(self._objects) + which * ct.sizeof(ct.c_void_p)

    def release(self):
        """Lets go of Harbour's own reference."""
        self.refs -= 1
        if self.refs <= 0:
            WinFolderSite._alive.pop(self.ptr(0), None)


_PACKAGED_VERBS = {"at": -1e9, "ids": [], "names": {}}        # names: submenu -> class id, None if no package has it


def win_packaged_verbs():
    """Class ids of the right-click commands in installed app packages (New+, NanaZip, Terminal ...)."""
    if time.monotonic() - _PACKAGED_VERBS["at"] < 120:
        return _PACKAGED_VERBS["ids"]
    import winreg
    ids = []
    apps = os.path.join(os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles", "C:\\Program Files"), "WindowsApps")

    def add(c):
        if c.strip("{}").upper() not in ids:
            ids.append(c.strip("{}").upper())

    def classes(package):
        """Without a readable manifest: the package's classes that are a DLL (never one that starts a program)."""
        key = r"Software\Classes\PackagedCom\Package" + "\\" + package + r"\Class"
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, key) as k:
                    for j in range(winreg.QueryInfoKey(k)[0]):
                        c = winreg.EnumKey(k, j)
                        with winreg.OpenKey(k, c) as ck:
                            try:
                                winreg.QueryValueEx(ck, "DllPath")
                            except OSError:
                                continue
                        add(c)
            except OSError:
                pass
    base = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base) as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                package = winreg.EnumKey(root, i)
                try:
                    with winreg.OpenKey(root, package) as k:
                        folder = winreg.QueryValueEx(k, "PackageRootFolder")[0]
                except OSError:
                    continue
                text = None
                # PowerToys keeps its files elsewhere, with only the manifest in WindowsApps
                for place in (folder, os.path.join(apps, package)):
                    try:
                        with open(os.path.join(place, "AppxManifest.xml"), encoding="utf-8-sig", errors="replace") as f:
                            text = f.read()
                        break
                    except OSError:
                        pass
                if text is None:
                    classes(package)
                    continue
                for part in re.findall(r"<[\w:]*FileExplorerContextMenus\b.*?</[\w:]*FileExplorerContextMenus>", text, re.S):
                    for c in re.findall(r"""\bClsid\s*=\s*["']\{?([0-9A-Fa-f-]{36})""", part):
                        add(c)
    except OSError:
        pass
    _PACKAGED_VERBS.update(at=time.monotonic(), ids=ids, names={})
    return ids


class WinShellMenu:
    """The real Windows right-click menu for some items (IContextMenu, the one Explorer shows under
    "Show more options"): shell extensions like 7-Zip, Send to, Open with, Copy as path, Give access to,
    OneDrive ... Read into a flat list for More Options and run by name. Main (OLE) thread only."""

    def __init__(self, paths, hwnd=0, folder=""):
        """folder: the folder that is open, where extensions that make files put them."""
        self._setup(hwnd)
        self.folder = folder or os.path.dirname(paths[0])
        try:
            self._after_setup(self._ui_object(paths, "{000214E4-0000-0000-C000-000000000046}"))   # IContextMenu
        except Exception:
            self.close()
            raise

    def _setup(self, hwnd):
        import ctypes
        from ctypes import wintypes as wt
        self.ct, self.wt = ctypes, wt
        self.hwnd = hwnd or 0
        self.cm = None
        self.hmenu = None
        self._pidls = []
        self._keep = []
        ole, shell = ctypes.OleDLL("ole32"), ctypes.windll.shell32
        self.user = ctypes.windll.user32
        self.user.CreatePopupMenu.restype = wt.HMENU
        self.user.GetSubMenu.restype = wt.HMENU
        self.user.GetSubMenu.argtypes = [wt.HMENU, ctypes.c_int]
        self.user.GetMenuItemCount.argtypes = [wt.HMENU]
        self.user.GetMenuItemInfoW.argtypes = [wt.HMENU, wt.UINT, wt.BOOL, ctypes.c_void_p]
        self.user.DestroyMenu.argtypes = [wt.HMENU]

        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

        def guid(text):
            g = GUID()
            ole.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(g))
            return g
        self._guid = guid
        shell.SHParseDisplayName.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
                                             ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
        shell.SHBindToParent.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
                                         ctypes.POINTER(ctypes.c_void_p)]

    def _ui_object(self, paths, iid):
        """IShellFolder::GetUIObjectOf for items in one folder: their menu, data object, ..."""
        import ctypes
        from ctypes import wintypes as wt
        shell, guid = ctypes.windll.shell32, self._guid
        folder, children = None, []
        for p in paths:
            full = ctypes.c_void_p()
            if shell.SHParseDisplayName(p.replace("/", "\\"), None, ctypes.byref(full), 0, None) != 0 or not full.value:
                raise OSError("can't find " + p)
            self._pidls.append(full)
            sf, last = ctypes.c_void_p(), ctypes.c_void_p()
            if shell.SHBindToParent(full, ctypes.byref(guid("{000214E6-0000-0000-C000-000000000046}")),
                                    ctypes.byref(sf), ctypes.byref(last)) != 0:
                raise OSError("can't open the folder of " + p)
            if folder is None:
                folder = sf
            else:
                self._call(sf, 2, ctypes.c_ulong)          # Release: the first item's folder is used for all
            children.append(last)
        arr = (ctypes.c_void_p * len(children))(*[c.value for c in children])
        cm = ctypes.c_void_p()
        hr = self._call(folder, 10, ctypes.c_long, (wt.HWND, self.hwnd), (wt.UINT, len(children)), (ctypes.c_void_p, ctypes.cast(arr, ctypes.c_void_p)),
                        (ctypes.c_void_p, ctypes.byref(guid(iid))),
                        (ctypes.c_void_p, None), (ctypes.c_void_p, ctypes.byref(cm)))
        self._call(folder, 2, ctypes.c_ulong)
        if hr != 0 or not cm.value:
            raise OSError(f"Windows has nothing for these items ({hr & 0xFFFFFFFF:#x})")
        return cm

    def _after_setup(self, cm):
        import ctypes
        from ctypes import wintypes as wt
        guid = self._guid
        self.cm = cm
        self.cm2 = ctypes.c_void_p()            # IContextMenu3, or 2: fills in Send to / Open with
        self.cm2_ver = 0
        for ver, iid in ((3, "{BCFCE0A0-EC17-11d0-8D10-00A0C90F2719}"), (2, "{000214F4-0000-0000-C000-000000000046}")):
            if self._call(cm, 0, ctypes.c_long, (ctypes.c_void_p, ctypes.byref(guid(iid))),
                          (ctypes.c_void_p, ctypes.byref(self.cm2))) == 0 and self.cm2.value:
                self.cm2_ver = ver
                break
        self.owner = ctypes.c_void_p()           # IObjectWithSite
        if self._call(cm, 0, ctypes.c_long, (ctypes.c_void_p, ctypes.byref(guid("{FC4801A3-2BA9-11CF-A229-00AA003D7352}"))),
                      (ctypes.c_void_p, ctypes.byref(self.owner))) == 0 and self.owner.value:
            site = WinFolderSite(self.folder)
            self._call(self.owner, 3, ctypes.c_long, (ctypes.c_void_p, site.ptr()))       # SetSite takes its own reference
            site.release()
        self.hmenu = self.user.CreatePopupMenu()
        # CMF_EXTENDEDVERBS: everything, also what Shift+right-click adds
        hr = self._call(cm, 3, ctypes.c_long, (wt.HMENU, self.hmenu), (wt.UINT, 0), (wt.UINT, 1), (wt.UINT, 0x7FFF),
                        (wt.UINT, 0x100))
        if hr < 0:
            raise OSError(f"the Windows menu didn't build ({hr & 0xFFFFFFFF:#x})")

    def _call(self, obj, index, restype, *args):
        ct = self.ct
        vt = ct.cast(ct.cast(obj, ct.POINTER(ct.c_void_p))[0], ct.POINTER(ct.c_void_p))
        fn = ct.WINFUNCTYPE(restype, ct.c_void_p, *[a[0] for a in args])(vt[index])
        return fn(obj, *[a[1] for a in args])

    def _verb(self, cmd_id):
        ct = self.ct
        buf = ct.create_unicode_buffer(256)
        # GCS_VERBW = 4
        if self._call(self.cm, 5, ct.c_long, (ct.c_size_t, cmd_id - 1), (ct.c_uint, 4), (ct.c_void_p, None),
                      (ct.c_void_p, ct.cast(buf, ct.c_void_p)), (ct.c_uint, 256)) == 0:
            return buf.value.lower()
        return ""

    @staticmethod
    def _clean(text):
        text = text.split("\t", 1)[0]
        return re.sub(r"&(.)", r"\1", text).strip()

    def items(self):
        """[(label path, command id)] for everything in the menu, submenus opened and flattened.
        self.verbs then has the verb of each command id, self.icons the pictures by command id or label path."""
        out = []
        self.verbs = {}
        self.icons = {}
        self._drop_commands()
        self._walk(self.hmenu, [], out, 0)
        return out

    # Windows puts at most 16 entries of an app's submenu in this menu; Explorer's own (Windows 11) menu has them
    # all. So a submenu that is full is read again from the app itself (IExplorerCommand).
    MOST = 16

    def _drop_commands(self):
        for c in getattr(self, "commands", {}).values():
            self._call(c, 2, self.ct.c_ulong)
        self.commands = {}                       # our own ids, below 0 -> IExplorerCommand

    def _query(self, obj, iid):
        out = self.ct.c_void_p()
        hr = self._call(obj, 0, self.ct.c_long, (self.ct.c_void_p, self.ct.byref(self._guid(iid))),
                        (self.ct.c_void_p, self.ct.byref(out)))
        return out if hr == 0 and out.value else None

    def _command_text(self, cmd, index):
        """GetTitle (3) or GetIcon (4) of a command."""
        ct = self.ct
        p = ct.c_void_p()
        if self._call(cmd, index, ct.c_long, (ct.c_void_p, self._selection()), (ct.c_void_p, ct.byref(p))) != 0 or not p.value:
            return ""
        text = ct.wstring_at(p.value)
        ct.windll.ole32.CoTaskMemFree(p)
        return text

    def _selection(self):
        """The items as an IShellItemArray."""
        if getattr(self, "_items", None) is None:
            ct = self.ct
            self._items = ct.c_void_p()
            arr = (ct.c_void_p * len(self._pidls))(*[p.value for p in self._pidls])
            ct.windll.shell32.SHCreateShellItemArrayFromIDLists(len(arr), arr, ct.byref(self._items))
        return self._items

    def _app_command(self, name):
        """The IExplorerCommand of the app whose submenu has this name, or None."""
        ct = self.ct
        ids, known = win_packaged_verbs(), _PACKAGED_VERBS["names"]
        if name in known:
            ids = [known[name]] if known[name] else []
        known.setdefault(name, None)
        for clsid in ids:
            cmd = ct.c_void_p()
            # CLSCTX_ALL: packaged commands run in a process of their own
            if ct.windll.ole32.CoCreateInstance(ct.byref(self._guid("{" + clsid + "}")), None, 0x17,
                                                ct.byref(self._guid("{A08CE4D0-FA25-44AB-B57C-C7B1C323E0B9}")), ct.byref(cmd)) != 0:
                continue
            if self._clean(self._command_text(cmd, 3)) == name:
                known[name] = clsid
                owner = self._query(cmd, "{FC4801A3-2BA9-11CF-A229-00AA003D7352}")       # IObjectWithSite
                if owner:
                    site = WinFolderSite(self.folder)
                    self._call(owner, 3, ct.c_long, (ct.c_void_p, site.ptr()))
                    site.release()
                    self._call(owner, 2, ct.c_ulong)
                return cmd
            self._call(cmd, 2, ct.c_ulong)
        return None

    def _command_entries(self, cmd, trail, out, depth=0):
        """Adds everything in a command's submenu to out, like _walk."""
        ct = self.ct
        enum = ct.c_void_p()
        if self._call(cmd, 10, ct.c_long, (ct.c_void_p, ct.byref(enum))) != 0 or not enum.value:
            return
        while True:
            sub, n = ct.c_void_p(), ct.c_ulong()
            self._call(enum, 3, ct.c_long, (ct.c_ulong, 1), (ct.c_void_p, ct.byref(sub)), (ct.c_void_p, ct.byref(n)))
            if not n.value or not sub.value:
                break
            flags, state = ct.c_uint(), ct.c_uint()
            self._call(sub, 9, ct.c_long, (ct.c_void_p, ct.byref(flags)))
            name = ""
            if not flags.value & 0x8:                          # ECF_ISSEPARATOR
                self._call(sub, 7, ct.c_long, (ct.c_void_p, self._selection()), (ct.c_int, 1), (ct.c_void_p, ct.byref(state)))
                name = self._clean(self._command_text(sub, 3))
            if not name or state.value & 0x3:                  # greyed out or hidden
                self._call(sub, 2, ct.c_ulong)
                continue
            icon = self._icon_picture(self._command_text(sub, 4))
            if flags.value & 0x1 and depth < 3:                # ECF_HASSUBCOMMANDS
                self.icons[tuple(trail + [name])] = icon
                self._command_entries(sub, trail + [name], out, depth + 1)
                self._call(sub, 2, ct.c_ulong)
                continue
            cid = -1 - len(self.commands)
            self.commands[cid], self.verbs[cid], self.icons[cid] = sub, "", icon
            out.append((trail + [name], cid))
        self._call(enum, 2, ct.c_ulong)

    _icon_cache = {}

    def _icon_picture(self, place):
        """A picture from "C:\\path\\app.exe,-3" (or an .ico file), as _picture gives it."""
        if not place:
            return ""
        if place in self._icon_cache:
            return self._icon_cache[place]
        ct = self.ct
        m = re.match(r"^(.*?)(?:,\s*(-?\d+))?$", place.strip())
        path, index = os.path.expandvars(m.group(1).strip('" ')), int(m.group(2) or 0)
        data = ""
        h = ct.c_void_p()
        if ct.windll.shell32.SHDefExtractIconW(ct.c_wchar_p(path), index, 0, ct.byref(h), None, 32) == 0 and h.value:
            data = self._png(QImage.fromHICON(h.value))
            ct.windll.user32.DestroyIcon(h)
        self._icon_cache[place] = data
        return data

    @staticmethod
    def _png(img):
        if img.isNull():
            return ""
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        return "data:image/png;base64," + bytes(data.toBase64()).decode("ascii")

    @staticmethod
    def _picture(hbitmap):
        """A menu picture as a data: address for the menu, "" if there is none."""
        if not hbitmap or hbitmap <= 11 or hbitmap == 2 ** 64 - 1:      # HBMMENU_...: drawn by Windows itself
            return ""
        try:
            import ctypes as ct                  # by hand: QImage.fromHBITMAP loses the see-through parts
            gdi, user, P = ct.WinDLL("gdi32"), ct.WinDLL("user32"), ct.c_void_p
            gdi.GetObjectW.argtypes = [P, ct.c_int, P]
            gdi.GetDIBits.argtypes = [P, P, ct.c_uint, ct.c_uint, P, P, ct.c_uint]
            user.GetDC.restype, user.GetDC.argtypes, user.ReleaseDC.argtypes = P, [P], [P, P]
            bm = (ct.c_int32 * 8)()              # BITMAP: type, width, height, ...
            if not gdi.GetObjectW(hbitmap, ct.sizeof(bm), bm) or not 0 < bm[1] <= 256 or not 0 < abs(bm[2]) <= 256:
                return ""
            w, h = bm[1], abs(bm[2])
            info = (ct.c_uint32 * 16)(40, w, 2 ** 32 - h, 1 | 32 << 16)          # top-down, 32 bits a pixel
            bits = ct.create_string_buffer(w * h * 4)
            dc = user.GetDC(None)
            got = gdi.GetDIBits(dc, hbitmap, 0, h, bits, info, 0)
            user.ReleaseDC(None, dc)
            if not got:
                return ""
            see_through = any(bits.raw[3::4])
            kind = QImage.Format.Format_ARGB32_Premultiplied if see_through else QImage.Format.Format_RGB32
            return WinShellMenu._png(QImage(bits.raw, w, h, w * 4, kind).copy())
        except Exception as ex:
            print(f"menu picture: {ex}", file=sys.stderr)
            return ""

    def _walk(self, hmenu, trail, out, depth):
        ct, wt = self.ct, self.wt

        class MII(ct.Structure):
            _fields_ = [("cbSize", wt.UINT), ("fMask", wt.UINT), ("fType", wt.UINT), ("fState", wt.UINT),
                        ("wID", wt.UINT), ("hSubMenu", wt.HMENU), ("hbmpChecked", wt.HBITMAP),
                        ("hbmpUnchecked", wt.HBITMAP), ("dwItemData", ct.c_size_t), ("dwTypeData", wt.LPWSTR),
                        ("cch", wt.UINT), ("hbmpItem", wt.HBITMAP)]
        n = self.user.GetMenuItemCount(hmenu)
        for i in range(max(0, n)):
            buf = ct.create_unicode_buffer(512)
            mi = MII()
            mi.cbSize = ct.sizeof(MII)
            mi.fMask = 0x1 | 0x2 | 0x4 | 0x40 | 0x80 | 0x100      # STATE | ID | SUBMENU | STRING | BITMAP | FTYPE
            mi.dwTypeData = ct.cast(buf, wt.LPWSTR)
            mi.cch = 511
            if not self.user.GetMenuItemInfoW(hmenu, i, True, ct.byref(mi)):
                continue
            if mi.fType & 0x800 or mi.fState & 0x3:            # separator, or greyed out
                continue
            name = self._clean(buf.value)
            if not name:
                continue
            if mi.hSubMenu:
                if depth > 3:
                    continue
                self.icons[tuple(trail + [name])] = self._picture(mi.hbmpItem)
                if self.cm2_ver:                               # let the extension fill it in (WM_INITMENUPOPUP)
                    try:
                        if self.cm2_ver == 3:
                            res = ct.c_ssize_t()
                            self._call(self.cm2, 7, ct.c_long, (wt.UINT, 0x117), (ct.c_size_t, mi.hSubMenu),
                                       (ct.c_ssize_t, i), (ct.c_void_p, ct.byref(res)))
                        else:
                            self._call(self.cm2, 6, ct.c_long, (wt.UINT, 0x117), (ct.c_size_t, mi.hSubMenu),
                                       (ct.c_ssize_t, i))
                    except Exception:
                        pass
                part = []
                self._walk(mi.hSubMenu, trail + [name], part, depth + 1)
                if depth == 0 and self.user.GetMenuItemCount(mi.hSubMenu) >= self.MOST:
                    part = self._whole_submenu(name, part)
                out += part
                continue
            if not (1 <= mi.wID <= 0x7FFF):
                continue
            verb = self._verb(mi.wID)
            if verb in _WIN_MENU_SKIP_VERBS:
                continue
            if verb == "properties" and not trail:
                name = "Windows Properties"
            self.verbs[mi.wID] = verb
            self.icons[mi.wID] = self._picture(mi.hbmpItem)
            out.append((trail + [name], mi.wID))

    def _whole_submenu(self, name, part):
        """A full submenu's entries from the app itself; the ones Windows gave if that doesn't work or has no more."""
        cmd, whole = None, []
        try:
            cmd = self._app_command(name)
            if cmd is not None:
                self._command_entries(cmd, [name], whole)
        except Exception as ex:
            print(f"Windows menu, {name}: {ex}", file=sys.stderr)
        finally:
            if cmd is not None:
                self._call(cmd, 2, self.ct.c_ulong)
        return whole if len(whole) > len(part) else part

    def invoke(self, cmd_id, folder):
        ct, wt = self.ct, self.wt
        if cmd_id < 0:
            hr = self._call(self.commands[cmd_id], 8, ct.c_long, (ct.c_void_p, self._selection()), (ct.c_void_p, None))
            if hr < 0 and (hr & 0xFFFFFFFF) != 0x800704C7:
                raise OSError(f"the app couldn't run it ({hr & 0xFFFFFFFF:#x})")
            return

        class CMICEX(ct.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("fMask", wt.DWORD), ("hwnd", wt.HWND), ("lpVerb", ct.c_void_p),
                        ("lpParameters", ct.c_char_p), ("lpDirectory", ct.c_char_p), ("nShow", ct.c_int),
                        ("dwHotKey", wt.DWORD), ("hIcon", wt.HANDLE), ("lpTitle", ct.c_char_p),
                        ("lpVerbW", ct.c_void_p), ("lpParametersW", wt.LPCWSTR), ("lpDirectoryW", wt.LPCWSTR),
                        ("lpTitleW", wt.LPCWSTR), ("ptInvoke", wt.POINT)]
        ci = CMICEX()
        ci.cbSize = ct.sizeof(CMICEX)
        ci.fMask = 0x4000                                      # CMIC_MASK_UNICODE
        ci.hwnd = self.hwnd
        ci.lpVerb = cmd_id - 1                                 # MAKEINTRESOURCE(offset), as Explorer does
        ci.lpVerbW = cmd_id - 1
        d = folder.replace("/", "\\")
        ci.lpDirectory = d.encode("mbcs", "replace")
        ci.lpDirectoryW = d
        ci.nShow = 1
        hr = self._call(self.cm, 4, ct.c_long, (ct.c_void_p, ct.byref(ci)))
        verb = self._verb(cmd_id)
        if hr < 0 and (hr & 0xFFFFFFFF) != 0x800704C7 and verb and verb.isascii():
            vb, vw = ct.c_char_p(verb.encode("ascii")), ct.c_wchar_p(verb)     # then by its name
            self._keep += [vb, vw]
            ci.lpVerb = ct.cast(vb, ct.c_void_p)
            ci.lpVerbW = ct.cast(vw, ct.c_void_p)
            hr = self._call(self.cm, 4, ct.c_long, (ct.c_void_p, ct.byref(ci)))
        if hr < 0 and (hr & 0xFFFFFFFF) != 0x800704C7:       # ERROR_CANCELLED: the user said no
            raise OSError(f"Windows couldn't run it ({hr & 0xFFFFFFFF:#x})")

    def close(self):
        ct = self.ct
        try:
            if self.hmenu:
                self.user.DestroyMenu(self.hmenu)
            self._drop_commands()
            if getattr(self, "_items", None) is not None and self._items.value:
                self._call(self._items, 2, ct.c_ulong)
            self._items = None
            owner = getattr(self, "owner", None)
            if owner is not None and owner.value:
                self._call(owner, 3, ct.c_long, (ct.c_void_p, None))
            for o in (owner, getattr(self, "cm2", None), self.cm):
                if o is not None and o.value:
                    self._call(o, 2, ct.c_ulong)
            for p in self._pidls:
                ct.windll.ole32.CoTaskMemFree(p)
        except Exception:
            pass
        self.hmenu, self.cm, self.cm2, self.owner, self._pidls = None, None, None, None, []


class WinShellDrag(WinShellMenu):
    """Drags files out with Explorer's own data object (SHDoDragDrop), so other apps get exactly
    what a drag from Explorer gives them: Office picture placeholders, Explorer's own Move here /
    Copy here (it moves the files itself), right-button drags, ..."""

    def __init__(self, paths, hwnd=0):
        self._setup(hwnd)
        try:
            self.cm = self._ui_object(paths, "{0000010E-0000-0000-C000-000000000046}")     # IDataObject
        except Exception:
            self.close()
            raise

    def drag(self):
        """Runs the drag (returns when the mouse button is let go). Returns the DROPEFFECT: 0 nothing,
        1 copied, 2 moved, 4 linked."""
        ct, wt = self.ct, self.wt
        helper = ct.c_void_p()
        try:      # a picture of the items under the pointer, made by Windows from the data object
            ct.OleDLL("ole32").CoCreateInstance(ct.byref(self._guid("{4657278A-411B-11D2-839A-00C04FD918D0}")), None, 1,
                                                ct.byref(self._guid("{DE5BF786-477A-11D2-839D-00C04FD918D0}")), ct.byref(helper))
            pt = wt.POINT()
            self.user.GetCursorPos(ct.byref(pt))
            self._call(helper, 4, ct.c_long, (wt.HWND, None), (ct.c_void_p, ct.byref(pt)), (ct.c_void_p, self.cm))
        except Exception:
            pass
        effect = wt.DWORD(0)
        shell = ct.windll.shell32
        shell.SHDoDragDrop.argtypes = [wt.HWND, ct.c_void_p, ct.c_void_p, wt.DWORD, ct.POINTER(wt.DWORD)]
        hr = shell.SHDoDragDrop(self.hwnd or None, self.cm, None, 1 | 2 | 4, ct.byref(effect))
        if helper.value:
            self._call(helper, 2, ct.c_ulong)
        if hr == 0x00040100:                       # DRAGDROP_S_DROP
            return int(effect.value) & 7
        return 0


PHOTOS_APPID = "Microsoft.Windows.Photos_8wekyb3d8bbwe!App"


def win_default_appid(ext):
    """AppUserModelID of the Store app that opens this extension by default ("" for desktop apps)."""
    if not ext:
        return ""
    try:
        import ctypes
        n = ctypes.c_uint(512)
        buf = ctypes.create_unicode_buffer(512)
        # AssocQueryStringW(ASSOCF_NONE, ASSOCSTR_APPID = 21, ...)
        if ctypes.windll.shlwapi.AssocQueryStringW(0, 21, ext, None, buf, ctypes.byref(n)) == 0:
            return buf.value
    except Exception:
        pass
    return ""


def photos_viewer_uri(path):
    from urllib.parse import quote
    return "ms-photos:viewer?fileName=" + quote(path.replace("/", "\\"), safe="")


def win_open_in_photos(path):
    """Open an image in Microsoft Photos with its folder, so next/previous work like from Explorer.
    Photos ignores the folder when started with just a file (ShellExecute), but its viewer URI
    browses the neighbouring images. Only used when Photos is the default app for the type."""
    if win_default_appid(os.path.splitext(path)[1].lower()) != PHOTOS_APPID:
        return False
    try:
        import ctypes
        r = ctypes.windll.shell32.ShellExecuteW(None, "open", photos_viewer_uri(path), None, None, 1)
        return r > 32
    except Exception:
        return False


def win_run_verb(cmd, path):
    """Run a registry command line, filling in the file the way Explorer does."""
    cmd = os.path.expandvars(cmd)
    wp = path.replace("/", "\\")
    for ph in ('"%1"', '"%V"', '"%L"', '"%l"', '"%v"'):
        cmd = cmd.replace(ph, '"' + wp + '"')
    for ph in ("%1", "%V", "%L", "%l", "%v"):
        cmd = cmd.replace(ph, '"' + wp + '"')
    cmd = cmd.replace("%*", "").replace("%W", '"' + os.path.dirname(wp) + '"')
    subprocess.Popen(cmd, cwd=os.path.dirname(wp) if not os.path.isdir(wp) else wp, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# ----------------------------------------------------------------- searching inside files

TEXT_EXTS = {"txt", "md", "markdown", "rst", "log", "csv", "tsv", "json", "xml", "html", "htm", "css", "js", "ts",
             "py", "sh", "bash", "zsh", "fish", "c", "h", "cpp", "hpp", "cc", "cs", "java", "kt", "go", "rs", "rb",
             "php", "pl", "lua", "sql", "ini", "cfg", "conf", "toml", "yaml", "yml", "tex", "srt", "vtt", "bat",
             "cmd", "ps1", "nfo", "desktop", "qml", "vue", "svelte", "jsx", "tsx", "dart", "swift", "m", "r", "org"}
OFFICE_PARTS = {"docx": ("word/document.xml",), "odt": ("content.xml",), "ods": ("content.xml",),
                "odp": ("content.xml",), "xlsx": ("xl/sharedStrings.xml",), "pptx": ("ppt/slides/",),
                "epub": (".xhtml", ".html")}


def document_text(path, ext, limit=40_000_000):
    """The searchable text of a file Harbour knows how to read, or None."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return None
    if ext in TEXT_EXTS:
        if size > 8_000_000:
            return None
        with open(path, "rb") as f:
            raw = f.read()
        if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            return raw.decode("utf-16", "ignore")
        if b"\x00" in raw[:4096]:
            return None
        return raw.decode("utf-8", "ignore")
    if ext in OFFICE_PARTS and size <= limit:
        parts = []
        try:
            with zipfile.ZipFile(path) as z:
                for n in z.namelist():
                    if any(n.startswith(p) or n.endswith(p) for p in OFFICE_PARTS[ext]):
                        parts.append(z.read(n).decode("utf-8", "ignore"))
        except Exception:
            return None
        xml = " ".join(parts)
        xml = re.sub(r"</w:p>|</text:p>|</a:p>|<br\s*/?>", "\n", xml)
        return unescape_xml(re.sub(r"<[^>]+>", "", xml))
    if ext == "pdf" and size <= limit:
        return pdf_text(path)
    return None


def pdf_text(path, max_pages=200):
    """Text of a PDF: poppler's pdftotext when installed (fast), else the bundled pypdf reader."""
    if shutil.which("pdftotext"):
        try:
            r = subprocess.run(["pdftotext", "-q", "-l", str(max_pages), path, "-"], capture_output=True, timeout=20,
                               stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0:
                return r.stdout.decode("utf-8", "ignore")
        except Exception:
            pass
    try:
        import logging
        from pypdf import PdfReader
        logging.getLogger("pypdf").setLevel(logging.ERROR)
        reader = PdfReader(path)
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                return None
        out = []
        for i, page in enumerate(reader.pages):
            if i >= max_pages:
                break
            try:
                out.append(page.extract_text() or "")
            except Exception:
                continue
        return "\n".join(out)
    except Exception:
        return None


def pdf_search_available():
    if shutil.which("pdftotext"):
        return True
    try:
        import pypdf  # noqa: F401
        return True
    except Exception:
        return False


def unescape_xml(t):
    return (t.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
            .replace("&amp;", "&"))


def content_match(path, ext, q):
    """The snippet around `q` (casefolded) inside a file, or None. Plain-ASCII text files are
    checked as bytes first, which skips decoding and two lower-casing copies of every file that
    doesn't match (most of the time a content search took)."""
    if ext in TEXT_EXTS and q.isascii():
        try:
            if os.path.getsize(path) > 8_000_000:
                return None
            with open(path, "rb") as f:
                raw = f.read()
        except OSError:
            return None
        if raw.isascii():
            if raw.lower().find(q.encode()) < 0:
                return None
            return content_snippet(raw.decode("ascii"), q)
    try:
        text = document_text(path, ext)
    except OSError:
        return None
    return content_snippet(text, q) if text else None


def content_match_many(items, q):
    """content_match for a batch of (path, ext): what a search helper process runs."""
    out = []
    for p, ext in items:
        snip = content_match(p, ext, q)
        if snip:
            out.append((p, snip))
    return out


def _watch_parent(ppid):
    """In a helper process: end together with Harbour, even if Harbour crashed or was killed."""
    def run():
        if IS_WIN:
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x00100000, False, ppid)      # SYNCHRONIZE
            if not h:
                return
            ctypes.windll.kernel32.WaitForSingleObject(h, 0xFFFFFFFF)
        else:
            while os.getppid() == ppid:
                time.sleep(2)
        os._exit(0)
    threading.Thread(target=run, daemon=True).start()


CONTENT_POOL = {"pool": None, "timer": None, "used": 0, "lock": threading.Lock()}


def _content_pool():
    """Helper processes that look inside files, so a content search uses every core and doesn't
    compete with the window for Python's lock. They go away after two idle minutes."""
    with CONTENT_POOL["lock"]:
        if CONTENT_POOL["timer"] is not None:
            CONTENT_POOL["timer"].cancel()
            CONTENT_POOL["timer"] = None
        if CONTENT_POOL["pool"] is None:
            try:
                import multiprocessing
                from concurrent.futures import ProcessPoolExecutor
                n = max(1, min(4, (os.cpu_count() or 2) - 1))
                CONTENT_POOL["pool"] = ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("spawn"),
                                                           initializer=_watch_parent, initargs=(os.getpid(),))
                CONTENT_POOL["workers"] = n
            except Exception:
                return None
        return CONTENT_POOL["pool"]


def _content_pool_idle():
    def stop():
        with CONTENT_POOL["lock"]:
            pool, CONTENT_POOL["pool"] = CONTENT_POOL["pool"], None
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)
    with CONTENT_POOL["lock"]:
        if CONTENT_POOL["timer"] is not None:
            CONTENT_POOL["timer"].cancel()
        t = threading.Timer(120, stop)
        t.daemon = True
        CONTENT_POOL["timer"] = t
        t.start()


def content_matches(candidates, q):
    """(path, snippet) for each file in `candidates` ((path, ext) pairs) that contains `q`, with a
    None now and then so the caller can check whether to stop. Runs in the helper processes,
    or here when they can't be started."""
    pool = _content_pool()
    if pool is None:
        for p, ext in candidates:
            snip = content_match(p, ext, q)
            yield (p, snip) if snip else None
        return
    from collections import deque
    inflight, chunk = deque(), []
    limit = 3 * CONTENT_POOL.get("workers", 2)
    broken = False
    try:
        for item in candidates:
            chunk.append(item)
            if len(chunk) >= 64:
                inflight.append((pool.submit(content_match_many, chunk, q), chunk))
                chunk = []
            while inflight and (len(inflight) >= limit or inflight[0][0].done()):
                fut, items = inflight.popleft()
                try:
                    yield from fut.result()
                except Exception:              # a helper died: do that batch here
                    broken = True
                    yield from content_match_many(items, q)
                yield None
        if chunk:
            inflight.append((pool.submit(content_match_many, chunk, q), chunk))
        while inflight:
            fut, items = inflight.popleft()
            try:
                yield from fut.result()
            except Exception:
                broken = True
                yield from content_match_many(items, q)
            yield None
        CONTENT_POOL["used"] += 1
    finally:
        for fut, _items in inflight:
            fut.cancel()
        if broken:
            with CONTENT_POOL["lock"]:
                pool_, CONTENT_POOL["pool"] = CONTENT_POOL["pool"], None
            if pool_ is not None:
                pool_.shutdown(wait=False, cancel_futures=True)
        else:
            _content_pool_idle()


def content_snippet(text, q):
    """A short piece of text around the first match, or None when the words aren't in it."""
    low = text.lower()
    i = low.find(q)
    if i < 0:
        i = text.casefold().find(q)
        if i < 0:
            return None
    a, b = max(0, i - 40), min(len(text), i + len(q) + 60)
    snip = " ".join(text[a:b].split())
    return ("…" if a > 0 else "") + snip + ("…" if b < len(text) else "")


def recent_paths(limit=200):
    items = []
    xbel = os.path.join(DATA_HOME, "recently-used.xbel")
    try:
        root = ET.parse(xbel).getroot()
        for b in root.iter("bookmark"):
            href = b.get("href", "")
            if not href.startswith("file://"):
                continue
            ts = b.get("modified") or b.get("visited") or b.get("added") or ""
            try:
                t = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
            except Exception:
                t = 0
            items.append((t, QUrl(href).toLocalFile()))
    except Exception:
        pass
    rdir = os.path.join(DATA_HOME, "RecentDocuments")
    try:
        for f in os.scandir(rdir):
            if not f.name.endswith(".desktop"):
                continue
            try:
                for line in open(f.path, encoding="utf-8", errors="ignore"):
                    if line.startswith("URL="):
                        u = line[4:].strip().replace("$HOME", HOME)
                        p = QUrl(u).toLocalFile() if u.startswith("file:") else u
                        items.append((f.stat().st_mtime, p))
                        break
            except OSError:
                pass
    except OSError:
        pass
    items.sort(key=lambda x: x[0], reverse=True)
    out, seen = [], set()
    for _, p in items:
        if not p or p in seen or not os.path.exists(p):
            continue
        seen.add(p)
        out.append(p)
        if len(out) >= limit:
            break
    return out


def ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4]) or (0,)


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": f"Harbour/{APP_VERSION}",
                                               "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def final_url(url, timeout=15):
    """Follow redirects with a HEAD request and return where we end up (no GitHub API quota used)."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": f"Harbour/{APP_VERSION}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.geturl()


def url_exists(url):
    try:
        final_url(url)
        return True
    except Exception:
        return False


def rate_limit_message(ex):
    try:
        if ex.code in (403, 429) and ex.headers.get("X-RateLimit-Remaining") == "0":
            reset = int(ex.headers.get("X-RateLimit-Reset", "0"))
            when = datetime.datetime.fromtimestamp(reset).strftime("%H:%M") if reset else "later"
            return f"GitHub's hourly limit was reached — try again after {when}"
    except Exception:
        pass
    return None


def scan_block_devices():
    """Return (unmounted partitions, {devpath: hotplug}) using lsblk."""
    cols = "NAME,PATH,LABEL,SIZE,FSTYPE,MOUNTPOINTS,TYPE,HOTPLUG,RM,PARTTYPENAME"
    data = None
    for c in (cols, cols.replace("MOUNTPOINTS", "MOUNTPOINT")):
        try:
            r = subprocess.run(["lsblk", "-J", "-b", "-o", c], capture_output=True, text=True, timeout=3)
            if r.returncode == 0:
                data = json.loads(r.stdout)
                break
        except Exception:
            pass
    if not data:
        return [], {}

    def walk(nodes, parent_hot=False):
        for n in nodes or []:
            hot = bool(n.get("hotplug")) or bool(n.get("rm")) or parent_hot
            yield n, hot
            yield from walk(n.get("children"), hot)

    unmounted, hot_map = [], {}
    for n, hot in walk(data.get("blockdevices")):
        path = n.get("path") or ("/dev/" + n.get("name", ""))
        hot_map[path] = hot
        if n.get("type") not in ("part", "disk", "crypt", "lvm", "md"):
            continue
        fs = (n.get("fstype") or "").lower()
        if not fs or fs in ("swap", "crypto_luks", "lvm2_member", "linux_raid_member", "zfs_member",
                            "bitlocker", "iso9660_hybrid"):
            continue
        mps = n.get("mountpoints")
        if mps is None:
            mps = [n.get("mountpoint")]
        if any(m for m in mps):
            continue
        if (n.get("parttypename") or "") in ("EFI System", "Microsoft reserved", "BIOS boot",
                                             "Windows recovery environment", "Linux swap"):
            continue
        if n.get("name", "").startswith(("zram", "loop")):
            continue
        size = int(n.get("size") or 0)
        if size < 64 * 1024 * 1024:
            continue
        label = n.get("label") or f"{human_size(size)} Volume"
        unmounted.append({"name": label, "path": "", "device": path, "mounted": False,
                          "removable": hot, "canUnmount": False,
                          "icon": "drive-removable-media" if hot else "drive-harddisk",
                          "freeText": f"{human_size(size)} · Not mounted", "used": -1, "fs": fs})
    return unmounted, hot_map


def _avahi_unescape(s):
    return re.sub(r"\\(\d{3})", lambda m: chr(int(m.group(1))), s)


def discover_hosts():
    """Find SMB / SFTP servers on the LAN via Avahi (mDNS)."""
    if not shutil.which("avahi-browse"):
        return []
    me = socket.gethostname().split(".")[0].lower()
    found = {}
    for svc, scheme in (("_smb._tcp", "smb"), ("_sftp-ssh._tcp", "sftp")):
        try:
            r = subprocess.run(["avahi-browse", "-rtpk", svc], capture_output=True, text=True, timeout=8)
        except Exception:
            continue
        for line in r.stdout.splitlines():
            p = line.split(";")
            if len(p) < 9 or p[0] != "=":
                continue
            name, host, addr = _avahi_unescape(p[3]), p[6], p[7]
            if host.split(".")[0].lower() == me:
                continue
            key = (scheme, host.lower())
            if key in found and p[2] != "IPv4":
                continue
            found[key] = {"name": name, "host": host, "addr": addr, "scheme": scheme}
    return sorted(found.values(), key=lambda h: (h["name"].lower(), h["scheme"]))


def win_share_path(url):
    """smb://[user[:pass]@]server/share/dir -> //server/share/dir, connecting with `net use`
    first when a user name is given. Returns (path, error)."""
    m = re.match(r"^smb://(?:([^@/]*)@)?([^/]+)(/.*)?$", url)
    if not m:
        return None, "Windows can only open SMB shares (smb://server/share)"
    cred, host, rest = m.group(1), m.group(2), (m.group(3) or "/").rstrip("/")
    unc = "//" + host + rest
    if cred and rest.count("/") >= 1 and rest != "":
        user, _, pw = cred.partition(":")
        share = "\\\\" + host + "\\" + rest.strip("/").split("/")[0]
        try:
            r = subprocess.run(["net", "use", share] + ([unquote(pw)] if pw else []) + ["/user:" + unquote(user)],
                               capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode != 0 and "1219" not in (r.stdout + r.stderr):
                return None, (r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "Couldn't connect"
        except Exception as ex:
            return None, str(ex)
    return unc, None


def kiofuse_mount(url):
    """Ask KDE's kio-fuse to expose a remote URL as a local folder. Returns (path, error)."""
    if IS_WIN:
        return win_share_path(url)
    cmds = [["gdbus", "call", "--session", "--dest", "org.kde.KIOFuse", "--object-path", "/org/kde/KIOFuse",
             "--method", "org.kde.KIOFuse.VFS.mountUrl", url],
            ["qdbus6", "org.kde.KIOFuse", "/org/kde/KIOFuse", "org.kde.KIOFuse.VFS.mountUrl", url],
            ["qdbus", "org.kde.KIOFuse", "/org/kde/KIOFuse", "org.kde.KIOFuse.VFS.mountUrl", url]]
    err = "Install kio-fuse to open network folders:  sudo pacman -S kio-fuse kio-extras"
    for c in cmds:
        if not shutil.which(c[0]):
            continue
        try:
            r = subprocess.run(c, capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired:
            return None, "The server didn't respond in time"
        except Exception as ex:
            err = str(ex)
            continue
        out = r.stdout.strip()
        if r.returncode == 0:
            m = re.search(r"'(/[^']+)'", out)
            path = m.group(1) if m else (out.splitlines()[-1].strip() if out else "")
            if is_local(path) and os.path.isdir(path):
                return path, None
            err = "The server was reached but the folder couldn't be opened"
        else:
            msg = (r.stderr or out).strip()
            if "ServiceUnknown" in msg or "not provided" in msg or "No such" in msg:
                err = "kio-fuse isn't installed:  sudo pacman -S kio-fuse kio-extras"
            elif msg:
                last = msg.splitlines()[-1]
                last = re.sub(r"^.*Error[^:]*:\s*", "", last)
                err = last[:200] or err
                if "ccess" in last or "denied" in last.lower() or "uthentic" in last:
                    err = "Access denied — use Connect to Server and enter a username and password"
            break
    return None, err


def smb_shares(host):
    """List shares on an SMB host. Returns (names, error)."""
    if IS_WIN:
        try:
            r = subprocess.run(["net", "view", "\\\\" + host, "/all"], capture_output=True, text=True,
                               timeout=20, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            shares = []
            for line in r.stdout.splitlines():
                mm = re.match(r"^(\S.*?)\s{2,}(Disk|Platte|Disque|Disco)\b", line)
                if mm and not mm.group(1).endswith("$"):
                    shares.append(mm.group(1).strip())
            return (shares, None) if shares else (None, (r.stderr or "No shared folders found").strip())
        except Exception as ex:
            return None, str(ex)
    if shutil.which("smbclient"):
        try:
            r = subprocess.run(["smbclient", "-L", "//" + host, "-N", "-g"], capture_output=True, text=True, timeout=15)
            shares = [l.split("|")[1] for l in r.stdout.splitlines() if l.startswith("Disk|") and l.count("|") >= 2]
            shares = [x for x in shares if not x.endswith("$")]
            if shares:
                return shares, None
        except Exception:
            pass
    path, err = kiofuse_mount(f"smb://{host}/")
    if path:
        try:
            return sorted(n for n in os.listdir(path) if not n.endswith("$")), None
        except OSError as ex:
            return None, ex.strerror or str(ex)
    return None, err


ARCHIVE_EXTS = sorted([".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst", ".tar.lz", ".tgz", ".txz", ".tbz2", ".tbz",
                       ".tzst", ".tar", ".zip", ".cbz", ".rar", ".cbr", ".7z", ".cb7"], key=len, reverse=True)
TAR_PY_EXTS = (".tar.gz", ".tar.xz", ".tar.bz2", ".tgz", ".txz", ".tbz2", ".tbz", ".tar")


def archive_stem(name):
    low = name.lower()
    for e in ARCHIVE_EXTS:
        if low.endswith(e) and len(name) > len(e):
            return name[:-len(e)]
    return None


def _external_extract(path, out, kind):
    """Extract with whichever command-line tool is installed."""
    tools = []
    if kind == "rar":
        tools = [("unrar", ["unrar", "x", "-o+", "-y", "-p-", path, out + "/"]),
                 ("7z", ["7z", "x", "-y", "-p", "-o" + out, path]),
                 ("7zz", ["7zz", "x", "-y", "-p", "-o" + out, path]),
                 ("unar", ["unar", "-f", "-D", "-p", "", "-o", out, path]),
                 ("bsdtar", ["bsdtar", "-xf", path, "-C", out])]
        hint = "Install a RAR extractor:  sudo pacman -S unrar   (or 7zip)"
    elif kind == "7z":
        tools = [("7z", ["7z", "x", "-y", "-p", "-o" + out, path]),
                 ("7zz", ["7zz", "x", "-y", "-p", "-o" + out, path]),
                 ("7za", ["7za", "x", "-y", "-p", "-o" + out, path]),
                 ("bsdtar", ["bsdtar", "-xf", path, "-C", out])]
        hint = "Install 7-Zip:  sudo pacman -S 7zip"
    else:  # zip fallback / zstd tar etc.
        tools = [("7z", ["7z", "x", "-y", "-p", "-o" + out, path]),
                 ("bsdtar", ["bsdtar", "-xf", path, "-C", out]),
                 ("tar", ["tar", "-xf", path, "-C", out])]
        hint = "No tool available for this archive (install 7zip or libarchive)"
    for name, cmd in tools:
        if not shutil.which(name):
            continue
        r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if r.returncode == 0:
            return
        msg = (r.stderr or r.stdout or "").strip()
        if re.search(r"passw|encrypt|wrong password", msg, re.I):
            raise RuntimeError("the archive is password protected")
        raise RuntimeError((msg.splitlines() or ["extraction failed"])[-1][:200])
    raise RuntimeError(hint)


def _extract_into(path, out):
    low = path.lower()
    if low.endswith((".zip", ".cbz")):
        try:
            with zipfile.ZipFile(path) as z:
                if any(i.flag_bits & 0x1 for i in z.infolist()):
                    raise RuntimeError("the archive is password protected")
                z.extractall(out)
                for info in z.infolist():   # keep executable bits
                    mode = (info.external_attr >> 16) & 0o777
                    if mode & 0o111 and not info.is_dir():
                        target = os.path.join(out, info.filename)
                        if os.path.isfile(target):
                            os.chmod(target, mode | 0o600)
            return
        except (NotImplementedError, zipfile.BadZipFile):
            _external_extract(path, out, "zip")
            return
    if low.endswith(TAR_PY_EXTS):
        with tarfile.open(path) as t:
            try:
                t.extractall(out, filter="data")
            except TypeError:
                t.extractall(out)
        return
    if low.endswith((".rar", ".cbr")):
        _external_extract(path, out, "rar")
    elif low.endswith((".7z", ".cb7")):
        _external_extract(path, out, "7z")
    else:  # .tar.zst, .tar.lz ...
        _external_extract(path, out, "tar")


def extract_archive(path, mode):
    """mode 'here': contents go next to the archive (wrapped in a folder if there is more than one item);
    mode 'folder': always into a new folder named after the archive. Returns the new path."""
    parent = os.path.dirname(os.path.abspath(path))
    stem = archive_stem(os.path.basename(path)) or os.path.basename(path) + " (extracted)"
    if not os.access(parent, os.W_OK):
        raise RuntimeError("no permission to write in " + parent)
    tmp = tempfile.mkdtemp(prefix=".harbour-extract-", dir=parent)
    try:
        _extract_into(path, tmp)
        items = os.listdir(tmp)
        if not items:
            raise RuntimeError("the archive is empty")
        if mode == "here" and len(items) == 1:
            final = unique_path(os.path.join(parent, items[0]))
            os.rename(os.path.join(tmp, items[0]), final)
            os.rmdir(tmp)
        else:
            final = unique_path(os.path.join(parent, stem))
            os.rename(tmp, final)
            os.chmod(final, 0o755)
        return final
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


COMPRESS_FORMATS = (".zip", ".tar.gz", ".tar.xz", ".7z")


def seven_zip_tool():
    """The 7-Zip command-line program, if one is installed (for .7z archives)."""
    for name in ("7z", "7zz", "7za"):
        p = shutil.which(name)
        if p:
            return p
    if IS_WIN:
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            p = os.path.join(base, "7-Zip", "7z.exe")
            if os.path.isfile(p):
                return p
    return ""


def compress_target(paths, ext):
    """Where 'Compress' puts the new archive: next to the items, named after the one item
    (without its extension, like Windows does) or after their folder when there are several."""
    paths = [os.path.abspath(p) for p in paths]
    parent = os.path.dirname(paths[0])
    if len(paths) == 1:
        name = os.path.basename(paths[0].rstrip(os.sep)) or "Archive"
        if not os.path.isdir(paths[0]):
            name = archive_stem(name) or os.path.splitext(name)[0] or name
    else:
        name = os.path.basename(parent.rstrip(os.sep)) or "Archive"
    cand, i = os.path.join(parent, name + ext), 1
    while os.path.lexists(cand):
        cand = os.path.join(parent, f"{name} ({i}){ext}")
        i += 1
    return cand


class _CountingReader:
    """A file wrapper that counts bytes into a Progress as tarfile reads them."""
    def __init__(self, f, prog):
        self.f, self.prog = f, prog

    def read(self, n=-1):
        b = self.f.read(n)
        if b:
            self.prog.add(len(b))
        return b


def _compress_walk(paths, skip):
    """Yield (path, name inside the archive) for the items and everything in them."""
    for top in paths:
        top = os.path.abspath(top)
        base = os.path.dirname(top.rstrip(os.sep))
        stack = [top]
        while stack:
            p = stack.pop()
            if os.path.normcase(p) == os.path.normcase(skip):
                continue
            arc = os.path.relpath(p, base).replace(os.sep, "/")
            yield p, arc
            if os.path.isdir(p) and not os.path.islink(p):
                try:
                    kids = sorted(os.scandir(p), key=lambda d: d.name, reverse=True)
                except OSError:
                    kids = []
                stack.extend(d.path for d in kids)


def compress_items(paths, dest, prog, pause_proc=None):
    """Make the archive `dest` (.zip, .tar.gz, .tar.xz or .7z) from the files and folders in `paths`,
    counting bytes into prog so Pause and Stop work. A partly written archive is removed on failure."""
    low = dest.lower()
    try:
        if low.endswith(".7z"):
            _compress_7z(paths, dest, prog, pause_proc)
        elif low.endswith(".zip"):
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for p, arc in _compress_walk(paths, dest):
                    if os.path.islink(p) and not os.path.exists(p):
                        continue                                  # broken link: nothing to store
                    if os.path.isdir(p):
                        z.writestr(zipfile.ZipInfo.from_file(p, arc), b"")
                        continue
                    if not os.path.isfile(p):
                        continue                                  # sockets, fifos, devices
                    info = zipfile.ZipInfo.from_file(p, arc)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    prog.file(os.path.basename(p))
                    with open(p, "rb") as src, z.open(info, "w", force_zip64=info.file_size > 0x7FFF0000) as out:
                        while True:
                            b = src.read(1 << 20)
                            if not b:
                                break
                            out.write(b)
                            prog.add(len(b))
        else:
            mode = "w:xz" if low.endswith((".tar.xz", ".txz")) else "w:gz"
            with tarfile.open(dest, mode) as t:
                for p, arc in _compress_walk(paths, dest):
                    try:
                        ti = t.gettarinfo(p, arc)
                    except OSError:
                        continue
                    if ti is None:
                        continue
                    if ti.isreg():
                        prog.file(os.path.basename(p))
                        with open(p, "rb") as src:
                            t.addfile(ti, _CountingReader(src, prog))
                    elif ti.isdir() or ti.issym() or ti.islnk():
                        t.addfile(ti)
        prog.report(force=True)
        return dest
    except BaseException:
        try:
            os.remove(dest)
        except OSError:
            pass
        raise


def suspend_process(proc, pause):
    """Freeze or thaw a child process (used to pause 7-Zip)."""
    try:
        if IS_WIN:
            import ctypes
            fn = ctypes.windll.ntdll.NtSuspendProcess if pause else ctypes.windll.ntdll.NtResumeProcess
            fn(ctypes.c_void_p(int(proc._handle)))
        else:
            os.kill(proc.pid, signal.SIGSTOP if pause else signal.SIGCONT)
    except Exception:
        pass


def _compress_7z(paths, dest, prog, pause_proc):
    tool = seven_zip_tool()
    if not tool:
        raise RuntimeError("7-Zip isn't installed" + ("" if IS_WIN else "  (sudo pacman -S 7zip)"))
    if os.path.isfile(dest) and os.path.getsize(dest) == 0:
        os.remove(dest)                               # the placeholder: 7-Zip would try to add to it
    parent = os.path.dirname(os.path.abspath(paths[0]))
    names = [os.path.relpath(os.path.abspath(p), parent) for p in paths]
    flags = subprocess.CREATE_NO_WINDOW if IS_WIN else 0
    proc = subprocess.Popen([tool, "a", "-t7z", "-bsp1", "-bso0", "-bse1", "-y", dest, "--"] + names,
                            cwd=parent, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, creationflags=flags)
    out, buf = [], b""
    try:
        while True:
            ch = proc.stdout.read1(4096) if hasattr(proc.stdout, "read1") else proc.stdout.read(64)
            if not ch:
                break
            buf += ch
            parts = re.split(rb"[\r\n\x08]+", buf)
            buf = parts.pop()
            for line in parts:
                s = line.decode(errors="replace").strip()
                m = re.match(r"(\d+)%(?:\s+\d+)?\s*[+U]?\s*(.*)", s)
                if m:
                    want = prog.total * int(m.group(1)) / 100.0
                    if m.group(2):
                        prog.name = os.path.basename(m.group(2).strip())
                    if pause_proc:
                        pause_proc(proc)
                    prog.add(max(0.0, want - prog.done))
                elif s:
                    out.append(s)
        proc.wait()
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    if proc.returncode not in (0, 1):                 # 1 = warnings (e.g. a file was in use)
        raise RuntimeError(([l for l in out if "rror" in l] or out or ["7-Zip failed"])[-1][:200])


def refresh_icon_cache():
    """Make Plasma pick up a changed app icon without logging out."""
    cache_home = os.environ.get("XDG_CACHE_HOME", os.path.join(HOME, ".cache"))
    for name in ("icon-cache.kcache",):
        try:
            os.remove(os.path.join(cache_home, name))
        except OSError:
            pass
    hicolor = os.path.join(DATA_HOME, "icons", "hicolor")
    try:
        os.utime(hicolor)
    except OSError:
        pass
    for tool in ("kbuildsycoca6", "kbuildsycoca5"):
        if shutil.which(tool):
            subprocess.Popen([tool], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            break


class NeedsAdmin(Exception):
    """Part of the item belongs to another user (usually root)."""
    def __init__(self, path, owner):
        super().__init__(f"part of it belongs to {owner}")
        self.path, self.owner = path, owner


def _owner_name(uid):
    try:
        import pwd
        return pwd.getpwuid(uid).pw_name
    except Exception:
        return str(uid)


def force_remove(path):
    """Delete a file or folder tree the way the user expects: read-only folders of their own
    are made writable first (plain rmtree stops at the first one). Raises NeedsAdmin when
    something inside belongs to another user, since only root can remove that."""
    if os.path.islink(path) or not os.path.isdir(path):
        try:
            os.remove(path)
        except PermissionError:
            if IS_WIN:           # a read-only file (common on network shares): clear the flag
                os.chmod(path, stat.S_IWRITE)
            else:
                parent = os.path.dirname(path)
                os.chmod(parent, os.stat(parent).st_mode | stat.S_IRWXU)
            os.remove(path)
        return
    uid = UID
    foreign = None

    def fix(p):
        nonlocal foreign
        try:
            st = os.lstat(p)
        except OSError:
            return
        if st.st_uid != uid and foreign is None:
            foreign = (p, st.st_uid)
        if st.st_uid == uid and not stat.S_ISLNK(st.st_mode) and (st.st_mode & stat.S_IRWXU) != stat.S_IRWXU:
            try:
                os.chmod(p, st.st_mode | stat.S_IRWXU)
            except OSError:
                pass

    fix(path)
    for root, dirs, _files in os.walk(path, topdown=True, onerror=lambda e: None):
        for d in dirs:                       # unlock each folder before os.walk tries to enter it
            fix(os.path.join(root, d))
    def unlock_and_retry(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)        # Windows: read-only files stop rmtree
        func(p)
    try:
        if IS_WIN:
            shutil.rmtree(path, onexc=unlock_and_retry) if sys.version_info >= (3, 12) else shutil.rmtree(path, onerror=unlock_and_retry)
        else:
            shutil.rmtree(path)
    except PermissionError:
        if foreign:
            raise NeedsAdmin(foreign[0], _owner_name(foreign[1]))
        raise


class Cancelled(Exception):
    pass


def tree_stats(path, stop=None):
    """(bytes, files) of the regular files under path (doesn't follow symlinks)."""
    try:
        st = os.lstat(path)
    except OSError:
        return 0, 0
    if not stat.S_ISDIR(st.st_mode):
        return (st.st_size, 1) if stat.S_ISREG(st.st_mode) else (0, 0)
    total = count = 0
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        if stop and stop():
            raise Cancelled()
        for f in files:
            try:
                st = os.lstat(os.path.join(root, f))
                if stat.S_ISREG(st.st_mode):
                    total += st.st_size
                    count += 1
            except OSError:
                pass
    return total, count


def tree_size(path, stop=None):
    """Total bytes of regular files under path (doesn't follow symlinks)."""
    return tree_stats(path, stop)[0]


def time_left_text(sec):
    """'About 2 minutes and 30 seconds', like Windows' copy dialog."""
    sec = int(round(sec))
    if sec < 5:
        return "A few seconds"
    if sec < 60:
        return f"About {sec} seconds" if sec >= 10 else "About 10 seconds"
    if sec < 3600:
        m, s_ = divmod(sec, 60)
        s_ = s_ // 10 * 10
        mins = f"{m} minute" + ("s" if m != 1 else "")
        return f"About {mins}" + (f" and {s_} seconds" if s_ and m < 10 else "")
    h, m = divmod(sec // 60, 60)
    hrs = f"{h} hour" + ("s" if h != 1 else "")
    return f"About {hrs}" + (f" and {m} minute" + ("s" if m != 1 else "") if m else "")


class Progress:
    """Counts bytes for one operation and reports at most ~8 times a second.
    `pause`, when given, is called between chunks and blocks while the job is paused."""
    def __init__(self, total, emit, stop, pause=None):
        self.total, self.done, self.emit, self.stop, self.pause = total, 0, emit, stop, pause
        self.name, self.last = "", 0.0
        self.files = 0          # files started so far

    def file(self, name):
        # throttled like add(): forcing a report per file made the UI thread redraw the transfers
        # window for every file, so a folder of 50,000 small files took 77 s instead of 2-3 s
        self.name = name
        self.files += 1
        self.report()

    def add(self, n):
        self.done += n
        if self.pause:
            self.pause()
        if self.stop():
            raise Cancelled()
        self.report()

    def report(self, force=False):
        now = time.monotonic()
        if force or now - self.last > 0.12:
            self.last = now
            self.emit(self.done, self.total, self.name)


def copy_with_progress(src, dst, prog, skipped=None):
    """Copy a file, symlink or whole folder to dst (which must not exist), counting bytes.
    With a `skipped` list, anything inside a folder that disappears while it's being copied
    (deleted or moved away mid-copy), or that can't be read, is noted there as (path, reason)
    and the copy carries on with the rest, as Explorer does, instead of failing as a whole."""
    st = os.lstat(src)
    if stat.S_ISLNK(st.st_mode):
        os.symlink(os.readlink(src), dst)
        return
    if stat.S_ISDIR(st.st_mode):
        os.makedirs(dst)
        try:
            with os.scandir(src) as it:
                entries = list(it)              # read the listing now: the folder can change under us
        except OSError as ex:
            why = source_problem(ex, src) if skipped is not None else ""
            if not why:
                raise
            skipped.append((src, why))
            entries = []
        for de in entries:
            try:
                copy_with_progress(de.path, os.path.join(dst, de.name), prog, skipped)
            except OSError as ex:
                why = source_problem(ex, de.path) if skipped is not None else ""
                if not why:
                    raise
                skipped.append((de.path, why))
        try:
            shutil.copystat(src, dst, follow_symlinks=False)
        except OSError:
            pass
        return
    if not stat.S_ISREG(st.st_mode):
        return                                  # sockets, fifos, devices: skip
    prog.file(os.path.basename(src))
    try:
        copy_file_fast(src, dst, prog)
    except OSError:
        if skipped is not None and os.path.lexists(dst):
            try:                                # don't leave half a file behind if it gets skipped
                os.remove(dst)
            except OSError:
                pass
        raise
    try:
        shutil.copystat(src, dst, follow_symlinks=False)
    except OSError:
        pass


def source_problem(ex, path):
    """Why copying `path` failed if the fault is the source's (so the item can be skipped and the
    copy go on): "" when it's something else, like a full or read-only destination."""
    if isinstance(ex, Cancelled):
        return ""
    if not os.path.lexists(path):
        return "no longer there (removed during the copy)"
    if isinstance(ex, (PermissionError, FileNotFoundError)) or getattr(ex, "winerror", 0) in (5, 32, 33):
        try:                                    # can we read it? (the error might be about the destination)
            if os.path.isdir(path) and not os.path.islink(path):
                with os.scandir(path) as it:
                    next(it, None)
            elif os.path.isfile(path):
                with open(path, "rb") as f:
                    f.read(1)
            else:
                return ""
        except PermissionError:
            return "couldn't be read (no permission, or in use)"
        except FileNotFoundError:
            return "no longer there (removed during the copy)"
        except OSError:
            return ""
    return ""


FAST_COPY = {"how": ""}       # the last way a file was copied (for the self-test)


def copy_file_fast(src, dst, prog):
    """Copy one file's data the fastest way the system offers, still counting bytes so the
    transfers window, Pause and Stop keep working:
    Windows: CopyFileEx (what Explorer uses; server-side copies on shares, keeps metadata).
    Linux: a reflink (instant on Btrfs/XFS: the copy shares the data until changed), else
    copy_file_range (the kernel copies, server-side on NFS/SMB mounts), else plain reads/writes."""
    if IS_WIN and _win_copy_file(src, dst, prog):
        return
    with open(src, "rb") as fi, open(dst, "xb") as fo:
        size = os.fstat(fi.fileno()).st_size
        if not IS_WIN and size > 0:
            try:
                import fcntl
                fcntl.ioctl(fo.fileno(), 0x40049409, fi.fileno())          # FICLONE
                FAST_COPY["how"] = "reflink"
                prog.add(size)
                return
            except (OSError, ImportError):
                pass
            if hasattr(os, "copy_file_range"):
                try:
                    while True:
                        n = os.copy_file_range(fi.fileno(), fo.fileno(), 8 << 20)
                        if n <= 0:
                            break
                        prog.add(n)
                    if fo.tell() >= size:
                        FAST_COPY["how"] = "copy_file_range"
                        return
                except OSError as ex:
                    if ex.errno not in (errno.EXDEV, errno.ENOSYS, errno.EOPNOTSUPP, errno.EINVAL,
                                        errno.EBADF, errno.EPERM, getattr(errno, "ENOTSUP", errno.EOPNOTSUPP)):
                        raise
                # carry on from where the kernel stopped
                fi.seek(fo.tell())
        FAST_COPY["how"] = "read/write"
        while True:
            chunk = fi.read(1 << 20)
            if not chunk:
                break
            fo.write(chunk)
            prog.add(len(chunk))


_WIN_COPY = {}


def _win_copy_file(src, dst, prog):
    """CopyFileExW with a progress callback; Pause blocks inside the callback, Stop cancels the
    copy (Windows then removes the partial file). Returns False if it isn't available."""
    try:
        import ctypes
        from ctypes import wintypes
        if "fn" not in _WIN_COPY:
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            cb_type = ctypes.WINFUNCTYPE(wintypes.DWORD, ctypes.c_longlong, ctypes.c_longlong, ctypes.c_longlong,
                                         ctypes.c_longlong, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
                                         wintypes.HANDLE, ctypes.c_void_p)
            fn = k32.CopyFileExW
            fn.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, cb_type, ctypes.c_void_p,
                           ctypes.POINTER(wintypes.BOOL), wintypes.DWORD]
            fn.restype = wintypes.BOOL
            _WIN_COPY.update(fn=fn, cb_type=cb_type)
    except Exception:
        return False
    state = {"seen": 0, "exc": None}

    def progress(total, transferred, _ss, _st, _sn, _reason, _hs, _hd, _data):
        try:
            delta = transferred - state["seen"]
            state["seen"] = transferred
            if delta > 0:
                prog.add(delta)
            elif prog.stop():
                raise Cancelled()
            return 0                      # PROGRESS_CONTINUE
        except BaseException as ex:       # Cancelled, or anything else: stop the copy and re-raise below
            state["exc"] = ex
            return 1                      # PROGRESS_CANCEL
    cb = _WIN_COPY["cb_type"](progress)
    cancel = wintypes.BOOL(False)
    ok = _WIN_COPY["fn"](os.path.abspath(src), os.path.abspath(dst), cb, None, ctypes.byref(cancel), 0x1)  # FAIL_IF_EXISTS
    if state["exc"] is not None:
        if os.path.lexists(dst):
            try:
                os.remove(dst)
            except OSError:
                pass
        raise state["exc"]
    if not ok:
        e = ctypes.WinError(ctypes.get_last_error())
        e.filename = src
        raise e
    FAST_COPY["how"] = "CopyFileEx"
    return True


def needs_permission(path, what):
    """Would Windows want an administrator's permission for this (as in Program Files)?
    what: "file" or "folder" to put one in the folder `path`, "remove" to delete, move or rename `path`.
    Only looks, changes nothing. Always False on Linux and for network folders, where that wouldn't help."""
    if not IS_WIN or not is_local(path) or is_network_path(path.rstrip("/\\") + "/x"):
        return False
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        right = {"file": 0x2, "folder": 0x4, "remove": 0x10000}[what]        # FILE_ADD_FILE, _SUBDIRECTORY, DELETE
        # FILE_FLAG_BACKUP_SEMANTICS opens folders too; what's removed is a link itself, not where it leads
        flags = 0x02000000 | (0x00200000 if what == "remove" else 0)
        h = k32.CreateFileW(os.path.abspath(path), right, 0x7, None, 3, flags, None)
        if h is None or h == ctypes.c_void_p(-1).value:
            return ctypes.get_last_error() == 5                              # ERROR_ACCESS_DENIED
        k32.CloseHandle(h)
    except Exception as ex:
        print(f"permission check: {ex}", file=sys.stderr)
    return False


def win_file_ops(ops, hwnd=0, recycle=False):
    """Let Windows itself do file operations (IFileOperation, as File Explorer does): it shows its
    administrator prompt when one is needed, and its own progress and questions. Harbour itself never runs
    as administrator. ops: ("new folder" | "new file", folder, name), ("rename", path, name),
    ("copy" | "move", path, folder, name or None) and ("delete", path).
    Waits until it's done, so not for the window's thread. Returns "" | "cancelled" | what went wrong."""
    out = []

    def work():
        import ctypes as ct
        import uuid
        from ctypes import wintypes as wt
        ole, shell = ct.WinDLL("ole32"), ct.WinDLL("shell32")
        ole.CoCreateInstance.argtypes = [ct.c_void_p, ct.c_void_p, wt.DWORD, ct.c_void_p, ct.c_void_p]
        shell.SHCreateItemFromParsingName.argtypes = [wt.LPCWSTR, ct.c_void_p, ct.c_void_p, ct.c_void_p]
        held = []

        def guid(text):
            return (ct.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)

        def call(obj, index, *args):
            vt = ct.cast(ct.cast(obj, ct.POINTER(ct.c_void_p))[0], ct.POINTER(ct.c_void_p))
            return ct.WINFUNCTYPE(ct.c_long, ct.c_void_p, *[a[0] for a in args])(vt[index])(obj, *[a[1] for a in args])

        def need(hr):
            if hr < 0:
                raise ct.WinError(hr & 0xFFFF if (hr >> 16) & 0x1FFF == 7 else hr)

        def item(path):
            it = ct.c_void_p()
            need(shell.SHCreateItemFromParsingName(os.path.abspath(path), None,
                                                   guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), ct.byref(it)))
            held.append(it)
            return (ct.c_void_p, it)
        ole.CoInitializeEx(None, 0x2)
        try:
            fo = ct.c_void_p()
            need(ole.CoCreateInstance(guid("3AD05575-8857-4850-9277-11B85BDB8E09"), None, 0x17,
                                      guid("947AAB5F-0A5C-4C13-B4D6-4BF7836FC9F8"), ct.byref(fo)))
            held.append(fo)
            # FOF_NOCONFIRMMKDIR | FOF_NO_CONNECTED_ELEMENTS | FOFX_SHOWELEVATIONPROMPT
            # | FOFX_REQUIREELEVATION (straight to the administrator prompt, no "Continue?" before it)
            flags = 0x200 | 0x2000 | 0x40000 | 0x10000000
            if any(op[0] == "delete" for op in ops):
                flags |= 0x10                                   # FOF_NOCONFIRMATION: Harbour has asked already
            if recycle:                                         # FOF_WANTNUKEWARNING, FOFX_RECYCLEONDELETE, _ADDUNDORECORD
                flags |= 0x4000 | 0x80000 | 0x20000000
            need(call(fo, 5, (wt.DWORD, flags)))
            if hwnd:
                call(fo, 9, (wt.HWND, hwnd))
            none = (ct.c_void_p, None)
            for op in ops:
                what = op[0]
                if what in ("new folder", "new file"):
                    attr = 0x10 if what == "new folder" else 0x80
                    need(call(fo, 20, item(op[1]), (wt.DWORD, attr), (wt.LPCWSTR, op[2]), (wt.LPCWSTR, None), none))
                elif what == "rename":
                    need(call(fo, 12, item(op[1]), (wt.LPCWSTR, op[2]), none))
                elif what in ("copy", "move"):
                    need(call(fo, 16 if what == "copy" else 14, item(op[1]), item(op[2]), (wt.LPCWSTR, op[3]), none))
                elif what == "delete":
                    need(call(fo, 18, item(op[1]), none))
                else:
                    raise ValueError(what)
            hr = call(fo, 21)
            aborted = wt.BOOL(False)
            call(fo, 22, (ct.c_void_p, ct.byref(aborted)))
            # ERROR_CANCELLED (No in the prompt), COPYENGINE_E_USER_CANCELLED
            if hr & 0xFFFFFFFF in (0x800704C7, 0x80270000) or (hr >= 0 and aborted.value):
                out.append("cancelled")
            else:
                need(hr)
                out.append("")
        finally:
            for it in reversed(held):
                if it.value:
                    call(it, 2)                                 # Release
            ole.CoUninitialize()

    def guarded():
        try:
            work()
        except Exception as ex:
            out.append(getattr(ex, "strerror", None) or str(ex) or "Windows couldn't do it")
    # a thread of its own: the shell wants a single-threaded COM apartment, which Harbour's workers may not have
    th = threading.Thread(target=guarded, daemon=True)
    th.start()
    th.join()
    return out[0]


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:   # guard against the PID having been reused by something else
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"kioclient" in f.read()
    except OSError:
        return True


def kio_client():
    """KDE's command-line front end to KIO (kde-cli-tools)."""
    for name in ("kioclient", "kioclient6", "kioclient5"):
        if shutil.which(name):
            return name
    return None


_WIN_SID = None


def _win_sid():
    global _WIN_SID
    if _WIN_SID is None:
        _WIN_SID = ""
        try:     # this user's SID, straight from the process token
            import ctypes
            from ctypes import wintypes
            a32, k32 = ctypes.windll.advapi32, ctypes.windll.kernel32
            tok = wintypes.HANDLE()
            if a32.OpenProcessToken(k32.GetCurrentProcess(), 0x0008, ctypes.byref(tok)):
                need = wintypes.DWORD()
                a32.GetTokenInformation(tok, 1, None, 0, ctypes.byref(need))
                buf = ctypes.create_string_buffer(need.value)
                if a32.GetTokenInformation(tok, 1, buf, need, ctypes.byref(need)):
                    psid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
                    out = wintypes.LPWSTR()
                    if a32.ConvertSidToStringSidW(ctypes.c_void_p(psid), ctypes.byref(out)):
                        _WIN_SID = out.value
                        k32.LocalFree(out)
                k32.CloseHandle(tok)
        except Exception:
            pass
    return _WIN_SID


_TRASH_DIRS = {"at": 0.0, "dirs": []}
_TOP_TRASH = {"at": 0.0, "dirs": []}
_PSEUDO_FS = {"proc", "sysfs", "devtmpfs", "devpts", "tmpfs", "cgroup", "cgroup2", "securityfs", "pstore",
              "bpf", "debugfs", "tracefs", "configfs", "fusectl", "mqueue", "hugetlbfs", "autofs", "efivarfs",
              "binfmt_misc", "ramfs", "squashfs", "overlay", "nsfs", "rpc_pipefs", "selinuxfs"}


def _topdir_trashes():
    """Trash folders on other drives (freedesktop "$topdir/.Trash-$uid" and "$topdir/.Trash/$uid"):
    things deleted from a second disk or a USB stick go there, not into the home Trash, and KDE's
    Trash shows (and empties) them too. Network mounts are left out: looking at them can hang."""
    if time.time() - _TOP_TRASH["at"] < 20:
        return list(_TOP_TRASH["dirs"])
    out = []
    home_files = os.path.realpath(os.path.join(TRASH_DIR, "files"))
    try:
        with open("/proc/self/mounts", encoding="utf-8", errors="replace") as f:
            mounts = [ln.split() for ln in f]
    except OSError:
        mounts = []
    seen = set()
    for m in mounts:
        if len(m) < 3 or m[2] in _PSEUDO_FS or m[2] in ("cifs", "smb3", "nfs", "nfs4", "sshfs", "fuse.sshfs",
                                                          "fuse.kio-fuse", "fuse.gvfsd-fuse", "9p", "davfs"):
            continue
        top = m[1].replace("\\040", " ").replace("\\011", "\t").replace("\\134", "\\")
        if top in seen or top.startswith(("/proc", "/sys", "/dev", "/run/user")):
            continue
        seen.add(top)
        for cand in (os.path.join(top, f".Trash-{UID}", "files"), os.path.join(top, ".Trash", str(UID), "files")):
            try:
                if os.path.isdir(cand) and os.path.realpath(cand) != home_files:
                    out.append(cand)
            except OSError:
                pass
    _TOP_TRASH["at"], _TOP_TRASH["dirs"] = time.time(), out
    return out


def _info_dir(files_dir):
    """The info folder that goes with a Trash files folder."""
    return os.path.join(os.path.dirname(files_dir), "info")


def trash_dirs():
    """Folders that hold trashed items: the freedesktop Trash, or this user's Recycle Bin on each drive."""
    if not IS_WIN:
        return [os.path.join(TRASH_DIR, "files")] + _topdir_trashes()
    # looked up at most every 20 s: checking every drive letter is slow with network drives
    if time.time() - _TRASH_DIRS["at"] < 20:
        return list(_TRASH_DIRS["dirs"])
    out, sid = [], _win_sid()
    try:
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        letters = [chr(65 + i) for i in range(26) if mask >> i & 1 and i >= 2]
        letters = [L for L in letters if ctypes.windll.kernel32.GetDriveTypeW(f"{L}:\\") in (2, 3)]   # local disks only
    except Exception:
        letters = list("CDEFGHIJKLMNOPQRSTUVWXYZ")
    for letter in letters:
        rb = f"{letter}:/$Recycle.Bin"
        if not os.path.isdir(rb):
            continue
        if sid and os.path.isdir(f"{rb}/{sid}"):
            out.append(f"{rb}/{sid}")
            continue
        try:
            for de in os.scandir(rb):
                if de.name.startswith("S-1-5-21") and os.access(de.path, os.R_OK):
                    try:
                        os.listdir(de.path)
                        out.append(np(de.path))
                    except OSError:
                        pass
        except OSError:
            pass
    _TRASH_DIRS["at"], _TRASH_DIRS["dirs"] = time.time(), list(out)
    return out


def _trash_top(path):
    """(trash folder, top-level item name) for something inside the Trash, else (None, None)."""
    p = np(os.path.abspath(path))
    for d in trash_dirs():
        d = np(d)
        if p.lower().startswith(d.lower() + "/") if IS_WIN else p.startswith(d + os.sep):
            return d, p[len(d) + 1:].split("/")[0]
    return None, None


def _win_recycle_info(rpath):
    """Read a Recycle Bin $I record: (original path, deletion time, $I path)."""
    d, b = os.path.split(rpath)
    ipath = np(os.path.join(d, "$I" + b[2:]))
    with open(ipath, "rb") as f:
        data = f.read()
    ver = int.from_bytes(data[0:8], "little")
    ft = int.from_bytes(data[16:24], "little")
    if ver >= 2:
        n = int.from_bytes(data[24:28], "little")
        orig = data[28:28 + n * 2].decode("utf-16-le", "ignore")
    else:
        orig = data[24:24 + 520].decode("utf-16-le", "ignore")
    return np(orig.split("\x00", 1)[0]), ft / 1e7 - 11644473600, ipath


def trash_meta(folder, top):
    """(original path, deletion timestamp, record file) of a top-level Trash item; blanks if unknown."""
    try:
        if IS_WIN:
            return _win_recycle_info(folder + "/" + top)
        info = os.path.join(_info_dir(folder), top + ".trashinfo")
        cp = configparser.RawConfigParser(strict=False, delimiters=("=",), interpolation=None)
        cp.optionxform = str
        cp.read(info, encoding="utf-8")
        ti = cp["Trash Info"]
        dd = ti.get("DeletionDate", "")
        orig = unquote(ti.get("Path", ""))
        if orig and not orig.startswith("/"):        # a Trash on another drive keeps paths relative to that drive
            tdir = os.path.dirname(folder)            # …/.Trash-1000 or …/.Trash/1000
            topdir = os.path.dirname(tdir) if os.path.basename(tdir).startswith(".Trash-") else os.path.dirname(os.path.dirname(tdir))
            orig = os.path.join(topdir, orig)
        return orig, (datetime.datetime.fromisoformat(dd).timestamp() if dd else 0), info
    except Exception:
        return "", 0, (None if IS_WIN else os.path.join(_info_dir(folder), top + ".trashinfo"))


def trash_items():
    """Top-level items in the Trash: [(path, original path, deletion time)]."""
    out = []
    for d in trash_dirs():
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if IS_WIN and not n.startswith("$R"):
                continue
            orig, ts, _meta = trash_meta(np(d), n)
            out.append((np(os.path.join(d, n)), orig, ts))
    return out


def trash_forget(path):
    """Drop the record that goes with a top-level Trash item once the item itself is gone or restored."""
    d, top = _trash_top(path)
    if not d or top != os.path.basename(np(path).rstrip("/")):
        return
    _o, _t, meta = trash_meta(d, top)
    if meta and os.path.exists(meta) and not os.path.lexists(path):
        try:
            os.remove(meta)
        except OSError:
            pass


def freedesktop_trash(path):
    """Move to the home Trash ourselves (when Qt won't): only on the same drive as home."""
    try:
        files, info = os.path.join(TRASH_DIR, "files"), os.path.join(TRASH_DIR, "info")
        os.makedirs(files, mode=0o700, exist_ok=True)
        os.makedirs(info, mode=0o700, exist_ok=True)
        if os.lstat(path).st_dev != os.stat(files).st_dev:
            return False
        base = os.path.basename(path.rstrip("/"))
        name, n = base, 1
        while os.path.lexists(os.path.join(files, name)) or os.path.lexists(os.path.join(info, name + ".trashinfo")):
            n += 1
            stem, ext = os.path.splitext(base)
            name = f"{stem}.{n}{ext}"
        from urllib.parse import quote
        with open(os.path.join(info, name + ".trashinfo"), "x", encoding="utf-8") as f:
            f.write("[Trash Info]\nPath=" + quote(os.path.abspath(path)) + "\nDeletionDate=" +
                    datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S") + "\n")
        os.rename(path, os.path.join(files, name))
        return True
    except OSError:
        return False


def clean_trash_info():
    """Remove .trashinfo records whose item is gone (left behind by interrupted deletes)."""
    if IS_WIN:
        return
    for fdir in trash_dirs():
        idir = _info_dir(fdir)
        try:
            for de in os.scandir(idir):
                if de.name.endswith(".trashinfo") and not os.path.lexists(os.path.join(fdir, de.name[:-10])):
                    try:
                        os.remove(de.path)
                    except OSError:
                        pass
        except OSError:
            pass
    # KDE's size cache and "is the Trash empty" flag (the Trash icon on the panel/desktop reads it)
    try:
        if not any(os.listdir(d) for d in trash_dirs() if os.path.isdir(d)):
            open(os.path.join(TRASH_DIR, "directorysizes"), "w").close()
            rc = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "trashrc")
            if os.path.exists(rc):
                txt = open(rc, encoding="utf-8").read()
                if re.search(r"(?m)^Empty=false", txt):
                    open(rc, "w", encoding="utf-8").write(re.sub(r"(?m)^Empty=false", "Empty=true", txt))
    except OSError:
        pass


def self_command(args):
    """(program, arguments) that start another Harbour process."""
    if FROZEN:
        return sys.executable, list(args)
    return sys.executable, [os.path.abspath(__file__)] + list(args)


def finish_empty_trash():
    """After Harbour has deleted what it lists, let the system empty anything left that Harbour
    can't see (Recycle Bins on other drives, Trash on network mounts), so the bin on the desktop
    and panel shows empty too."""
    if IS_WIN:
        try:
            import ctypes
            # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND; it fails harmlessly when already empty
            if "--selftest" not in sys.argv:          # never touch a real Recycle Bin from the self-test
                ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x1 | 0x2 | 0x4)
        except Exception:
            pass
        _TRASH_DIRS["at"] = 0.0
        return
    if "--selftest" not in sys.argv:          # never touch a real Trash from the self-test
        kt = shutil.which("ktrash6") or shutil.which("ktrash5") or shutil.which("ktrash")
        if kt:
            try:
                subprocess.run([kt, "--empty"], timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass
        elif shutil.which("gio"):
            try:
                subprocess.run(["gio", "trash", "--empty"], timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass
    clean_trash_info()


def in_trash(path):
    return _trash_top(path)[0] is not None


def trash_original(path):
    """(original file name, record file) for an item in the Trash."""
    d, top = _trash_top(path)
    name = os.path.basename(np(path).rstrip("/"))
    if not d:
        return name, None
    orig, _ts, meta = trash_meta(d, top)
    if top == name:
        return (os.path.basename(orig.rstrip("/")) or name) if orig else name, meta
    return name, None


# Win+E opens File Explorer at "This PC", "Home" or "Quick access" depending on Explorer's
# "Open File Explorer to" setting; each has its own shell entry, so all three are redirected
WIN_E_CLSIDS = ("{52205fd8-5dfb-447d-801a-d0b52f2e83e1}", "{f874310e-b6b7-47dc-bc84-b9e6b38f5903}",
                "{679f85cb-0220-4080-b29b-5540cc05aab6}")
WIN_E_KEY = r"Software\Classes\CLSID\{52205fd8-5dfb-447d-801a-d0b52f2e83e1}\shell\opennewwindow"
WIN_FOLDER_KEYS = (r"Software\Classes\Directory\shell", r"Software\Classes\Drive\shell")


def _win_exe():
    return sys.executable if FROZEN else ""


def win_default_state():
    """True when Win+E and folders open in Harbour (set by the installer or in Settings)."""
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_E_KEY + r"\command") as k:
            return "harbour" in str(winreg.QueryValueEx(k, "")[0]).lower()
    except OSError:
        return False


def win_set_default(on, exe=None):
    """Make Harbour the file manager for Win+E and for opening folders and drives, or hand
    both back to File Explorer. Per user (HKCU), no admin needed. Returns an error or ""."""
    if not IS_WIN:
        return "Only on Windows"
    import winreg

    def delete_tree(root, path):
        try:
            with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as k:
                while True:
                    try:
                        sub = winreg.EnumKey(k, 0)
                    except OSError:
                        break
                    delete_tree(root, path + "\\" + sub)
            winreg.DeleteKey(root, path)
        except OSError:
            pass
    hk = winreg.HKEY_CURRENT_USER
    try:
        if on:
            exe = exe or _win_exe()
            if not exe:
                return "Install Harbour with Harbour-Setup.exe to make it the default"
            for clsid in WIN_E_CLSIDS:
                with winreg.CreateKey(hk, "Software\\Classes\\CLSID\\" + clsid + r"\shell\opennewwindow\command") as k:
                    winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f'"{exe}"')
                    winreg.SetValueEx(k, "DelegateExecute", 0, winreg.REG_SZ, "")
            for base in WIN_FOLDER_KEYS:
                with winreg.CreateKey(hk, base) as k:
                    winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "openinharbour")
                with winreg.CreateKey(hk, base + r"\openinharbour") as k:
                    winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "Open in Harbour")
                    winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, f'"{exe}",0')
                with winreg.CreateKey(hk, base + r"\openinharbour\command") as k:
                    winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f'"{exe}" "%1"')
        else:
            for clsid in WIN_E_CLSIDS:
                delete_tree(hk, "Software\\Classes\\CLSID\\" + clsid + r"\shell\opennewwindow")
                # remove the now-empty parents we created (never touches Windows' own HKLM entries)
                for sub in (r"\shell", ""):
                    try:
                        winreg.DeleteKey(hk, "Software\\Classes\\CLSID\\" + clsid + sub)
                    except OSError:
                        pass
            for base in WIN_FOLDER_KEYS:
                delete_tree(hk, base + r"\openinharbour")
                try:
                    with winreg.OpenKey(hk, base, 0, winreg.KEY_ALL_ACCESS) as k:
                        if winreg.QueryValueEx(k, "")[0] == "openinharbour":
                            winreg.DeleteValue(k, "")
                except OSError:
                    pass
        return ""
    except OSError as ex:
        return str(ex)


TRASH_NAME = "Recycle Bin" if IS_WIN else "Trash"

# Saves what is being dragged out of classic Outlook into a folder (see Backend._save_from_outlook)
OUTLOOK_SAVE_PS = r"""
param([string]$base, [int]$parentPid)
$ErrorActionPreference = 'Stop'
# Stays running beside Harbour (started when Outlook is open, or when a drag from it comes over a
# window) with hold of Outlook, so a drop only waits for Outlook to save. Each drop writes
# req-N.txt (first line the folder to save into, then one name per line); the answer is res-N.txt
# ("code`nmessage"). Exits when Harbour does.
$script:ol = $null
function Get-Outlook {
    if ($script:ol) { try { $null = $script:ol.Version; return $script:ol } catch { $script:ol = $null } }
    $script:ol = [Runtime.InteropServices.Marshal]::GetActiveObject('Outlook.Application')
    return $script:ol
}
if (-not $env:HARBOUR_OUTLOOK_TEST) { try { $null = Get-Outlook } catch {} }

function Save-Request([string[]]$lines) {
    $script:saved = 0
    $dest = $lines[0]
    $names = @($lines | Select-Object -Skip 1)
    if ($env:HARBOUR_OUTLOOK_TEST) {     # self-test: no Outlook, just prove the names arrive intact
        foreach ($nm in $names) { [IO.File]::WriteAllText([IO.Path]::Combine($dest, $nm), 'x'); $script:saved++ }
        return
    }
    $ol = Get-Outlook
    $exp = $ol.ActiveExplorer()
    $insp = $ol.ActiveInspector()
    $items = @()
    if ($exp) { foreach ($i in $exp.Selection) { $items += $i } }
    if ($insp -and $items.Count -eq 0) { $items += $insp.CurrentItem }
    $msgs = @($names | Where-Object { $_ -like '*.msg' })
    $want = @($names | Where-Object { $_ -notlike '*.msg' })
    for ($k = 0; $k -lt [Math]::Min($msgs.Count, $items.Count); $k++) {
        [void]$items[$k].SaveAs([IO.Path]::Combine($dest, [string]$msgs[$k]), 9)     # olMSGUnicode
        $script:saved++
    }
    if ($want.Count -gt 0) {
        $atts = @()
        foreach ($src in @($insp, $exp)) {
            if ($src) { try { foreach ($a in $src.AttachmentSelection) { $atts += $a } } catch {} }
        }
        if ($insp) { try { foreach ($a in $insp.CurrentItem.Attachments) { $atts += $a } } catch {} }
        foreach ($i in $items) { try { foreach ($a in $i.Attachments) { $atts += $a } } catch {} }
        $used = @{}
        foreach ($w in $want) {
            foreach ($a in $atts) {
                $fn = ''
                try { $fn = $a.FileName } catch {}
                $clean = ($fn -replace '[\/:*?"<>|]', '_').Trim()
                if ($clean -ine $w) { continue }
                $key = $clean + '|' + $a.Index + '|' + $a.Parent.EntryID
                if (-not $used.ContainsKey($key)) {
                    $used[$key] = 1
                    [void]$a.SaveAsFile([IO.Path]::Combine($dest, [string]$w))
                    $script:saved++
                    break
                }
            }
        }
    }
}

$tick = 0
while ($true) {
    foreach ($r in @([IO.Directory]::GetFiles($base, 'req-*.txt') | Sort-Object)) {
        $id = [IO.Path]::GetFileNameWithoutExtension($r).Substring(4)
        $code = 0; $msg = ''
        try {
            $lines = @([IO.File]::ReadAllLines($r, [Text.Encoding]::UTF8) | Where-Object { $_ -ne '' })
            Save-Request $lines
            if ($script:saved -eq 0) { $code = 2; $msg = 'nothing matched the dragged items' }
        } catch { $code = 1; $msg = $_.Exception.Message }
        try { [IO.File]::Delete($r) } catch {}
        $part = [IO.Path]::Combine($base, "res-$id.part")
        [IO.File]::WriteAllText($part, "$code`n$msg", [Text.Encoding]::UTF8)
        [IO.File]::Move($part, [IO.Path]::Combine($base, "res-$id.txt"))
    }
    Start-Sleep -Milliseconds 30
    $tick++
    if ($tick % 60 -eq 0 -and $parentPid -gt 0 -and -not (Get-Process -Id $parentPid -ErrorAction SilentlyContinue)) { exit 0 }
}
"""


class OutlookHelper(QObject):
    """One PowerShell helper for the whole app that keeps hold of classic Outlook (see
    OUTLOOK_SAVE_PS). Starting PowerShell and reaching Outlook takes seconds, so it is started as
    soon as Outlook is open (checked every 15 s) or something is dragged from it, not at the drop."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc, self.base, self.n = None, None, 0
        self.pending = {}
        self.poll = QTimer(self, interval=40)
        self.poll.timeout.connect(self._poll)
        self.watch = None

    def running(self):
        return self.proc is not None and self.proc.state() != QProcess.NotRunning

    def ensure(self):
        if self.running():
            return
        self.base = tempfile.mkdtemp(prefix="harbour-ol-")
        script = os.path.join(self.base, "helper.ps1")
        with open(script, "w", encoding="utf-8-sig") as f:
            f.write(OUTLOOK_SAVE_PS)
        proc = QProcess(self)
        proc.setProgram("powershell.exe")
        proc.setArguments(["-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", script,
                           self.base, str(os.getpid())])
        base = self.base
        proc.finished.connect(lambda *_: self._ended(proc, base))
        self.proc = proc
        proc.start()

    def _ended(self, proc, base):
        err = bytes(proc.readAllStandardError().data()).decode("utf-8", "ignore").strip()
        if proc is self.proc:
            self.proc = None
            for n, (cb, _t) in list(self.pending.items()):
                if os.path.exists(os.path.join(base, f"res-{n}.txt")):
                    continue
                del self.pending[n]
                cb(1, err.splitlines()[-1] if err else "the Outlook helper stopped")
        shutil.rmtree(base, ignore_errors=True)

    def stop(self):
        if self.running():
            p = self.proc
            self.proc = None
            p.kill()
            p.waitForFinished(3000)

    def watch_outlook(self):
        """Start the helper whenever classic Outlook is open (its main window is rctrl_renwnd32)."""
        if self.watch is not None:
            return
        self.watch = QTimer(self, interval=15000)

        def check():
            try:
                import ctypes
                if ctypes.windll.user32.FindWindowW("rctrl_renwnd32", None):
                    self.ensure()
            except Exception:
                pass
        self.watch.timeout.connect(check)
        self.watch.start()
        QTimer.singleShot(4000, check)

    def request(self, tmp, names, cb):
        """Ask for names to be saved into tmp; cb(code, message) when Outlook is done."""
        self.ensure()
        self.n += 1
        req = os.path.join(self.base, f"req-{self.n}.txt")
        with open(req + ".part", "w", encoding="utf-8") as f:     # renamed, so never read half-written
            f.write("\n".join([os.path.abspath(tmp)] + list(names)) + "\n")
        os.replace(req + ".part", req)
        self.pending[self.n] = (cb, time.monotonic())
        self.poll.start()

    def _poll(self):
        for n, (cb, t0) in list(self.pending.items()):
            res = os.path.join(self.base or "", f"res-{n}.txt")
            if self.base and os.path.exists(res):
                try:
                    with open(res, encoding="utf-8-sig") as f:
                        code, _, msg = f.read().partition("\n")
                    os.remove(res)
                except OSError:
                    continue
                del self.pending[n]
                cb(int(code.strip() or 1), msg.strip())
            elif time.monotonic() - t0 > 120:
                del self.pending[n]
                cb(1, "Outlook didn't answer")
        if not self.pending:
            self.poll.stop()


_OUTLOOK = {}


def outlook_helper():
    if "h" not in _OUTLOOK:
        _OUTLOOK["h"] = OutlookHelper(QGuiApplication.instance())
    return _OUTLOOK["h"]



def has_trash(path):
    """Windows keeps a Recycle Bin only on fixed drives: network drives and shares and USB
    sticks have none, so deleting there is for good (as in File Explorer). On Linux it's the
    network folders that have none (as in Dolphin), unless the home folder is on that share too."""
    if not IS_WIN:
        folder = os.path.realpath(os.path.dirname(path.rstrip("/")))      # a link may lead to a share
        if not is_network_path(folder + "/x"):
            return True
        try:
            return os.stat(folder).st_dev == os.stat(HOME).st_dev and is_network_path(HOME + "/x")
        except OSError:
            return False
    p = path.replace("/", "\\")
    if p.startswith("\\\\"):
        return False
    try:
        import ctypes
        return ctypes.windll.kernel32.GetDriveTypeW(p[:2] + "\\") == 3      # DRIVE_FIXED
    except Exception:
        return True


def is_share_root(path):
    """A computer or a whole share on the network, not a file or folder in one: never deleted."""
    p = path.rstrip("/")
    if not is_local(p):
        return p.startswith("network:") or "://" in p
    if IS_WIN:
        return re.fullmatch(r"//[^/]+(/[^/]+)?", p) is not None
    return re.search(r"/kio-fuse-[^/]+/(smb/[^/]+(/[^/]+)?|[^/]+/[^/]+)$", p) is not None


WIN_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def win_set_run_at_login(on, exe=None):
    """Start Harbour hidden when you sign in, so it opens instantly and can catch Win+E."""
    if not IS_WIN:
        return ""
    import winreg
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, WIN_RUN_KEY) as k:
            if on:
                exe = exe or _win_exe()
                if not exe:
                    return "Install Harbour with Harbour-Setup.exe to start it at sign-in"
                winreg.SetValueEx(k, "Harbour", 0, winreg.REG_SZ, f'"{exe}" --background')
            else:
                try:
                    winreg.DeleteValue(k, "Harbour")
                except OSError:
                    pass
        return ""
    except OSError as ex:
        return str(ex)


class TrayIcon:
    """Windows: while Harbour stays ready in the background, an icon in the notification area
    opens it, and its menu has Settings, the keyboard shortcuts and Quit."""

    def __init__(self, backend):
        from PySide6.QtWidgets import QMenu, QSystemTrayIcon
        self.backend = backend
        self.icon = QSystemTrayIcon(QGuiApplication.windowIcon())
        self.icon.setToolTip("Harbour")
        menu = QMenu()
        menu.addAction("Open Harbour", lambda: backend.trayAction.emit("open"))
        menu.addAction("New Tab", lambda: (backend.trayAction.emit("open"), backend.newTab("")))
        menu.addSeparator()
        menu.addAction("Settings…", lambda: backend.trayAction.emit("settings"))
        menu.addAction("Keyboard Shortcuts…", lambda: backend.trayAction.emit("shortcuts"))
        menu.addSeparator()
        self.keep = menu.addAction("Keep Running in the Background")
        self.keep.setCheckable(True)
        self.keep.triggered.connect(lambda on: backend.setResident(on))
        menu.addAction("Quit Harbour", backend.quitApp)
        self.menu = menu
        self.icon.setContextMenu(menu)
        self.icon.activated.connect(self._activated)
        backend.residentChanged.connect(self.update)
        self.update()

    def _activated(self, reason):
        from PySide6.QtWidgets import QSystemTrayIcon
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.backend.trayAction.emit("open")

    def tell(self, msg):
        """A notification. Windows needs the icon for it, so without one it shows for a moment."""
        self.icon.setVisible(True)
        self.icon.showMessage("Harbour", msg, QGuiApplication.windowIcon(), 6000)
        QTimer.singleShot(10000, self.update)

    def update(self):
        on = self.backend.resident
        self.keep.setChecked(on)
        self.icon.setVisible(on)


def win_hotkey(seq):
    """(virtual key, {"ctrl", "alt", "shift", "win"}) for "Ctrl+Shift+Z", or None for keys that
    shouldn't be taken outside Harbour: a plain letter, say, jumps to a name in File Explorer."""
    parts = seq.replace("++", "+Plus").split("+") if seq != "+" else []
    if not parts:
        return None
    names = {"Ctrl": "ctrl", "Alt": "alt", "Shift": "shift", "Meta": "win"}
    key, mods = parts[-1], {names.get(p, "") for p in parts[:-1]}
    if "" in mods:
        return None
    named = {"Esc": 0x1B, "Tab": 0x09, "Backspace": 0x08, "Return": 0x0D, "Enter": 0x0D, "Ins": 0x2D, "Del": 0x2E,
             "Home": 0x24, "End": 0x23, "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28,
             "PgUp": 0x21, "PgDown": 0x22, "Space": 0x20}
    if re.fullmatch(r"F([1-9]|1\d|2[0-4])", key):
        return 0x6F + int(key[1:]), mods
    if not mods - {"shift"}:
        return None
    if key in named:
        return named[key], mods
    if re.fullmatch(r"[A-Z0-9]", key):
        return ord(key), mods
    if IS_WIN:                                  # punctuation sits on different keys per keyboard layout
        import ctypes
        vk = ctypes.windll.user32.VkKeyScanW(ctypes.c_wchar("+" if key == "Plus" else key[:1])) & 0xFFFF
        if vk != 0xFFFF:
            return vk & 0xFF, mods
    return None


def explorer_selection(hwnd):
    """The files selected on the desktop or in the File Explorer window `hwnd`, in the order they
    are shown. Asks Explorer over COM, so not on the keyboard hook's thread."""
    import ctypes as ct
    import uuid
    from ctypes import wintypes as wt
    ole, u32 = ct.OleDLL("ole32"), ct.WinDLL("user32")
    ole.CoTaskMemFree.argtypes, ole.CoTaskMemFree.restype = [ct.c_void_p], None
    u32.FindWindowExW.argtypes = [wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR]
    u32.FindWindowExW.restype = wt.HWND

    class VARIANT(ct.Structure):
        _fields_ = [("vt", ct.c_ushort), ("r", ct.c_ushort * 3), ("val", ct.c_longlong), ("more", ct.c_void_p)]

    def guid(text):
        return (ct.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)
    held = []

    def call(obj, index, *args):
        """Method `index` of a COM object; args are (type, value)."""
        vt = ct.cast(ct.cast(obj, ct.POINTER(ct.c_void_p))[0], ct.POINTER(ct.c_void_p))
        return ct.WINFUNCTYPE(ct.c_long, ct.c_void_p, *[a[0] for a in args])(vt[index])(obj, *[a[1] for a in args])

    def get(obj, index, *args):
        """The same for a method whose last argument hands back an object: that object, or None."""
        out = ct.c_void_p()
        hr = call(obj, index, *args, (ct.c_void_p, ct.byref(out)))
        if hr < 0 or not out.value:
            return None
        held.append(out)
        return out

    def ask(obj, iid):
        return get(obj, 0, (ct.c_void_p, guid(iid)))

    def browser_of(disp):
        sp = ask(disp, "6D5140C1-7436-11CE-8034-00AA006009FA")                    # IServiceProvider
        return sp and get(sp, 3, (ct.c_void_p, guid("4C96BE40-915C-11CF-99D3-00AA004AE837")),   # top-level browser
                          (ct.c_void_p, guid("000214E2-0000-0000-C000-000000000046")))          # IShellBrowser

    def window_of(browser):
        h = wt.HWND()
        return h.value if call(browser, 3, (ct.c_void_p, ct.byref(h))) >= 0 else None

    ole.CoInitializeEx(None, 2)
    try:
        windows = ct.c_void_p()
        ole.CoCreateInstance(guid("9BA05972-F6A8-11CF-A442-00A0C90A8F39"), None, 4,
                             guid("85CB6900-4D95-11CF-960C-0080C7F4EE85"), ct.byref(windows))   # IShellWindows
        held.append(windows)
        browser = None
        if win_class(hwnd) in ("Progman", "WorkerW"):
            where, nothing, h = VARIANT(vt=3), VARIANT(), ct.c_long()              # VT_I4 0: the desktop
            disp = get(windows, 15, (ct.c_void_p, ct.byref(where)), (ct.c_void_p, ct.byref(nothing)),
                       (ct.c_int, 8), (ct.c_void_p, ct.byref(h)), (ct.c_int, 1))
            browser = disp and browser_of(disp)
        else:
            # every tab of a window is listed on its own; the tab in front is the first child
            tab = u32.FindWindowExW(hwnd, None, "ShellTabWindowClass", None)
            n = ct.c_long()
            call(windows, 7, (ct.c_void_p, ct.byref(n)))
            for i in range(n.value):
                disp = get(windows, 8, (VARIANT, VARIANT(vt=3, val=i)))
                b = disp and browser_of(disp)
                if b and window_of(b) in ((tab,) if tab else (hwnd,)):
                    browser = b
                    break
        view = browser and get(browser, 15)                                        # QueryActiveShellView
        folder = view and ask(view, "CDE725B0-CCC9-4519-917E-325D72FAB4CE")        # IFolderView
        if not folder:
            raise OSError("File Explorer didn't say what is selected")
        items = get(folder, 8, (ct.c_uint, 0x80000001),                            # the selection, in view order
                    (ct.c_void_p, guid("B63EA76D-1F85-456F-A19C-48159EFA858B")))   # IShellItemArray
        if not items:
            return []                                                              # nothing selected
        n, out = wt.DWORD(), []
        call(items, 7, (ct.c_void_p, ct.byref(n)))
        for i in range(n.value):
            item, name = get(items, 8, (wt.DWORD, i)), ct.c_void_p()
            # SIGDN_FILESYSPATH; This PC and the like have none
            if item and call(item, 5, (ct.c_uint, 0x80058000), (ct.c_void_p, ct.byref(name))) >= 0 and name.value:
                out.append(np(ct.wstring_at(name.value)))
                ole.CoTaskMemFree(name)
        return out
    finally:
        for obj in reversed(held):
            call(obj, 2)                                                           # Release
        ole.CoUninitialize()


APP_USER_MODEL_ID = "flesheatingbug.harbour"      # what Windows' taskbar knows Harbour by; the installer's shortcuts say it too


def jump_list_entries(folders, removed=(), limit=10):
    """What Harbour's taskbar menu lists for these folders, newest first: (name, path, arguments)."""
    picked = []
    for p in folders:
        # a network drive that is away can keep us waiting for long, so those aren't looked at
        if len(picked) < limit and p not in removed and (is_network_path(p) or os.path.isdir(p)):
            picked.append(p)

    def base(p):
        return shown_path(p) if is_root(p) else os.path.basename(p.rstrip("/"))
    names = [base(p).lower() for p in picked]
    out = []
    for p in picked:
        name = base(p)
        if names.count(name.lower()) > 1 and not is_root(p):       # two folders called the same: say where each is
            up = os.path.dirname(p.rstrip("/"))
            name += f" ({shown_path(up) if is_root(up) else os.path.basename(up)})"
        # forward slashes: a backslash before the closing quote ("C:\") would swallow it
        out.append((name, p, subprocess.list2cmdline(self_command([])[1]) + f' "{p}"'))
    return [(n, p, a.strip()) for n, p, a in out]


def win_update_jump_list(folders, app_id=APP_USER_MODEL_ID):
    """Lists the folders under "Recent" when Harbour's taskbar icon is right-clicked, as File
    Explorer's does (ICustomDestinationList). Returns the folders the user has taken off the list
    there since last time: Windows refuses a list that brings those straight back."""
    import ctypes as ct
    import uuid
    ole = ct.OleDLL("ole32")
    held = []

    class PROPVARIANT(ct.Structure):
        _fields_ = [("vt", ct.c_ushort), ("r", ct.c_ushort * 3), ("text", ct.c_wchar_p), ("more", ct.c_void_p)]

    class PROPERTYKEY(ct.Structure):
        _fields_ = [("fmt", ct.c_ubyte * 16), ("pid", ct.c_uint32)]

    def guid(text):
        return (ct.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)

    def call(obj, index, *args):
        """Method `index` of a COM object; args are (type, value). Raises OSError if it fails."""
        vt = ct.cast(ct.cast(obj, ct.POINTER(ct.c_void_p))[0], ct.POINTER(ct.c_void_p))
        return ct.WINFUNCTYPE(ct.HRESULT, ct.c_void_p, *[a[0] for a in args])(vt[index])(obj, *[a[1] for a in args])

    def get(obj, index, *args):
        """The same for a method whose last argument hands back an object."""
        out = ct.c_void_p()
        call(obj, index, *args, (ct.c_void_p, ct.byref(out)))
        held.append(out)
        return out

    def create(clsid, iid):
        out = ct.c_void_p()
        ole.CoCreateInstance(guid(clsid), None, 1, guid(iid), ct.byref(out))
        held.append(out)
        return out

    TEXT, IID_ARRAY = ct.c_wchar_p, "92CA9DCD-5622-4BBA-A805-5E9F541BD8C9"               # IObjectArray
    IID_LINK = "000214F9-0000-0000-C000-000000000046"                                    # IShellLinkW
    title = PROPERTYKEY(guid("F29F85E0-4FF9-1068-AB91-08002B27B3D9"), 2)                 # PKEY_Title
    system = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    ole.CoInitializeEx(None, 2)
    try:
        jumps = create("77F10CF0-3DB5-4966-B520-B7C54FD35ED6", "6332DEBF-87B5-4670-90C0-5E57B408A49E")
        call(jumps, 3, (TEXT, app_id))                                                   # SetAppID
        slots = ct.c_uint()
        gone = get(jumps, 4, (ct.c_void_p, ct.byref(slots)), (ct.c_void_p, guid(IID_ARRAY)))   # BeginList
        n, removed = ct.c_uint(), []
        call(gone, 3, (ct.c_void_p, ct.byref(n)))
        for i in range(n.value):
            link, buf = get(gone, 4, (ct.c_uint, i), (ct.c_void_p, guid(IID_LINK))), ct.create_unicode_buffer(2048)
            call(link, 10, (ct.c_void_p, buf), (ct.c_int, 2048))                         # GetArguments
            m = re.search(r'"([^"]*)"$', buf.value)
            if m:
                removed.append(m[1])
        entries = jump_list_entries(folders, removed, min(slots.value or 10, 10))
        if entries:
            coll = create("2D3468C1-36A7-43B6-AC24-D3F02FD9607A", "5632B1A4-E38A-400A-928A-D4CD63230295")
            for name, path, args in entries:
                link = create("00021401-0000-0000-C000-000000000046", IID_LINK)
                call(link, 20, (TEXT, self_command([])[0]))                              # SetPath
                call(link, 11, (TEXT, args))                                             # SetArguments
                call(link, 7, (TEXT, shown_path(path)[:259]))                            # the tooltip
                icon = ("imageres.dll", 3) if not is_root(path) else ("shell32.dll", 9 if is_network_path(path) else 8)
                call(link, 17, (TEXT, os.path.join(system, icon[0])), (ct.c_int, icon[1]))
                props = get(link, 0, (ct.c_void_p, guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")))   # IPropertyStore
                value = PROPVARIANT(vt=31, text=name)                                    # VT_LPWSTR
                call(props, 6, (ct.c_void_p, ct.byref(title)), (ct.c_void_p, ct.byref(value)))
                call(props, 7)
                call(coll, 5, (ct.c_void_p, link))
            try:
                call(jumps, 5, (TEXT, "Recent"), (ct.c_void_p, get(coll, 0, (ct.c_void_p, guid(IID_ARRAY)))))
            except OSError as ex:
                # Windows is set not to show recently opened items: then Harbour shows none either
                if ex.winerror != -2147024891:                                           # E_ACCESSDENIED
                    raise
        call(jumps, 8)                                                                   # CommitList
        return removed
    finally:
        for obj in reversed(held):
            if obj.value:
                vt = ct.cast(ct.cast(obj, ct.POINTER(ct.c_void_p))[0], ct.POINTER(ct.c_void_p))
                ct.WINFUNCTYPE(ct.c_ulong, ct.c_void_p)(vt[2])(obj)                      # Release
        ole.CoUninitialize()


def kde_remember_folder(path):
    """Tell Plasma that Harbour opened this folder, as Dolphin does: its panel then lists it under
    "Recent Places" when Harbour's icon is right-clicked. PySide can't send a uint, so gdbus does."""
    tool = shutil.which("gdbus")
    if tool and "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":"):
        QProcess.startDetached(tool, ["call", "--session", "--dest", "org.kde.ActivityManager",
                                      "--object-path", "/ActivityManager/Resources", "--method",
                                      "org.kde.ActivityManager.Resources.RegisterResourceEvent",
                                      APP_ID, "0", path, "0"])


def win_class(hwnd):
    import ctypes
    from ctypes import wintypes
    buf = ctypes.create_unicode_buffer(128)
    ctypes.windll.user32.GetClassNameW(wintypes.HWND(hwnd), buf, 128)
    return buf.value


class WinEHook:
    """Newer Windows 11 builds (26200+) open File Explorer for Win+E without asking the registry
    entry that Harbour redirects, so a Harbour that is ready in the background catches the key
    itself. A low-level keyboard hook on its own thread, so a busy window never delays typing.
    It also catches the merge shortcut on the desktop and in File Explorer windows. Only there:
    the same keys keep their meaning in every other app (Ctrl+Shift+Z is Redo in many)."""

    def __init__(self, on_win_e, on_merge=None):
        import threading
        self.enabled = False
        self.merge_keys = None         # (virtual key, modifiers) from win_hotkey, or None for off
        self.on_merge = on_merge
        self.on_win_e = on_win_e
        self.thread = threading.Thread(target=self._run, name="win-e-hook", daemon=True)
        self.thread.start()

    def _run(self):
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        LRESULT = ctypes.c_ssize_t
        PROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

        class KBD(ctypes.Structure):
            _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]
        u32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        u32.CallNextHookEx.restype = LRESULT
        u32.SetWindowsHookExW.argtypes = [ctypes.c_int, PROC, wintypes.HINSTANCE, wintypes.DWORD]
        u32.SetWindowsHookExW.restype = wintypes.HHOOK
        u32.GetAsyncKeyState.restype = ctypes.c_short
        k32.GetModuleHandleW.restype = wintypes.HMODULE
        u32.GetForegroundWindow.restype = wintypes.HWND
        u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
        u32.GetWindowThreadProcessId.restype = wintypes.DWORD

        class GUITHREADINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD)] + [
                (n, wintypes.HWND) for n in ("active", "focus", "capture", "menuOwner", "moveSize", "caret")
            ] + [("rcCaret", wintypes.RECT)]
        u32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GUITHREADINFO)]
        state = {"win": set(), "swallow": False, "merge": 0}
        VK_E, VK_LWIN, VK_RWIN, VK_MASK = 0x45, 0x5B, 0x5C, 0xE8

        def held(vk):
            return bool(u32.GetAsyncKeyState(vk) & 0x8000)

        def explorer_in_front():
            """The desktop or File Explorer window being used, unless a name is being typed in it."""
            fg = u32.GetForegroundWindow()
            if not fg or win_class(fg) not in ("Progman", "WorkerW", "CabinetWClass"):
                return None
            info = GUITHREADINFO(cbSize=ctypes.sizeof(GUITHREADINFO))
            if u32.GetGUIThreadInfo(u32.GetWindowThreadProcessId(fg, None), ctypes.byref(info)) and info.focus:
                focus = win_class(info.focus).lower()
                if "edit" in focus or "inputsite" in focus:      # renaming, the address bar, searching
                    return None
            return fg

        def merge_key(vk, down):
            """True if this key press belongs to the merge shortcut and nobody else should see it."""
            if state["merge"]:
                if vk != state["merge"]:
                    return False
                if not down:
                    state["merge"] = 0
                return True
            keys = self.merge_keys
            if not (down and keys and vk == keys[0]):
                return False
            mods = {name for name, on in (("ctrl", held(0x11)), ("alt", held(0x12)), ("shift", held(0x10)),
                                          ("win", bool(state["win"]))) if on}
            fg = explorer_in_front() if mods == keys[1] else None
            if not fg:
                return False
            state["merge"] = vk
            # as for Win+E: letting go of Alt or Win must not open a menu, nor Ctrl+Shift switch the keyboard
            u32.keybd_event(VK_MASK, 0, 0, 0)
            u32.keybd_event(VK_MASK, 0, 2, 0)
            self.on_merge(fg)
            return True

        def proc(n, w, l):
            try:
                if n == 0:
                    kb = KBD.from_address(l)
                    down = w in (0x100, 0x104)
                    vk = kb.vkCode
                    if vk in (VK_LWIN, VK_RWIN):
                        (state["win"].add if down else state["win"].discard)(vk)
                    elif vk == VK_E:
                        if down and (state["swallow"] or (self.enabled and state["win"] and not
                                     (held(0x10) or held(0x11) or held(0x12)))):   # no Shift/Ctrl/Alt
                            if not state["swallow"]:
                                state["swallow"] = True
                                # a harmless key in between, so letting go of Win doesn't open Start
                                u32.keybd_event(VK_MASK, 0, 0, 0)
                                u32.keybd_event(VK_MASK, 0, 2, 0)
                                self.on_win_e()
                            return 1
                        if not down and state["swallow"]:
                            state["swallow"] = False
                            return 1
                    if merge_key(vk, down):
                        return 1
            except Exception:
                pass
            return u32.CallNextHookEx(None, n, w, l)
        self._proc = PROC(proc)        # keep a reference, or Windows calls freed memory
        if not u32.SetWindowsHookExW(13, self._proc, k32.GetModuleHandleW(None), 0):   # WH_KEYBOARD_LL
            return
        msg = wintypes.MSG()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u32.TranslateMessage(ctypes.byref(msg))
            u32.DispatchMessageW(ctypes.byref(msg))


def win_bring_to_front(window):
    """Windows won't let a background app take the focus; this asks nicely in the way it allows."""
    if not IS_WIN:
        return
    try:
        import ctypes
        u32 = ctypes.windll.user32
        hwnd = int(window.winId())
        fg = u32.GetForegroundWindow()
        fg_thread = u32.GetWindowThreadProcessId(fg, None)
        me = ctypes.windll.kernel32.GetCurrentThreadId()
        if fg_thread and fg_thread != me:
            u32.AttachThreadInput(fg_thread, me, True)
        u32.ShowWindow(hwnd, 9 if u32.IsIconic(hwnd) else 5)
        u32.BringWindowToTop(hwnd)
        u32.SetForegroundWindow(hwnd)
        if fg_thread and fg_thread != me:
            u32.AttachThreadInput(fg_thread, me, False)
    except Exception:
        pass


def strip_password(url):
    return re.sub(r"(://[^/@:]+):[^/@]*@", r"\1@", url)


# ----------------------------------------------------------------- icons

def _b64_path(s):
    try:
        return base64.urlsafe_b64decode(s.encode()).decode()
    except Exception:
        return ""


def icon_fallbacks(name):
    """Theme icon names to try, best first, for one of our icon names."""
    if name.startswith(("folder", "user-")):
        return [name, "folder"]
    out = [name]
    if name == "application-pdf":
        out += ["application-x-pdf", "x-office-document"]
    elif "-" in name:
        # "application-vnd.ms-publisher" -> the general icon for that kind of file, "x-office-document"
        mt = QMimeDatabase().mimeTypeForName(name.replace("-", "/", 1))
        if mt.isValid():
            out.append(mt.genericIconName())
    return out + ["text-x-generic", "unknown"]


def win_type_icon(ext, px):
    """The icon Windows shows for a file type (".pub"), as a QImage, or None. It goes by the
    extension alone, so it works when the file is gone or its network share doesn't answer.
    Tried in turn: the shell's icon for the type, the type's registered icon, the icon of the app
    that opens it, and Windows' own icon for unknown files."""
    import ctypes
    from ctypes import wintypes as wt
    from PySide6.QtGui import QImage
    # own handles to the DLLs: argtypes set here mustn't leak into other code's ctypes.windll
    shell, shlwapi, user = ctypes.WinDLL("shell32"), ctypes.WinDLL("shlwapi"), ctypes.WinDLL("user32")
    user.DestroyIcon.argtypes = [wt.HICON]

    class SHFILEINFO(ctypes.Structure):
        _fields_ = [("hIcon", wt.HICON), ("iIcon", ctypes.c_int), ("dwAttributes", wt.DWORD),
                    ("szDisplayName", wt.WCHAR * 260), ("szTypeName", wt.WCHAR * 80)]

    def image(handle):
        if not handle:
            return None
        try:
            img = QImage.fromHICON(handle)
        finally:
            user.DestroyIcon(handle)
        return None if img.isNull() else img

    def from_file(path, index):
        h = wt.HICON()
        shell.SHDefExtractIconW.argtypes = [wt.LPCWSTR, ctypes.c_int, wt.UINT, ctypes.POINTER(wt.HICON),
                                            ctypes.POINTER(wt.HICON), wt.UINT]
        if shell.SHDefExtractIconW(path, index, 0, ctypes.byref(h), None, max(16, min(256, px))) != 0:
            return None
        return image(h.value)

    def assoc(what):
        n = wt.DWORD(1024)
        buf = ctypes.create_unicode_buffer(n.value)
        return buf.value if shlwapi.AssocQueryStringW(0, what, ext, None, buf, ctypes.byref(n)) == 0 else ""

    def registered():
        file, _, index = assoc(15).rpartition(",")              # ASSOCSTR_DEFAULTICON: "file,index"
        if not file or not re.fullmatch(r"\s*-?\d+\s*", index):
            return None
        return from_file(os.path.expandvars(file.strip().strip('"')), int(index))

    def by_app():
        exe = assoc(2)                                          # ASSOCSTR_EXECUTABLE
        return from_file(exe, 0) if exe and os.path.basename(exe).lower() != "openwith.exe" else None

    def by_shell(name):
        info = SHFILEINFO()
        shell.SHGetFileInfoW.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.c_void_p, wt.UINT, wt.UINT]
        shell.SHGetFileInfoW.restype = ctypes.c_size_t
        # SHGFI_ICON | SHGFI_USEFILEATTRIBUTES: the file itself isn't looked at
        if not shell.SHGetFileInfoW(name, 0x80, ctypes.byref(info), ctypes.sizeof(info), 0x100 | 0x10):
            return None
        return image(info.hIcon)

    tries = [lambda: by_shell("file.harbour-unknown-type")]
    if ext:
        # the registered icon comes in any size, the shell's only in 32 px
        tries = [registered, lambda: by_shell("file" + ext), by_app] + tries
    for f in tries:
        try:
            img = f()
        except Exception:
            traceback.print_exc()
            continue
        if img is not None and visible_image(img):
            return img
    return None


_VISIBLE = {}
_DRAWN = {}


def visible_pixmap(pm):
    """True if a pixmap has something to see (not null, not fully see-through)."""
    if pm is None or pm.isNull():
        return False
    key = pm.cacheKey()
    if key not in _VISIBLE:
        _VISIBLE[key] = visible_image(pm.toImage())
    return _VISIBLE[key]


def visible_image(img):
    img = img.scaled(16, 16)
    return not img.hasAlphaChannel() or any(
        img.pixelColor(x, y).alpha() > 24 for y in range(16) for x in range(16))


def drawn_file_icon(w, h, ext=""):
    """A plain page with a folded corner (and a red band for PDFs), for when no icon is found.
    Qt asks image providers from its loader thread, where painting on a QPixmap can crash,
    so this paints a QImage (safe on any thread) without text and converts it at the end."""
    from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPixmap
    from PySide6.QtCore import QRectF
    w, h = max(1, int(w)), max(1, int(h))
    key = (w, h, ext.lower() == "pdf")
    if key in _DRAWN:
        return QPixmap.fromImage(_DRAWN[key])
    pm = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pw, ph = h * 0.74, h * 0.92
    x0, y0 = (w - pw) / 2, (h - ph) / 2
    fold = pw * 0.3
    page = QPainterPath()
    page.moveTo(x0, y0)
    page.lineTo(x0 + pw - fold, y0)
    page.lineTo(x0 + pw, y0 + fold)
    page.lineTo(x0 + pw, y0 + ph)
    page.lineTo(x0, y0 + ph)
    page.closeSubpath()
    p.setPen(QColor(0, 0, 0, 70))
    p.setBrush(QColor("#f4f5f7"))
    p.drawPath(page)
    corner = QPainterPath()
    corner.moveTo(x0 + pw - fold, y0)
    corner.lineTo(x0 + pw - fold, y0 + fold)
    corner.lineTo(x0 + pw, y0 + fold)
    corner.closeSubpath()
    p.setBrush(QColor("#c9ccd3"))
    p.drawPath(corner)
    if ext.lower() == "pdf":
        band = QRectF(x0 - pw * 0.08, y0 + ph * 0.55, pw * 0.86, ph * 0.28)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#d93a2f"))
        p.drawRoundedRect(band, ph * 0.04, ph * 0.04)
        p.setBrush(QColor(255, 255, 255, 220))       # three white "text" lines on the band, no fonts needed
        lh = max(1.0, band.height() * 0.14)
        for i, frac in enumerate((0.7, 0.5, 0.6)):
            p.drawRect(QRectF(band.x() + band.width() * 0.14, band.y() + band.height() * (0.22 + i * 0.25),
                              band.width() * frac, lh))
    p.end()
    _DRAWN[key] = pm
    return QPixmap.fromImage(pm)


class IconProvider(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Pixmap)

    _win_cache = {}

    _com = threading.local()

    _win_types = {}             # (extension, size) -> QImage found by win_type_icon

    def _win_icon(self, name):
        from PySide6.QtWidgets import QFileIconProvider
        if not getattr(self._com, "ready", False):
            # Qt asks for icons on its loader thread; without COM there, types whose icon comes from
            # an app's icon handler (Acrobat's PDFs, for one) come back empty
            self._com.ready = True
            try:
                import ctypes
                ctypes.windll.ole32.CoInitializeEx(None, 0x2)     # COINIT_APARTMENTTHREADED
            except Exception:
                pass
        prov = QFileIconProvider()
        if name.startswith("path:"):
            try:
                path = base64.urlsafe_b64decode(name[5:].encode()).decode()
            except Exception:
                path = ""
            ext = os.path.splitext(path)[1].lower()
            key = path if ext in (".exe", ".lnk", ".ico", ".url", ".msi", ".appref-ms", ".cpl", ".scr", "") else ext
            icon = self._win_cache.get(key)
            if icon is None or not visible_pixmap(icon.pixmap(32, 32)):
                # Qt's icon stays tied to the file it was made for. When that file has been deleted or
                # its share is away it draws nothing, so the next file of the type makes a new one
                icon = self._win_cache[key] = prov.icon(QFileInfo(path))
            return icon
        t = QFileIconProvider.IconType
        kind = (t.Drive if name.startswith("drive") else t.Network if name.startswith(("network", "folder-remote"))
                else t.Trash if name.startswith("user-trash") else t.Computer if name == "computer"
                else t.Folder if name.startswith(("folder", "user-", "inode")) else t.File)
        return prov.icon(kind)

    def _win_type_pixmap(self, ext, w, h):
        from PySide6.QtGui import QPixmap
        key = (ext, w, h)
        if key not in self._win_types:
            img = win_type_icon(ext, min(w, h))
            if img is None:
                return None
            self._win_types[key] = img.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation)
        return QPixmap.fromImage(self._win_types[key])

    def requestPixmap(self, id_, size, requestedSize):
        try:
            return self._request(id_, size, requestedSize)
        except Exception:
            traceback.print_exc()
            from PySide6.QtGui import QPixmap
            return QPixmap()

    def _request(self, id_, size, requestedSize):
        name = id_.split("?")[0]
        w = requestedSize.width() if requestedSize.width() > 0 else 64
        h = requestedSize.height() if requestedSize.height() > 0 else w
        if IS_WIN:
            t = time.perf_counter()
            pm = self._win_icon(name).pixmap(w, h)
            ICON_STATS[0] += time.perf_counter() - t
            ICON_STATS[1] += 1
            if not name.startswith(("drive", "network", "folder", "user-", "inode", "computer")) and not visible_pixmap(pm):
                # nothing for the file itself: the default icon of its type, or a drawn page as a last resort
                ext = os.path.splitext(_b64_path(name[5:]) if name.startswith("path:") else "")[1].lower()
                pm = self._win_type_pixmap(ext, w, h) or drawn_file_icon(w, h, ext[1:])
            try:
                size.setWidth(pm.width())
                size.setHeight(pm.height())
            except Exception:
                pass
            return pm
        pm = None
        for cand in icon_fallbacks(name):
            icon = QIcon.fromTheme(cand)
            if icon.isNull():
                continue
            pm = icon.pixmap(w, h)
            if visible_pixmap(pm):     # an icon theme can list an icon whose file draws nothing
                break
            pm = None
        if pm is None:
            pm = drawn_file_icon(w, h, "pdf" if name == "application-pdf" else "")
        try:
            size.setWidth(pm.width())
            size.setHeight(pm.height())
        except Exception:
            pass
        return pm


# ----------------------------------------------------------------- merge / convert to PDF
PDF_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff", ".jfif")
PDF_TEXT_EXTS = (".txt", ".md", ".markdown", ".log", ".csv")
PDF_OFFICE_EXTS = (".doc", ".docx", ".odt", ".rtf", ".xls", ".xlsx", ".ods", ".ppt", ".pptx", ".odp", ".wpd", ".pages")
_OFFICE_APP = {".doc": "word", ".docx": "word", ".odt": "word", ".rtf": "word", ".wpd": "word",
               ".xls": "excel", ".xlsx": "excel", ".ods": "excel", ".ppt": "powerpoint", ".pptx": "powerpoint",
               ".odp": "powerpoint"}


def libreoffice_tool():
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    if IS_WIN:
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            p = os.path.join(base, "LibreOffice", "program", "soffice.exe")
            if os.path.isfile(p):
                return p
    return ""


_MS_OFFICE = {}


def ms_office_apps():
    """Which Microsoft Office apps are installed (Windows), from their COM registrations."""
    if not IS_WIN:
        return set()
    if "apps" not in _MS_OFFICE:
        found = set()
        try:
            import winreg
            for app, progid in (("word", "Word.Application"), ("excel", "Excel.Application"),
                                ("powerpoint", "PowerPoint.Application")):
                try:
                    winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid + r"\CLSID"))
                    found.add(app)
                except OSError:
                    pass
        except Exception:
            pass
        _MS_OFFICE["apps"] = found
    return _MS_OFFICE["apps"]


def pdf_kind(path):
    """How a file can go into a PDF: 'pdf', 'image', 'text', 'office', or '' if it can't."""
    if os.path.isdir(path):
        return ""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return "pdf"
    if ext in PDF_IMAGE_EXTS:
        return "image"
    if ext in PDF_TEXT_EXTS:
        return "text"
    if ext in PDF_OFFICE_EXTS and (libreoffice_tool() or _OFFICE_APP.get(ext) in ms_office_apps()):
        return "office"
    return ""


def _pdf_writer(path, w_pt, h_pt):
    from PySide6.QtGui import QPageSize, QPageLayout, QPdfWriter
    from PySide6.QtCore import QMarginsF, QSizeF
    wr = QPdfWriter(path)
    wr.setResolution(300)
    wr.setPageSize(QPageSize(QSizeF(w_pt, h_pt), QPageSize.Unit.Point, "", QPageSize.SizeMatchPolicy.ExactMatch))
    wr.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Point)
    wr.setCreator("Harbour")
    return wr


_SCAN_SIZES = ((297, 420), (210, 297))         # mm: A3, A4


def picture_page_size(w, h, dpi=None):
    """The page (width, height in points) for a w x h pixel picture: the picture's own size, from
    its DPI (x, y). Without one, the exact pixels of an A3 or A4 scan give that size, and anything
    else counts as 72 DPI, as image editors show it."""
    if not dpi:
        def is_scan(size, d):
            sides = sorted((w / d * 25.4, h / d * 25.4))
            return all(abs(got - want) <= want * 0.015 for got, want in zip(sides, size))
        d = next((d for size in _SCAN_SIZES for d in (150, 200, 240, 300, 400, 600) if is_scan(size, d)), 72)
        dpi = d, d
    w_pt, h_pt = w / dpi[0] * 72, h / dpi[1] * 72
    s = min(1.0, 14400 / max(w_pt, h_pt))          # the largest page PDF apps take
    return max(3.0, w_pt * s), max(3.0, h_pt * s)


def _exif_dpi(tiff):
    """The DPI (x, y) in a picture's EXIF data, or None."""
    import struct
    try:
        e = {b"II": "<", b"MM": ">"}[tiff[:2]]
        at = struct.unpack_from(e + "I", tiff, 4)[0]
        res, unit = {}, 2
        for i in range(struct.unpack_from(e + "H", tiff, at)[0]):
            pos = at + 2 + i * 12
            tag, _kind, _count, off = struct.unpack_from(e + "HHII", tiff, pos)
            if tag in (0x011a, 0x011b):            # XResolution, YResolution
                num, den = struct.unpack_from(e + "II", tiff, off)
                res[tag] = num / den if den else 0
            elif tag == 0x0128:                    # ResolutionUnit: 2 = inch, 3 = cm
                unit = struct.unpack_from(e + "H", tiff, pos + 8)[0]
        k = {2: 1, 3: 2.54}.get(unit, 0)
        dpi = res.get(0x011a, 0) * k, res.get(0x011b, 0) * k
        return dpi if min(dpi) > 0 else None
    except (KeyError, struct.error):
        return None


def stored_dpi(path):
    """The DPI (x, y) stored in a JPEG, PNG or WebP file, or None. Qt gives its own default when a
    file has none, and doesn't read the DPI in EXIF data."""
    import struct
    own = exif = None
    try:
        with open(path, "rb") as f:
            head = f.read(12)
            if head[:2] == b"\xff\xd8":                                # JPEG
                f.seek(2)
                while True:
                    mark = f.read(4)
                    if len(mark) < 4 or mark[0] != 0xff or mark[1] in (0xda, 0xd9):
                        break
                    data = f.read(max(0, struct.unpack(">H", mark[2:])[0] - 2))
                    if mark[1] == 0xe0 and data[:5] == b"JFIF\0":
                        unit, x, y = struct.unpack_from(">BHH", data, 7)
                        k = {1: 1, 2: 2.54}.get(unit, 0)
                        own = (x * k, y * k) if min(x, y) * k > 0 else None
                    elif mark[1] == 0xe1 and data[:6] == b"Exif\0\0":
                        exif = _exif_dpi(data[6:])
            elif head[:8] == b"\x89PNG\r\n\x1a\n" or head[:4] + head[8:] == b"RIFFWEBP":
                png = head[:1] == b"\x89"
                f.seek(8 if png else 12)
                while True:
                    chunk = f.read(8)
                    if len(chunk) < 8:
                        break
                    size, name = (struct.unpack(">I4s", chunk) if png else struct.unpack("<4sI", chunk)[::-1])
                    if name == b"IDAT":
                        break
                    if name == b"pHYs":
                        x, y, unit = struct.unpack(">IIB", f.read(9))
                        own = (x * 0.0254, y * 0.0254) if unit == 1 and min(x, y) > 0 else None
                        f.seek(size - 9 + 4, 1)
                    elif name == b"EXIF":
                        data = f.read(min(size, 1 << 20))
                        exif = _exif_dpi(data[6:] if data[:6] == b"Exif\0\0" else data)
                        break
                    else:
                        f.seek(size + 4 if png else size + size % 2, 1)
    except (OSError, struct.error):
        pass
    if own and exif and min(own) < 100 <= min(exif):
        return exif                                # the first is a filler value
    return own or exif


def image_to_pdf(src, out):
    """One image as one page of the same size and shape (see picture_page_size)."""
    from PySide6.QtGui import QImageReader, QPainter
    from PySide6.QtCore import QRectF
    if 0 < QImageReader.allocationLimit() < 2048:
        QImageReader.setAllocationLimit(2048)      # MB; an A3 scan at 600 DPI is over Qt's usual 256
    rd = QImageReader(src)
    rd.setAutoTransform(True)                      # phone photos: honour the EXIF rotation
    kind = rd.format().data()                      # empty once the picture is read
    img = rd.read()
    if img.isNull():
        raise RuntimeError("couldn't read the picture")
    dpi = stored_dpi(src)
    if not dpi and kind not in (b"jpeg", b"jpg", b"png", b"webp"):
        dpi = img.dotsPerMeterX() * 0.0254, img.dotsPerMeterY() * 0.0254
    w_pt, h_pt = picture_page_size(img.width(), img.height(), dpi)
    wr = _pdf_writer(out, w_pt, h_pt)
    p = QPainter(wr)
    try:
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, wr.width(), wr.height()), img)
    finally:
        p.end()


def text_to_pdf(src, out):
    from PySide6.QtGui import QTextDocument, QFont, QPageLayout, QPageSize
    from PySide6.QtCore import QMarginsF
    raw = open(src, "rb").read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    doc = QTextDocument()
    if src.lower().endswith((".md", ".markdown")):
        if IS_WIN:
            doc.setDefaultFont(QFont("Arial", 11))  # Segoe UI may only be drawn as shapes (text not selectable)
        doc.setMarkdown(text)
    else:
        f = QFont("Consolas" if IS_WIN else "monospace")
        f.setStyleHint(QFont.StyleHint.Monospace)
        f.setPointSize(10)
        doc.setDefaultFont(f)
        doc.setPlainText(text)
    wr = _pdf_writer(out, 595.0, 842.0)
    wr.setPageMargins(QMarginsF(48, 48, 48, 48), QPageLayout.Unit.Point)
    doc.print_(wr) if hasattr(doc, "print_") else doc.print(wr)


_PS_OFFICE = r"""
$ErrorActionPreference = 'Stop'
$src = $args[0]; $out = $args[1]; $app = $args[2]
if ($app -eq 'word') {
  $o = New-Object -ComObject Word.Application; $o.Visible = $false; $o.DisplayAlerts = 0
  try { $d = $o.Documents.Open($src, $false, $true); $d.ExportAsFixedFormat($out, 17); $d.Close($false) } finally { $o.Quit() }
} elseif ($app -eq 'excel') {
  $o = New-Object -ComObject Excel.Application; $o.Visible = $false; $o.DisplayAlerts = $false
  try { $d = $o.Workbooks.Open($src, 0, $true); $d.ExportAsFixedFormat(0, $out); $d.Close($false) } finally { $o.Quit() }
} else {
  $o = New-Object -ComObject PowerPoint.Application
  try { $d = $o.Presentations.Open($src, -1, 0, 0); $d.SaveAs($out, 32); $d.Close() } finally { $o.Quit() }
}
"""


def office_to_pdf(src, out_dir, procs):
    """A document through LibreOffice (headless), or Microsoft Office on Windows. Returns the PDF path."""
    ext = os.path.splitext(src)[1].lower()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    lo = libreoffice_tool()
    if IS_WIN and _OFFICE_APP.get(ext) in ms_office_apps():
        out = os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + ".pdf")
        cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
               "& {" + _PS_OFFICE + "}", os.path.abspath(src), out, _OFFICE_APP[ext]]
    elif lo:
        out = os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + ".pdf")
        # its own profile, so it works even while LibreOffice is open on the desktop
        prof = QUrl.fromLocalFile(os.path.join(out_dir, "lo-profile")).toString()
        cmd = [lo, "-env:UserInstallation=" + prof, "--headless", "--norestore", "--convert-to", "pdf",
               "--outdir", out_dir, os.path.abspath(src)]
    else:
        raise RuntimeError("install LibreOffice to turn documents into PDF")
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         creationflags=flags)
    procs.append(p)
    try:
        msg = p.communicate(timeout=300)[0].decode(errors="replace").strip()
    except subprocess.TimeoutExpired:
        p.kill()
        raise RuntimeError("timed out converting the document")
    finally:
        procs.remove(p)
    if not os.path.isfile(out):
        raise RuntimeError((msg.splitlines() or ["couldn't convert the document"])[-1][:200])
    return out


def merge_to_pdf(paths, dest, step, stop, procs):
    """Make one PDF at `dest` from PDFs, pictures, text and office documents, in the given order.
    step(i, name) is called before each file; stop() returning True cancels. Returns (pages, skipped)."""
    import logging
    from pypdf import PdfReader, PdfWriter
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    tmp = tempfile.mkdtemp(prefix="harbour-pdf-")
    writer, skipped = PdfWriter(), []
    try:
        for i, src in enumerate(paths):
            if stop():
                raise Cancelled()
            step(i, os.path.basename(src))
            kind = pdf_kind(src)
            try:
                if kind == "pdf":
                    part = src
                elif kind == "image":
                    part = os.path.join(tmp, f"{i}.pdf")
                    image_to_pdf(src, part)
                elif kind == "text":
                    part = os.path.join(tmp, f"{i}.pdf")
                    text_to_pdf(src, part)
                elif kind == "office":
                    d = os.path.join(tmp, str(i))
                    os.makedirs(d)
                    part = office_to_pdf(src, d, procs)
                else:
                    skipped.append(os.path.basename(src))
                    continue
                if stop():
                    raise Cancelled()
                rd = PdfReader(part)
                if rd.is_encrypted:
                    try:
                        rd.decrypt("")
                    except Exception:
                        raise RuntimeError("it's password protected")
                writer.append(rd)
            except Cancelled:
                raise
            except Exception as ex:
                raise RuntimeError(f"{os.path.basename(src)}: {getattr(ex, 'strerror', None) or ex}")
        if not writer.pages:
            raise RuntimeError("nothing could be put in a PDF")
        part = dest + ".harbour-part"
        with open(part, "wb") as f:
            writer.write(f)
        os.replace(part, dest)
        return len(writer.pages), skipped
    except BaseException:
        for p in (dest + ".harbour-part",):
            try:
                os.remove(p)
            except OSError:
                pass
        raise
    finally:
        writer.close()
        shutil.rmtree(tmp, ignore_errors=True)


def merged_pdf_target(paths):
    paths = [os.path.abspath(p) for p in paths]
    parent = os.path.dirname(paths[0])
    stem = os.path.splitext(os.path.basename(paths[0]))[0]
    name = stem if len(paths) == 1 else stem + " (merged)"
    cand, i = os.path.join(parent, name + ".pdf"), 1
    while os.path.lexists(cand):
        cand = os.path.join(parent, f"{name} ({i}).pdf")
        i += 1
    return cand


_THUMB_POOL = None


def thumb_pool():
    global _THUMB_POOL
    if _THUMB_POOL is None:
        from concurrent.futures import ThreadPoolExecutor
        _THUMB_POOL = ThreadPoolExecutor(max_workers=max(2, min(4, os.cpu_count() or 2)),
                                         thread_name_prefix="harbour-thumb")
    return _THUMB_POOL


def _clear_image():
    """A 1x1 clear picture: tells the views to show the file icon instead (unreadable file),
    without Qt logging "Failed to get image" for every row."""
    from PySide6.QtGui import QImage
    img = QImage(1, 1, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    return img


class _ThumbResponse(QQuickImageResponse):
    """One thumbnail being made on the thumbnail threads. Qt deletes it after `finished`."""
    def __init__(self, make):
        super().__init__()
        from PySide6.QtGui import QImage
        self._img = QImage()
        self._make = make

    def run(self):
        try:
            img = self._make()
        except Exception:
            traceback.print_exc()
            img = None
        self._img = img if img is not None and not img.isNull() else _clear_image()
        try:
            self.finished.emit()
        except RuntimeError:              # already gone (the view was closed)
            pass

    def textureFactory(self):
        return QQuickTextureFactory.textureFactoryForImage(self._img)


class ThumbProvider(QQuickAsyncImageProvider):
    """Thumbnails made on a few threads at once, kept on disk (image://pdfthumb/<base64 path>?v=...
    and image://imgthumb/...). `make(path, version, w, h)` returns a QImage."""
    def __init__(self, make):
        super().__init__()
        self._make = make

    def requestImageResponse(self, id_, requestedSize):
        w, h = requestedSize.width(), requestedSize.height()
        name, _, version = id_.partition("?v=")

        def job():
            path = base64.urlsafe_b64decode(name.encode()).decode()
            return self._make(path, version, w if w > 0 else 256, h if h > 0 else 0)
        r = _ThumbResponse(job)
        thumb_pool().submit(r.run)
        return r


def pdf_thumb(path, version, w, h):
    return cached_pdf_thumb(path, version, w)


RASTER_THUMBS = {"jpg", "jpeg", "png", "webp", "tif", "tiff", "bmp", "heic", "heif", "avif", "jxl"}


def thumb_url(path, size, mtime_ns):
    """What a view loads for an image: big photos go through the disk-cached thumbnails,
    small pictures, SVGs and animations are loaded as they are."""
    if os.path.splitext(path)[1][1:].lower() in RASTER_THUMBS and size > (96 << 10):
        return "image://imgthumb/" + base64.urlsafe_b64encode(path.encode()).decode() + "?v=" + str(mtime_ns)
    return QUrl.fromLocalFile(path).toString() + "?v=" + str(mtime_ns)


def image_thumb(path, version, w, h):
    """A photo scaled to cover w x h. Grid-sized ones are kept on disk (in buckets of 128/256/512
    pixels), so a folder of photos opens at once the next time too, as in Explorer and Dolphin."""
    from PySide6.QtGui import QImage
    import hashlib
    edge = max(w, h, 1)
    bucket = next((b_ for b_ in (128, 256, 512) if b_ >= edge), 0)
    f = None
    if bucket:
        key = hashlib.sha1(f"img2|{path}|{version}|{bucket}".encode("utf-8", "surrogatepass")).hexdigest()
        f = THUMB_DIR / key[:2] / (key + ".png")
        if f.exists():
            img = QImage(str(f))
            if not img.isNull():
                return img
        scale = bucket / edge
        w, h = int(w * scale), int(h * scale)
    rd = QImageReader(path)
    rd.setAutoTransform(True)                     # phone photos: honour the EXIF rotation
    sz = rd.size()                                # as stored, so before any turn
    if rd.transformation() & QImageIOHandler.Transformation.TransformationRotate90:
        w, h = h, w
    if sz.isValid() and (sz.width() > max(w, 1) or sz.height() > max(h, 1)):
        want = sz.scaled(max(w, 1), max(h, 1), Qt.AspectRatioMode.KeepAspectRatioByExpanding)
        if want.width() < sz.width():
            rd.setScaledSize(want)            # JPEGs decode straight at the smaller size
    img = rd.read()
    if img.isNull():
        return None
    if f is not None:
        tmp = f"{f}.{os.getpid()}-{threading.get_ident()}.tmp.png"
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            img.save(tmp, "PNG", 1)            # light compression: saved fast, read back fast
            os.replace(tmp, f)
        except OSError:
            pass
    return img


def _pdftoppm_first_page(path, width):
    from PySide6.QtGui import QImage
    if not shutil.which("pdftoppm"):
        return QImage()
    d = tempfile.mkdtemp(prefix="harbour-thumb-")
    try:
        subprocess.run(["pdftoppm", "-png", "-f", "1", "-l", "1", "-singlefile", "-scale-to-x", str(int(width)),
                        "-scale-to-y", "-1", path, os.path.join(d, "p")], capture_output=True, timeout=20,
                       stdin=subprocess.DEVNULL)
        return QImage(os.path.join(d, "p.png"))
    except Exception:
        return QImage()
    finally:
        shutil.rmtree(d, ignore_errors=True)


_PDF_LOCK = threading.Lock()
THUMB_DIR = (Path(os.environ.get("LOCALAPPDATA", HOME)) / "Harbour" / "thumbs" if IS_WIN
             else Path(os.environ.get("XDG_CACHE_HOME", os.path.join(HOME, ".cache"))) / APP_ID / "thumbs")


class _PdfWorkers:
    """PDF thumbnails are drawn in helper processes (harbour --pdf-thumbs). QtPdf keeps Python's
    lock while it renders, so drawing them in this process froze the window ~0.25 s per PDF;
    in helpers the window stays smooth and a few PDFs render at once."""
    def __init__(self):
        self.idle = []
        self.lock = threading.Lock()
        self.slots = threading.Semaphore(max(1, min(3, (os.cpu_count() or 2) - 1)))
        self.failures = 0
        self.used = 0                     # thumbnails a helper made (for the self-test)
        self.reaper = None

    def _spawn(self):
        prog, args = self_command(["--pdf-thumbs"])
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        return subprocess.Popen([prog] + args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env=env, cwd=APP_DIR,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def render(self, path, width, out):
        """Render page 1 to the PNG `out`: True when done (a 1x1 clear picture if the PDF can't be
        read), None when no helper could do it (the caller then renders here)."""
        if self.failures >= 3:
            return None
        with self.slots:
            with self.lock:
                proc = self.idle.pop() if self.idle else None
            try:
                if proc is None or proc.poll() is not None:
                    proc = self._spawn()
                kill = threading.Timer(30, proc.kill)    # a PDF that hangs the renderer
                kill.start()
                try:
                    proc.stdin.write((json.dumps({"path": path, "w": int(width), "out": out}) + "\n").encode())
                    proc.stdin.flush()
                    reply = proc.stdout.readline()
                finally:
                    kill.cancel()
            except Exception:
                reply = b""
            if reply.strip() != b"1" or not os.path.exists(out):
                try:
                    proc.kill()
                except Exception:
                    pass
                self.failures += 1
                return None
            self.failures = 0
            self.used += 1
            with self.lock:
                self.idle.append(proc)
                if self.reaper is not None:
                    self.reaper.cancel()
                self.reaper = threading.Timer(60, self._close_idle)     # don't keep them when not needed
                self.reaper.daemon = True
                self.reaper.start()
            return True

    def _close_idle(self):
        with self.lock:
            procs, self.idle = self.idle, []
        for proc in procs:
            try:
                proc.stdin.close()                 # the helper ends when its input does
            except Exception:
                pass


PDF_WORKERS = _PdfWorkers()


def pdf_thumb_worker():
    """harbour --pdf-thumbs: one JSON request per line on stdin, "1" or "0" per line on stdout."""
    from PySide6.QtGui import QImage
    inp, out = os.fdopen(0, "rb"), os.fdopen(1, "wb")
    for line in inp:
        try:
            req = json.loads(line)
            img = _pdf_first_page(req["path"], req["w"])
            if img.isNull():                       # remember that it can't be read
                img = QImage(1, 1, QImage.Format.Format_ARGB32)
                img.fill(0)
            ok = img.save(req["out"], "PNG")
        except Exception:
            ok = False
        out.write(b"1\n" if ok else b"0\n")
        out.flush()


def cached_pdf_thumb(path, version, width):
    """pdf_first_page, kept on disk: a folder of PDFs (above all on a network share, where every
    PDF has to be read over the wire) only has to be rendered once, until a file changes."""
    from PySide6.QtGui import QImage
    import hashlib
    key = hashlib.sha1(f"{path}|{version}|{int(width)}".encode("utf-8", "surrogatepass")).hexdigest()
    f = THUMB_DIR / key[:2] / (key + ".png")
    if f.exists():
        img = QImage(str(f))
        if not img.isNull():
            return img
    tmp = f"{f}.{os.getpid()}-{threading.get_ident()}.tmp.png"
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        if PDF_WORKERS.render(path, width, tmp):
            os.replace(tmp, f)
            img = QImage(str(f))
            if not img.isNull():
                return img
    except OSError:
        pass
    img = pdf_first_page(path, width)
    try:
        if img.isNull():
            blank = QImage(1, 1, QImage.Format.Format_ARGB32)
            blank.fill(0)
            blank.save(tmp, "PNG")
        else:
            img.save(tmp, "PNG")
        os.replace(tmp, f)
    except OSError:
        pass
    return img


def pdf_first_page(path, width):
    """Render page 1 of a PDF on white, `width` pixels wide (QtPdf). One at a time: PDFium,
    which QtPdf uses, isn't made to be used from two threads at once."""
    with _PDF_LOCK:
        return _pdf_first_page(path, width)


def _pdf_first_page(path, width):
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtCore import QSize
    try:
        from PySide6.QtPdf import QPdfDocument
    except ImportError:                            # Arch's pyside6 has QtPdf only with qt6-webengine
        return _pdftoppm_first_page(path, width)
    doc = QPdfDocument()
    try:
        doc.load(path)
        if doc.status() != QPdfDocument.Status.Ready or doc.pageCount() < 1:
            return QImage()
        pt = doc.pagePointSize(0)
        if pt.width() <= 0:
            return QImage()
        w = max(16, int(width))
        h = max(16, int(w * pt.height() / pt.width()))
        page = doc.render(0, QSize(w, h))
        if page.isNull():
            return QImage()
        out = QImage(page.size(), QImage.Format.Format_RGB32)
        out.fill(0xFFFFFF)                         # PDFs render with a see-through background
        p = QPainter(out)
        p.drawImage(0, 0, page)
        p.end()
        return out
    finally:
        doc.close()


# ----------------------------------------------------------------- model

ROLES = ["name", "path", "url", "isDir", "size", "sizeText", "modified", "modifiedText", "relTime",
         "iconName", "isImage", "isVideo", "mime", "mimeComment", "selected", "starred",
         "tagColors", "origPath", "hidden", "isArchive", "thumb", "isCut", "foundIn", "isPdf", "onNetwork"]
ROLE_BASE = int(Qt.ItemDataRole.UserRole) + 1


def kio_fuse_url(path):
    """smb://host/share/… for a path inside a kio-fuse mount (/run/user/1000/kio-fuse-XXXX/smb/host/share/…)."""
    from urllib.parse import quote
    m = re.match(r"^/run/user/\d+/kio-fuse-[^/]+/([a-z0-9+.-]+)/([^/]+)(/.*)?$", path or "")
    if not m:
        return ""
    return f"{m.group(1)}://{m.group(2)}{quote(m.group(3) or '/')}"


_NET_CACHE = {"at": 0.0, "mounts": [], "dirs": {}}


def is_network_path(path):
    """True for a file on a network share (mapped drive, \\\\server\\share, SMB/NFS/kio-fuse mount).
    Cached per folder for a while, since it's asked for every file listed."""
    folder = os.path.dirname(path) or path
    now = time.time()
    if now - _NET_CACHE["at"] > 30:
        _NET_CACHE.update(at=now, dirs={}, mounts=[])
        if not IS_WIN:
            try:
                with open("/proc/self/mounts", encoding="utf-8", errors="replace") as f:
                    for ln in f:
                        m = ln.split()
                        if len(m) >= 3:
                            mp = m[1].replace("\\040", " ").replace("\\011", "\t").replace("\\134", "\\")
                            _NET_CACHE["mounts"].append((mp.rstrip("/") or "/", m[2]))
            except OSError:
                pass
            _NET_CACHE["mounts"].sort(key=lambda t: len(t[0]), reverse=True)
    if folder in _NET_CACHE["dirs"]:
        return _NET_CACHE["dirs"][folder]
    net = False
    if IS_WIN:
        if path.startswith(("//", "\\\\")):
            net = True
        elif re.match(r"^[A-Za-z]:", path):
            try:
                import ctypes
                net = ctypes.windll.kernel32.GetDriveTypeW(path[0] + ":\\") == 4      # DRIVE_REMOTE
            except Exception:
                net = False
    else:
        if "/kio-fuse-" in path or "/gvfs/" in path:
            net = True
        else:
            for mp, fs in _NET_CACHE["mounts"]:
                if folder == mp or folder.startswith(mp.rstrip("/") + "/"):
                    net = fs in NETWORK_FS or fs in CLOUD_FS or fs in ("fuse.kio-fuse", "fuse.gvfsd-fuse")
                    break
    _NET_CACHE["dirs"][folder] = net
    return net


JOB_ROLES = ["jobId", "kind", "heading", "subtitle", "file", "progress", "detail", "paused", "cancelling",
             "canPause", "quick", "waiting", "verbText", "what", "fromName", "toName", "graph", "speed",
             "speedText", "timeLeft", "itemsLeft"]


class _DragWatch(QObject):
    """Notes when a drag leaves the window altogether (QML's drop areas only see the inside)."""
    def __init__(self, backend):
        super().__init__(backend)
        self.b = backend

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        t = ev.type()
        if t == QEvent.Type.DragLeave:
            self.b._drag_outside = True
        elif t in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            self.b._drag_outside = False
        return False


class _JobViewReceiver(QObject):
    """Takes KDE's Stop / Pause / Resume buttons (on the progress notification) back to the job."""
    def __init__(self, backend, job_id):
        super().__init__(backend)
        self.b, self.jid = backend, job_id

    @Slot()
    def cancel(self):
        self.b.cancelJob(self.jid)

    @Slot()
    def suspend(self):
        self.b.pauseJob(self.jid)

    @Slot()
    def resume(self):
        self.b.resumeJob(self.jid)


class SystemProgress(QObject):
    """Shows running transfers where the system shows them, alongside Harbour's own window:
    KDE: a progress notification per job (org.kde.JobViewServerV2, like Dolphin's), with Stop
    and Pause; the panel's Harbour icon shows the progress too.
    Windows: the progress bar on Harbour's taskbar button (ITaskbarList3)."""
    SERVICE, PATH = "org.kde.JobViewServer", "/JobViewServer"

    def __init__(self, backend):
        super().__init__(backend)
        self.b = backend
        self.views = {}              # job id -> {"path", "iface", "rec", "at"}
        self.kde = not IS_WIN and bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS")) \
            and ("--selftest" not in sys.argv or os.environ.get("HARBOUR_JOBVIEW_TEST") == "1")
        self.tb = None
        self.tb_state = -1

    # ---- KDE
    def _bus(self):
        from PySide6.QtDBus import QDBusConnection
        return QDBusConnection.sessionBus()

    def start(self, job, row):
        if not self.kde or row["quick"] or job.get("kio_pid") is not None:
            return
        try:
            from PySide6.QtDBus import QDBusInterface, QDBusMessage
            from PySide6.QtCore import SLOT
            bus = self._bus()
            if not bus.isConnected():
                self.kde = False
                return
            srv = QDBusInterface(self.SERVICE, self.PATH, "org.kde.JobViewServerV2", bus)
            if not srv.isValid():
                self.kde = False         # not on Plasma: don't keep asking
                return
            caps = 1 | (2 if row["canPause"] else 0)          # Killable | Suspendable
            reply = srv.call("requestView", "harbour", caps, {})
            if reply.type() != QDBusMessage.MessageType.ReplyMessage or not reply.arguments():
                return
            a = reply.arguments()[0]
            path = a.path() if hasattr(a, "path") else str(a)
            rec = _JobViewReceiver(self.b, job["id"])
            for sig, slot in (("cancelRequested", "cancel()"), ("suspendRequested", "suspend()"),
                              ("resumeRequested", "resume()")):
                bus.connect(self.SERVICE, path, "org.kde.JobViewV3", sig, rec, SLOT(slot))
            self.views[job["id"]] = {"path": path, "rec": rec, "at": 0.0, "last": None,
                                     "iface": QDBusInterface(self.SERVICE, path, "org.kde.JobViewV3", bus)}
        except Exception as ex:
            print("harbour: KDE progress:", ex, file=sys.stderr)

    def _hints(self, job, row):
        h = {"title": row["heading"], "suspended": bool(row["paused"])}
        if row["fromName"]:
            h.update(descriptionLabel1="Source", descriptionValue1=row["fromName"])
        if row["toName"]:
            h.update(descriptionLabel2="Destination", descriptionValue2=row["toName"])
        if row["progress"] > 0:
            h["percent"] = int(row["progress"] * 100)
        if job["total"] > 0:
            h.update(totalBytes=int(job["total"]), processedBytes=int(job["done"]))
        if job.get("files_total"):
            prog = job.get("prog")
            h.update(totalFiles=int(job["files_total"]), processedFiles=max(0, (prog.files - 1) if prog else 0))
        if row["speed"] > 0 and not row["paused"]:
            h["speed"] = int(row["speed"])
        if row["file"]:
            h["infoMessage"] = row["file"]
        return h

    def update(self, job, row):
        v = self.views.get(job["id"])
        if v:
            now = time.monotonic()
            paused = bool(row["paused"])
            if now - v["at"] < 0.5 and v["last"] == paused:
                return
            v["at"], v["last"] = now, paused
            try:
                from PySide6.QtDBus import QDBus
                v["iface"].call(QDBus.CallMode.NoBlock, "update", self._hints(job, row))
            except Exception:
                pass
        self._taskbar()

    def end(self, job, ok=True, message=""):
        v = self.views.pop(job["id"], None)
        if v:
            # terminate(uint, …): PySide can't send a uint, so ask gdbus/qdbus (they read the signature)
            tool = shutil.which("gdbus")
            code = "0" if ok else "1"
            if tool:
                args = [tool, "call", "--session", "--dest", self.SERVICE, "--object-path", v["path"],
                        "--method", "org.kde.JobViewV3.terminate", code, message, "{}"]
            else:
                tool = shutil.which("qdbus6") or shutil.which("qdbus")
                args = [tool, self.SERVICE, v["path"], "org.kde.JobViewV3.terminate", code, message, ""] if tool else None
            if args:
                try:
                    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    pass
            v["rec"].deleteLater()
        self._taskbar()

    # ---- Windows taskbar
    def _taskbar(self):
        if not IS_WIN:
            return
        try:
            win = getattr(self.b, "window", None)
            if win is None:
                return
            import ctypes
            if self.tb is None:
                ole = ctypes.OleDLL("ole32")

                class GUID(ctypes.Structure):
                    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

                def guid(text):
                    g = GUID()
                    ole.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(g))
                    return g
                p = ctypes.c_void_p()
                ole.CoCreateInstance(ctypes.byref(guid("{56FDF344-FD6D-11d0-958A-006097C9A090}")), None, 1,
                                     ctypes.byref(guid("{ea1afb91-9e28-4b86-90e9-9e9f8a5eefaf}")), ctypes.byref(p))
                vt = ctypes.cast(ctypes.cast(p, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
                proto = ctypes.WINFUNCTYPE
                hr_init = proto(ctypes.c_long, ctypes.c_void_p)(vt[3])
                hr_init(p)
                self.tb = {"p": p,
                           "value": proto(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulonglong, ctypes.c_ulonglong)(vt[9]),
                           "state": proto(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)(vt[10])}
            hwnd = ctypes.c_void_p(int(win.winId()))
            jobs = [j for j in self.b._jobs.values() if j["kind"] in ("copy", "move", "extract", "compress", "pdf", "delete", "trash")]
            if not jobs:
                state = 0                                     # TBPF_NOPROGRESS
            elif all(j["paused_at"] for j in jobs):
                state = 8                                     # TBPF_PAUSED
            elif not any(j["total"] > 0 or j["frac"] > 0 for j in jobs):
                state = 1                                     # TBPF_INDETERMINATE
            else:
                state = 2                                     # TBPF_NORMAL
            if state != self.tb_state:
                self.tb["state"](self.tb["p"], hwnd, state)
                self.tb_state = state
            if state in (2, 8):
                fr = [self.b._job_frac(j) for j in jobs]
                self.tb["value"](self.tb["p"], hwnd, int(sum(fr) / len(fr) * 1000), 1000)
            self.tb_ok = True
        except Exception as ex:
            if self.tb is None:
                self.tb = False
            print("harbour: taskbar progress:", ex, file=sys.stderr)


class JobModel(QAbstractListModel):
    """Running operations, one row each; every row gets its own progress window."""
    countChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []

    def roleNames(self):
        return {ROLE_BASE + i: QByteArray(r.encode()) for i, r in enumerate(JOB_ROLES)}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        return self._rows[index.row()].get(JOB_ROLES[role - ROLE_BASE])

    def _get_count(self):
        return len(self._rows)
    count = Property(int, _get_count, notify=countChanged)

    def add(self, row):
        # newest on top, like Windows' running-actions window
        self.beginInsertRows(QModelIndex(), 0, 0)
        self._rows.insert(0, row)
        self.endInsertRows()
        self.countChanged.emit()

    def update(self, job_id, row):
        for i, r in enumerate(self._rows):
            if r["jobId"] == job_id:
                if r != row:
                    self._rows[i] = row
                    ix = self.index(i)
                    self.dataChanged.emit(ix, ix)
                return

    def remove(self, job_id):
        for i, r in enumerate(self._rows):
            if r["jobId"] == job_id:
                self.beginRemoveRows(QModelIndex(), i, i)
                del self._rows[i]
                self.endRemoveRows()
                self.countChanged.emit()
                return


class FileModel(QAbstractListModel):
    countChanged = Signal()
    selectionChanged = Signal()

    def __init__(self, backend):
        super().__init__()
        self.b = backend
        self._all = []
        self._items = []
        self._sel = set()
        self._anchor = -1
        self._current = -1
        self.sort_key = "name"
        self.sort_desc = False
        self.type_filter = "all"
        self.show_hidden = False
        self.folders_first = True

    # Qt API
    def roleNames(self):
        return {ROLE_BASE + i: QByteArray(r.encode()) for i, r in enumerate(ROLES)}

    @Slot(str, result="QStringList")
    def columnTexts(self, key):
        """The texts shown in one Details column, to size it to fit."""
        return [str(e.get(key) or "") for e in self._items]

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def data(self, index, role=int(Qt.ItemDataRole.DisplayRole)):
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        e = self._items[index.row()]
        i = int(role) - ROLE_BASE
        if i < 0 or i >= len(ROLES):
            if int(role) == int(Qt.ItemDataRole.DisplayRole):
                return e["name"]
            return None
        key = ROLES[i]
        if key == "selected":
            return e["path"] in self._sel
        if key == "starred":
            return self.b.is_starred(e["path"])
        if key == "tagColors":
            return self.b.tag_colors(e["path"])
        if key == "isCut":
            return e["path"] in self.b._cut_paths
        return e.get(key, "")

    # data management
    def set_entries(self, entries, keep_selection=False):
        self.beginResetModel()
        self._all = entries
        if not keep_selection:
            self._sel = set()
            self._anchor = -1
            self._current = -1
        self._apply()
        if keep_selection:
            paths = {e["path"] for e in self._items}
            self._sel &= paths
            if self._current >= len(self._items):
                self._current = -1
        self.endResetModel()
        self.countChanged.emit()
        self.selectionChanged.emit()

    def append_entries(self, entries):
        self._all += entries
        self.beginResetModel()
        self._apply()
        self.endResetModel()
        self.countChanged.emit()

    def resort(self):
        cur = self._items[self._current]["path"] if 0 <= self._current < len(self._items) else None
        self.beginResetModel()
        self._apply()
        self._current = -1
        if cur:
            for i, e in enumerate(self._items):
                if e["path"] == cur:
                    self._current = i
        self.endResetModel()
        self.countChanged.emit()
        self.selectionChanged.emit()

    def _apply(self):
        items = self._all
        if self.b._location == "recentdirs:" and self.sort_key == "name" and not self.sort_desc:
            self._items = [e for e in items if self.show_hidden or not e.get("hidden")]
            return
        if not self.show_hidden:
            items = [e for e in items if not e.get("hidden")]
        f = self.type_filter
        if f != "all":
            def ok(e):
                m = e["mime"]
                if f == "folders":
                    return e["isDir"]
                if f == "images":
                    return m.startswith("image/")
                if f == "audio":
                    return m.startswith("audio/")
                if f == "video":
                    return m.startswith("video/")
                if f == "documents":
                    return (not e["isDir"]) and (m.startswith("text/") or any(h in m for h in DOC_HINTS))
                if f == "archives":
                    return (not e["isDir"]) and any(h in m for h in ARCHIVE_HINTS)
                return True
            items = [e for e in items if ok(e)]
        k = self.sort_key
        if k == "modified":
            keyf = lambda e: e["modified"]
        elif k == "size":
            keyf = lambda e: e["size"]
        elif k == "type":
            keyf = lambda e: (e["mimeComment"].casefold(), natural_key(e["name"]))
        else:
            keyf = lambda e: natural_key(e["name"])
        if self.folders_first:
            dirs = sorted([e for e in items if e["isDir"]], key=keyf, reverse=self.sort_desc)
            files = sorted([e for e in items if not e["isDir"]], key=keyf, reverse=self.sort_desc)
            self._items = dirs + files
        else:
            self._items = sorted(items, key=keyf, reverse=self.sort_desc)

    def entry(self, row):
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    def _refresh_rows(self):
        if self._items:
            self.dataChanged.emit(self.index(0), self.index(len(self._items) - 1),
                                  [ROLE_BASE + ROLES.index("selected")])
        self.selectionChanged.emit()

    def refresh_decorations(self):
        if self._items:
            self.dataChanged.emit(self.index(0), self.index(len(self._items) - 1),
                                  [ROLE_BASE + ROLES.index("starred"), ROLE_BASE + ROLES.index("tagColors"),
                                   ROLE_BASE + ROLES.index("isCut")])

    # properties
    def _count(self):
        return len(self._items)
    count = Property(int, _count, notify=countChanged)

    def _sel_count(self):
        return len(self._sel)
    selectedCount = Property(int, _sel_count, notify=selectionChanged)

    def _current_row(self):
        return self._current
    currentRow = Property(int, _current_row, notify=selectionChanged)

    def _sel_size(self):
        total = sum(e["size"] for e in self._items if e["path"] in self._sel and not e["isDir"])
        return human_size(total) if total else ""
    selectedSizeText = Property(str, _sel_size, notify=selectionChanged)

    # selection slots
    @Slot(int, bool, bool)
    def click(self, row, ctrl, shift):
        if not (0 <= row < len(self._items)):
            return
        path = self._items[row]["path"]
        if shift and self._anchor >= 0:
            a, b = sorted((self._anchor, row))
            if not ctrl:
                self._sel = set()
            for i in range(a, b + 1):
                self._sel.add(self._items[i]["path"])
        elif ctrl:
            if path in self._sel:
                self._sel.discard(path)
            else:
                self._sel.add(path)
            self._anchor = row
        else:
            self._sel = {path}
            self._anchor = row
        self._current = row
        self._refresh_rows()

    @Slot(int)
    def ensureSelected(self, row):
        if 0 <= row < len(self._items):
            if self._items[row]["path"] not in self._sel:
                self.click(row, False, False)
            else:
                self._current = row
                self.selectionChanged.emit()

    @Slot()
    def selectAll(self):
        self._sel = {e["path"] for e in self._items}
        self._refresh_rows()

    @Slot()
    def clearSelection(self):
        self._sel = set()
        self._current = -1
        self._anchor = -1
        self._refresh_rows()

    @Slot(int, bool)
    def moveCurrent(self, delta, shift):
        if not self._items:
            return
        row = self._current if self._current >= 0 else (-1 if delta > 0 else len(self._items))
        row = max(0, min(len(self._items) - 1, row + delta))
        if shift:
            if self._anchor < 0:
                self._anchor = max(0, self._current)
            self.click(row, False, True)
        else:
            self.click(row, False, False)

    @Slot(str, result=int)
    def findPrefix(self, text):
        """Type-to-jump: select the first item whose name starts with what was typed.
        Pressing the same letter repeatedly ("fff") cycles through the items starting with it."""
        t = text.casefold()
        if not t or not self._items:
            return -1
        names = [e["name"].casefold() for e in self._items]
        if len(t) > 1 and len(set(t)) == 1:
            exact = [i for i, n in enumerate(names) if n.startswith(t)]
            if not exact:   # nothing literally starts with "fff": cycle the "f" items instead
                start = self._current + 1
                for i in list(range(start, len(names))) + list(range(0, start)):
                    if names[i].startswith(t[0]):
                        self.click(i, False, False)
                        return i
                return -1
        for i, n in enumerate(names):
            if n.startswith(t):
                self.click(i, False, False)
                return i
        return -1

    @Slot(bool)
    def beginBand(self, additive):
        self._band_base = set(self._sel) if additive else set()

    @Slot("QVariantList")
    def bandSelect(self, rows):
        base = getattr(self, "_band_base", set())
        sel = set(base)
        last = -1
        for r in rows:
            r = int(r)
            if 0 <= r < len(self._items):
                sel.add(self._items[r]["path"])
                last = max(last, r)
        if sel == self._sel:
            return
        self._sel = sel
        self._current = last if last >= 0 else (self._current if base else -1)
        if last >= 0 and self._anchor < 0:
            self._anchor = min(int(r) for r in rows)
        self._refresh_rows()

    @Slot(str, result=int)
    def rowOf(self, path):
        for i, e in enumerate(self._items):
            if e["path"] == path:
                return i
        return -1

    @Slot(str)
    def selectPath(self, path):
        for i, e in enumerate(self._items):
            if e["path"] == path:
                self.click(i, False, False)
                return

    @Slot(result="QVariantList")
    def selectedPaths(self):
        return [e["path"] for e in self._items if e["path"] in self._sel]

    @Slot(result=str)
    def selectedUris(self):
        return "".join(QUrl.fromLocalFile(p).toString() + "\r\n" for p in self.selectedPaths())

    @Slot(int, result="QVariantMap")
    def get(self, row):
        e = self.entry(row)
        return dict(e) if e else {}


# ----------------------------------------------------------------- renaming several items at once

_WIN_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIN_RESERVED = re.compile(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)", re.I)


def split_name(name, is_dir=False):
    """("holiday", ".jpg"). A folder, or a name like .bashrc, is all name; .tar.gz stays together."""
    if is_dir:
        return name, ""
    stem = archive_stem(name) or os.path.splitext(name)[0]
    return stem, name[len(stem):]


def name_problem(name, stem):
    """Why something can't have this name, or ""."""
    if not stem.strip() or name in (".", ".."):
        return "The name would be empty"
    if IS_WIN:
        bad = _WIN_BAD_NAME.search(name)
        if bad:
            return f"Windows doesn't allow {bad.group()} in names" if bad.group().isprintable() else "Not a valid name"
        if name.endswith((".", " ")):
            return "Windows doesn't allow a name that ends with a dot or a space"
        if _WIN_RESERVED.match(name):
            return "Windows keeps this name for itself"
        return "The name is too long" if len(name.encode("utf-16-le", "surrogatepass")) > 510 else ""
    if "/" in name or "\0" in name:
        return "A name can't contain /"
    return "The name is too long" if len(os.fsencode(name)) > 255 else ""


def change_case(text, how):
    if how == "lower":
        return text.lower()
    if how == "upper":
        return text.upper()
    if how == "title":           # "don't" is one word: Don't, not Don'T
        return re.sub(r"[^\W_]+(?:['’][^\W_]+)*", lambda m: m.group()[0].upper() + m.group()[1:].lower(), text)
    if how == "sentence":
        low = text.lower()
        m = re.search(r"[^\W\d_]", low)
        return low[:m.start()] + low[m.start()].upper() + low[m.start() + 1:] if m else low
    return text


def _whole(value, default):
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def bulk_rename_names(items, opts):
    """The new name of each item (dicts with name, isDir and modified, in the order they get their numbers).
    opts["mode"] is "replace" (find, replace, matchCase, regex, scope name/ext/all), "number" (pattern, start)
    or "add" (before, after); "case" and "tidy" work with each. Returns (names, problem with the search)."""
    mode, start = opts.get("mode", "replace"), _whole(opts.get("start"), 1)
    width = len(str(start + len(items) - 1))
    scope = opts.get("scope", "name") if mode == "replace" else "name"
    pattern = str(opts.get("pattern") or "")
    find = str(opts.get("find") or "") if mode == "replace" else ""
    rx = None
    if find:
        try:
            rx = re.compile(find if opts.get("regex") else re.escape(find), 0 if opts.get("matchCase") else re.I)
        except re.error as ex:
            return [it["name"] for it in items], f"That regular expression isn't complete: {ex.msg}"

    def fill(text, i, stem):
        """{n} the number (as wide as the last one needs), {nnn} three digits, {name} the old name, {date} last change"""
        def tok(m):
            t = m.group(1).lower()
            if t == "name":
                return stem
            if t == "date":
                return datetime.datetime.fromtimestamp(items[i].get("modified") or 0).strftime("%Y-%m-%d")
            return str(start + i).zfill(len(t) if len(t) > 1 else width)
        return re.sub(r"\{(n+|name|date)\}", tok, text, flags=re.I)

    repl = str(opts.get("replace") or "")
    if opts.get("regex"):        # $1 like PowerRename and most editors, as well as Python's \1
        repl = re.sub(r"\$(\d)", r"\\g<\1>", repl)

    def build(pat):
        out = []
        for i, it in enumerate(items):
            stem, ext = split_name(it["name"], it["isDir"])
            text = stem if scope == "name" else ext[1:] if scope == "ext" else it["name"]
            if mode == "number":
                text = fill(pat, i, stem) if pat.strip() else text
            elif mode == "add":
                text = fill(str(opts.get("before") or ""), i, stem) + text + fill(str(opts.get("after") or ""), i, stem)
            elif rx and (scope != "ext" or ext):
                text = rx.sub(lambda m: fill(m.expand(repl) if opts.get("regex") else repl, i, stem), text)
            if opts.get("tidy"):
                text = re.sub(r"\s+", " ", text.replace("%20", " ").replace("_", " ")).strip()
            text = change_case(text, opts.get("case", "keep"))
            if scope == "name":
                new = text.strip() + ext if text != stem else it["name"]
            elif scope == "ext":
                new = (stem + "." + text.strip() if text.strip() else stem) if text != ext[1:] else it["name"]
            else:
                new = text.strip() if text != it["name"] else it["name"]
            out.append(new)
        return out

    try:
        names = build(pattern)
        if mode == "number" and pattern.strip() and not re.search(r"\{n+\}", pattern, re.I):
            seen = {(parent_dir(it["path"]) if it.get("path") else "", n.casefold()) for it, n in zip(items, names)}
            if len(seen) < len(names):       # the same name for several: number them anyway
                names = build(pattern.rstrip() + " {n}")
    except (re.error, IndexError) as ex:
        return [it["name"] for it in items], f"The replacement isn't right: {ex}"
    return names, ""


def bulk_rename_problems(items, names, siblings):
    """What's wrong with each new name, "" if nothing. siblings: folder -> the names in it now."""
    fold = str.casefold if IS_WIN else str
    leaving, taken = {}, {}
    for it, new in zip(items, names):
        folder = parent_dir(it["path"])
        if new != it["name"]:
            leaving.setdefault(folder, set()).add(fold(it["name"]))
        taken[(folder, fold(new))] = taken.get((folder, fold(new)), 0) + 1
    selected = {it["path"] for it in items}
    others = {f: {fold(n) for n in ns if f.rstrip("/") + "/" + n not in selected} for f, ns in siblings.items()}
    out = []
    for it, new in zip(items, names):
        folder, why = parent_dir(it["path"]), ""
        if new != it["name"]:
            why = name_problem(new, split_name(new, it["isDir"])[0])
            if not why and taken[(folder, fold(new))] > 1:
                why = "Two items would get this name"
            if not why and fold(new) in others.get(folder, ()):
                why = "Already in this folder"
        out.append(why)
    return out


def bulk_rename_steps(pairs):
    """The single renames [(from, to, name to blame)] that turn each old path into its new one. A name that is
    still in use (a and b swapping names, or only the case changing on Windows) goes through a temporary one."""
    folders = {}
    for old, new in pairs:
        folders.setdefault(parent_dir(old), []).append((old, new))
    steps, tag = [], f".harbour-rename-{os.getpid()}-{time.time_ns():x}-"
    for folder in sorted(folders, key=lambda f: f.count("/"), reverse=True):    # what's inside before the folder itself
        first, last = [], []
        for old, new in folders[folder]:
            name = os.path.basename(old)
            if os.path.lexists(new):
                tmp = folder.rstrip("/") + "/" + tag + str(len(steps) + len(first))
                first.append((old, tmp, name))
                last.append((tmp, new, name))
            else:
                last.append((old, new, name))
        steps += first + last
    return steps


def run_renames(steps):
    """Do the renames in order. If one fails the ones before it are put back. Returns "" or what went wrong."""
    done = []
    for src, dst, name in steps:
        try:
            if os.path.lexists(dst):             # Linux would replace it without a word
                raise FileExistsError(errno.EEXIST, "")
            os.rename(src, dst)
            done.append((src, dst))
        except OSError as ex:
            if ex.errno == errno.EEXIST:
                why = f"“{os.path.basename(dst)}” already exists"
            elif ex.errno == errno.ENOENT:
                why = f"“{name}” isn't there any more"
            elif getattr(ex, "winerror", 0) in (32, 33):
                why = f"“{name}” is open in another app"
            elif isinstance(ex, PermissionError):
                why = f"you aren't allowed to rename “{name}”, or it is open in another app"
            else:
                why = f"“{name}”: {ex.strerror or ex}"
            stuck = 0
            for a, b in reversed(done):
                try:
                    if os.path.lexists(a):
                        raise FileExistsError(errno.EEXIST, "")
                    os.rename(b, a)
                except OSError:
                    stuck += 1
            if stuck:
                return f"Stopped: {why}. {stuck} item{'s' if stuck != 1 else ''} couldn't get the old name back"
            return f"Nothing was renamed: {why}"
    return ""


def renames_need_permission(steps):
    """Should Windows do these renames, with its administrator prompt? Not when names go round (a to b, b to a):
    those take more than one go."""
    return (any(needs_permission(src, "remove") for src, _dst, _n in steps)
            and all(os.path.lexists(src) and not os.path.lexists(dst) for src, dst, _n in steps))


def run_renames_as_admin(steps, hwnd):
    """run_renames, done by Windows with one administrator prompt."""
    res = win_file_ops([("rename", src, os.path.basename(dst)) for src, dst, _n in steps], hwnd)
    done = sum(os.path.lexists(dst) for _s, dst, _n in steps)
    if done == len(steps):
        return ""
    why = "Windows didn't get permission" if res in ("", "cancelled") else res
    return f"Nothing was renamed: {why}" if not done else f"Only {done} of {len(steps)} were renamed: {why}"


def follow_renames(path, steps):
    """Where a path (or something inside a renamed folder) is after the renames."""
    for src, dst, _name in steps:
        if path == src or path.startswith(src + "/"):
            path = dst + path[len(src):]
    return path


# ----------------------------------------------------------------- backend

def nearest_folder(path):
    """The folder itself, or the nearest one above it that still exists (the home folder if only the root is left)."""
    p = path
    while not is_root(p) and not (os.path.isdir(p) and os.access(p, os.R_OK | os.X_OK)):
        p = parent_dir(p)
    return p if not is_root(p) or path == p else HOME


def folder_state(path):
    """A number that changes when something in the folder is added, removed, renamed or saved. None: it's gone."""
    try:
        with os.scandir(path) as it:
            rows = []
            for de in it:
                try:
                    st = de.stat(follow_symlinks=False)      # on Windows this comes with the listing
                    rows.append((de.name, st.st_mtime_ns, st.st_size))
                except OSError:
                    rows.append((de.name, 0, 0))
    except OSError:
        return None
    return hash(frozenset(rows))


class FolderPoll(QObject):
    """Stands in for QFileSystemWatcher on Windows. That one keeps the folder open the whole time, and
    Windows then refuses to move any folder above it to the Recycle Bin, or to rename one. This looks
    at the folders about once a second instead, on another thread, and keeps nothing open."""
    directoryChanged = Signal(str)
    fileChanged = Signal(str)                    # never sent: a saved file shows up as a change in its folder
    _looked = Signal(int, object, float)

    def __init__(self, active=lambda: True, parent=None):
        super().__init__(parent)
        self._active = active                    # nobody sees the list while the window is hidden
        self._seen = {}                          # folder -> its state (missing until the first look)
        self._dirs, self._gen, self._looking = [], 0, False
        self._looked.connect(self._on_looked)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

    def directories(self):
        return list(self._dirs)

    def files(self):
        return []

    def addPath(self, path):
        self.addPaths([path])

    def addPaths(self, paths):
        new = [p for p in paths if p not in self._dirs]
        if new:
            self._dirs += new
            self._restart()

    def removePaths(self, paths):
        self._dirs = [d for d in self._dirs if d not in paths]
        for p in paths:
            self._seen.pop(p, None)
        self._restart()

    def _restart(self):
        self._gen += 1                           # a look that is still running no longer counts
        self._looking = False
        if self._dirs:
            self._timer.start(1000)
            self._look()
        else:
            self._timer.stop()

    def _tick(self):
        if not self._looking and self._active():
            self._look()

    def _look(self):
        self._looking = True
        gen, dirs = self._gen, list(self._dirs)

        def work():
            t0 = time.monotonic()
            states = {d: folder_state(d) for d in dirs}
            try:
                self._looked.emit(gen, states, time.monotonic() - t0)
            except RuntimeError:                 # Harbour is closing
                pass
        threading.Thread(target=work, daemon=True).start()

    def _on_looked(self, gen, states, took):
        if gen != self._gen:
            return
        self._looking = False
        self._timer.setInterval(int(min(30000, max(1000, took * 20000))))      # huge or slow folders less often
        changed = [d for d, st in states.items() if d in self._seen and self._seen[d] != st]
        self._seen.update(states)
        for d in changed:
            self.directoryChanged.emit(d)


class Backend(QObject):
    locationChanged = Signal()
    devicesChanged = Signal()
    tagsChanged = Signal()
    quickAccessChanged = Signal()
    detailsChanged = Signal()
    busyChanged = Signal()
    clipboardChanged = Signal()
    optionsChanged = Signal()
    errorMessage = Signal(str)
    infoMessage = Signal(str)
    folderSizeReady = Signal(str, str)
    adminNeeded = Signal("QVariantList")
    renameRequested = Signal(str)
    nameNeeded = Signal(str, str, bool)          # folder, suggested name, is it a folder: see _new_item
    _askedWindows = Signal(object)
    cfgChanged = Signal()
    pinnedChanged = Signal()
    updateChanged = Signal()
    viewChanged = Signal()
    conflictChanged = Signal()
    tabsChanged = Signal()

    _searchBatch = Signal(int, object)
    _searchDone = Signal(int)
    _listed = Signal(int, str, object, str)
    _opDone = Signal(str, object)
    _opProgress = Signal(int, float)            # job id, fraction (ops counted by items)
    _opBytes = Signal(int, float, float, str)   # job id, bytes done, bytes total, current file
    _kioDone = Signal(int, str)
    _conflictQ = Signal(object)
    _sizeDone = Signal(str, str)
    _jumpRemoved = Signal(list)
    _updResult = Signal(object)
    _updProgress = Signal(float)
    _netBatch = Signal(int, object)
    _remoteReady = Signal(str, str, str)

    def __init__(self, start_path):
        super().__init__()
        self.mdb = QMimeDatabase()
        self._icon_cache = {}
        self._img_formats = {qba_str(f).lower() for f in QImageReader.supportedImageFormats()}
        self.state = self._load_state()
        self._theme = build_theme(self.state["cfg"]["theme"], self._accent())
        mark("settings")
        self._dirty = set()
        self._save_timer = QTimer(singleShot=True, interval=500)
        self._save_timer.timeout.connect(self._save_state)
        # a moment later, so folders only passed through on the way don't each update the taskbar
        self._recent_timer = QTimer(singleShot=True, interval=1500)
        self._recent_timer.timeout.connect(self._show_recent_on_taskbar)
        self._jumpRemoved.connect(self._forget_recent)
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self._state_watcher = QFileSystemWatcher([str(CONFIG_DIR)])
        self._state_sync_timer = QTimer(singleShot=True, interval=250)
        self._state_sync_timer.timeout.connect(self._sync_state)
        self._state_watcher.directoryChanged.connect(lambda _: self._state_sync_timer.start())
        self._procs = []
        self._upd_state, self._upd_info, self._upd_progress, self._upd_silent = "idle", {}, 0.0, False
        self.files = FileModel(self)
        self.files.folders_first = self.state["cfg"]["foldersFirst"]
        self.files.sort_key = self.state.get("sortKey", "name")
        self.files.sort_desc = self.state.get("sortDesc", False)
        self.files.show_hidden = self.state.get("showHidden", False)
        self.files.selectionChanged.connect(self._update_details)

        self._location = ""
        self._back, self._fwd = [], []
        # tabs: the current tab lives in _location/_back/_fwd; the others are saved here
        self._tabs, self._tab, self._closed_tabs = [{}], 0, []
        self.locationChanged.connect(self.tabsChanged)
        self.tabsChanged.connect(self._remember_tabs)
        self._search_snips = {}
        self._search_query = ""
        self._search_gen = 0
        self._list_gen = 0                 # network folders are listed on a thread (_load_async)
        threading.Thread(target=Backend._prepare_type_keys, daemon=True).start()
        self._search_pending = None        # (gen, entries) not shown yet
        self._search_flush = QTimer()
        self._search_flush.setSingleShot(True)
        self._search_flush.setInterval(300)
        self._search_flush.timeout.connect(self._flush_search)
        self._listing = False
        self._listing_select = None
        self._searching = False
        self._connecting = ""          # "Connecting to …" while a network folder opens
        self._jobs = {}                # id -> running operation (see _start_op)
        self._job_seq = 0
        self.jobModel = JobModel(self)
        self.sysProgress = SystemProgress(self)
        self._conflict_lock = threading.Lock()
        self._tls = threading.local()
        self._details = {}
        self._devices, self._cloud, self._network = [], [], []
        self._quick = []

        self.watcher = FolderPoll(self._on_screen) if IS_WIN else QFileSystemWatcher()
        self.watcher.directoryChanged.connect(lambda _: self._reload_timer.start())
        self.watcher.fileChanged.connect(lambda _: self._reload_timer.start())
        self._reload_timer = QTimer(singleShot=True, interval=350)
        self._reload_timer.timeout.connect(lambda: self._load(keep=True))

        self._searchBatch.connect(self._on_search_batch)
        self._listed.connect(self._on_listed)
        self._searchDone.connect(self._on_search_done)
        self._drivesScanned.connect(self._on_drives_scanned)
        self._opDone.connect(self._on_op_done)
        self._askedWindows.connect(lambda r: r[0](r[1]))
        self._opProgress.connect(self._on_op_progress)
        self._opBytes.connect(self._on_op_bytes)
        self._kioDone.connect(self._on_kio_done)
        self._conflictQ.connect(self._on_conflict)
        self._conflict = {}
        self._cut_paths = set()
        QGuiApplication.clipboard().dataChanged.connect(self._clipboard_changed)
        self._start_server()
        self._watch_system_accent()
        mark("services")
        self._sizeDone.connect(self.folderSizeReady)
        self._updResult.connect(self._on_upd_result)
        self._bulk, self._bulk_gen, self._bulk_busy = {"items": [], "siblings": {}}, 0, False
        self._rename_undo = []                   # [(steps, how many items)], the latest last
        self._bulkListed.connect(self._on_bulk_listed)
        self._bulkFinished.connect(self._on_bulk_finished)
        self._netBatch.connect(self._on_net_batch)
        self._remoteReady.connect(self._on_remote_ready)
        self._remote_roots = {}
        self._view = {}
        self._updProgress.connect(self._on_upd_progress)

        QGuiApplication.clipboard().dataChanged.connect(self.clipboardChanged)

        self._dev_timer = QTimer(interval=5000)
        self._dev_timer.timeout.connect(self._scan_devices)
        self._dev_timer.start()
        self._scan_devices()
        mark("drives")

        restore = []
        if not start_path and not self.secondary:
            start_path = self._start_location()
            restore = self._tabs_to_reopen(start_path)
        self.navigate(start_path)
        mark("list")
        if len(restore) > 1:
            cur = max(0, min(int(self.state["cfg"].get("lastTab", 0) or 0), len(restore) - 1))
            if restore[cur] != self._location and self._location in restore:
                cur = restore.index(self._location)
            restore[cur] = None          # the tab already open
            self._tabs = [self._tabs[0] if loc is None else self._saved_tab(loc) for loc in restore]
            self._tab = cur
            self.tabsChanged.emit()
        if self.state["cfg"]["autoCheckUpdates"] and not self.secondary:
            QTimer.singleShot(5000, lambda: self._check_updates(True))

    # ---------------- persistent state
    def _load_state(self):
        # carry settings over from the old "Glass Files" name
        old = CONFIG_DIR.parent / "glassfiles" / "state.json"
        if not (CONFIG_DIR / "state.json").exists() and old.exists():
            try:
                CONFIG_DIR.mkdir(parents=True, exist_ok=True)
                shutil.copy2(old, CONFIG_DIR / "state.json")
            except OSError:
                pass
        self._state_mtime = self._state_mtime_now()
        try:
            with open(CONFIG_DIR / "state.json", encoding="utf-8") as f:
                s = json.load(f)
        except Exception:
            s = {}
        s.setdefault("starred", [])
        s.setdefault("tags", [dict(t) for t in DEFAULT_TAGS])
        s.setdefault("tagged", {})
        s.setdefault("pinned", [])
        s.setdefault("recentDirs", [])
        if not isinstance(s.get("places"), list):
            places = default_places()
            have = {p["path"] for p in places}
            extra = [{"path": p, "name": os.path.basename(p.rstrip("/")) or p}
                     for p in s["pinned"] if p not in have]
            s["places"] = places[:-1] + extra + places[-1:]   # pins go just above Trash
        s.setdefault("folderViews", {})
        s.setdefault("netPlaces", [])
        s.setdefault("customActions", [])
        cfg = s.setdefault("cfg", {})
        if "toolbarLeft" not in cfg and isinstance(cfg.get("toolbar"), list):
            # the top bar got two zones: navigation and the view switch go on the left
            cfg["toolbarLeft"] = ["back", "forward", "up", "view"]
            cfg["toolbar"] = [x for x in cfg["toolbar"] if x not in ("view", "up", "back", "forward")]
        if not cfg.get("_iconIsSettings"):
            cfg["_iconIsSettings"] = True
            if isinstance(cfg.get("toolbar"), list) and "settings" in cfg["toolbar"]:
                cfg["toolbar"] = [x for x in cfg["toolbar"] if x != "settings"]
        switch_engine = "transferEngineV2" not in cfg     # one-time: back to Harbour's own transfers
        for k, v in DEFAULT_CFG.items():
            cfg.setdefault(k, v)
        if switch_engine:
            cfg["useKioTransfers"] = False
        if cfg.get("startIn") == "last":
            cfg["reopenLast"] = True
        if cfg.get("updateRepo") == "flesheatingbug/glassfiles":
            cfg["updateRepo"] = DEFAULT_REPO
        return s

    def _state_mtime_now(self):
        try:
            return os.stat(CONFIG_DIR / "state.json").st_mtime_ns
        except OSError:
            return 0

    def _save_state(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            tmp = CONFIG_DIR / f"state.json.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=1)
            os.replace(tmp, CONFIG_DIR / "state.json")
            self._state_mtime = self._state_mtime_now()
            self._dirty = set()
        except OSError:
            pass

    def _sync_state(self):
        """Another Harbour window saved — pick up its pins, stars, tags and settings
        instead of overwriting them later with this window's older copy."""
        if self._state_mtime_now() in (0, self._state_mtime):
            return
        new = self._load_state()
        # keep only the changes this window hasn't written yet
        for tok in self._dirty:
            kind, _, key = tok.partition(":")
            if kind == "cfg" and key in self.state["cfg"]:
                new["cfg"][key] = self.state["cfg"][key]
            elif kind == "fv":
                if key in self.state["folderViews"]:
                    new["folderViews"][key] = self.state["folderViews"][key]
                else:
                    new["folderViews"].pop(key, None)
            elif kind == "rd":
                new["recentDirs"] = self.state.get("recentDirs", [])
            elif kind == "sort":
                new["sortKey"], new["sortDesc"] = self.state.get("sortKey", "name"), self.state.get("sortDesc", False)
        old_pins, old_tags = self.state.get("places"), self.state.get("tags")
        old_net = self.state.get("netPlaces")
        old_ca = self.state.get("customActions")
        self.state = new
        if new.get("customActions") != old_ca:
            self.customActionsChanged.emit()
        cfg = new["cfg"]
        self._theme = build_theme(cfg["theme"], self._accent())
        self.files.folders_first = cfg["foldersFirst"]
        self.files.show_hidden = new.get("showHidden", False)
        self.cfgChanged.emit()
        if new.get("places") != old_pins:
            self.pinnedChanged.emit()
        if new.get("netPlaces") != old_net:
            self.devicesChanged.emit()
        if new.get("tags") != old_tags:
            self.tagsChanged.emit()
        self.files.refresh_decorations()
        self._apply_view(resort=True)

    # ---------------- entries
    def _folder_icon(self, path):
        return SPECIAL_ICONS.get(path.rstrip("/") or "/", "folder")

    def _mime_icon(self, mt):
        name = mt.name()
        if name in self._icon_cache:
            return self._icon_cache[name]
        icon = mt.iconName()
        if not QIcon.hasThemeIcon(icon):
            icon = mt.genericIconName()
            if not QIcon.hasThemeIcon(icon):
                icon = "text-x-generic"
        self._icon_cache[name] = icon
        return icon

    _MIME_SPECIAL = None

    def _type_key(self, name):
        """Files whose type can be told from their last extensions alone share one MIME lookup;
        names that a full-name pattern can match (Makefile.am, CMakeLists.txt, libfoo.so.1.2)
        are always asked of Qt."""
        if Backend._MIME_SPECIAL is None:
            return None                    # not worked out yet (see _prepare_type_keys): ask Qt
        low = name.lower()
        if "." not in low.lstrip(".") or Backend._MIME_SPECIAL.match(low):
            return None
        return ".".join(name.lstrip(".").split(".")[1:][-3:])     # case kept: *.C is C++, *.c is C

    @staticmethod
    def _prepare_type_keys():
        """The file-name patterns that need more than an extension (~0.1 s, so on a thread at start-up)."""
        if Backend._MIME_SPECIAL is not None:
            return
        import fnmatch
        pats = [fnmatch.translate(g.lower()) for mt in QMimeDatabase().allMimeTypes() for g in mt.globPatterns()
                if not re.fullmatch(r"\*\.[^*?\[\]]+", g)]
        Backend._MIME_SPECIAL = re.compile("|".join(pats)) if pats else re.compile(r"(?!)")

    def make_entry(self, path, name=None, st=None, cache=None):
        """One row of the file list. `cache` (a dict kept for one listing) shares the file-type and
        date texts between rows: a 50,000-file folder lists in ~0.4 s instead of ~1.7 s."""
        path = np(path)
        if name is None:
            name = os.path.basename(path.rstrip("/")) or path
        if st is None:
            try:
                st = os.stat(path)
            except OSError:
                try:
                    st = os.lstat(path)
                except OSError:
                    return None
        if cache is None:
            cache = {}
        isdir = stat.S_ISDIR(st.st_mode)
        if isdir:
            mime, icon, comment, is_arch = "inode/directory", self._folder_icon(path), "Folder", False
        else:
            key = self._type_key(name)
            known = cache.get(key) if key else None
            if known is None:
                mt = self.mdb.mimeTypeForFile(path, QMimeDatabase.MatchMode.MatchExtension)
                known = (mt.name(), self._mime_icon(mt), mt.comment(), archive_stem(name) is not None)
                if key:
                    cache[key] = known
            mime, icon, comment, is_arch = known
        minute = int(st.st_mtime // 60)
        dates = cache.get(minute)
        if dates is None:
            dates = cache[minute] = (nice_date(st.st_mtime), rel_time(st.st_mtime))
        suffix = os.path.splitext(name)[1][1:].lower()
        entry = {
            "name": name, "path": path, "url": QUrl.fromLocalFile(path).toString(), "isDir": isdir,
            "size": 0 if isdir else st.st_size,
            "sizeText": "" if isdir else human_size(st.st_size),
            "modified": st.st_mtime, "modifiedText": dates[0],
            "relTime": dates[1], "iconName": icon,
            "isImage": (not isdir) and mime.startswith("image/") and suffix in self._img_formats,
            "isVideo": mime.startswith("video/"), "mime": mime, "mimeComment": comment,
            "origPath": "", "hidden": name.startswith(".") or bool(getattr(st, "st_file_attributes", 0) & 2),
            "isArchive": is_arch,
            "isPdf": (not isdir) and suffix == "pdf" and st.st_size < (300 << 20),
            "onNetwork": False,     # only worked out for PDFs, to decide on thumbnails
        }
        if entry["isPdf"]:
            entry["onNetwork"] = is_network_path(path)
        # versioned URL so an edited image gets a fresh thumbnail instead of the cached one
        entry["thumb"] = thumb_url(path, st.st_size, st.st_mtime_ns) if entry["isImage"] else ""
        if entry["isPdf"]:
            entry["thumb"] = ("image://pdfthumb/" + base64.urlsafe_b64encode(path.encode()).decode()
                              + "?v=" + str(st.st_mtime_ns))
        if IS_WIN and not isdir:
            # Windows has no icon theme: ask the shell for the file's own icon
            entry["iconName"] = "path:" + base64.urlsafe_b64encode(path.encode()).decode()
        return entry

    def _list_dir(self, path):
        out, cache = [], {}
        with os.scandir(path) as it:
            for de in it:
                try:
                    st = de.stat(follow_symlinks=True)
                except OSError:
                    try:
                        st = de.stat(follow_symlinks=False)
                    except OSError:
                        continue
                e = self.make_entry(de.path, de.name, st, cache)
                if e:
                    out.append(e)
        return out

    def _list_paths(self, paths):
        cache = {}
        return [e for e in (self.make_entry(p, cache=cache) for p in paths) if e]

    def _list_trash(self):
        out = []
        for path, orig, ts in trash_items():
            e = self.make_entry(path, os.path.basename(orig.rstrip("/")) if (IS_WIN and orig) else None)
            if not e:
                continue
            e["hidden"] = False
            e["origPath"] = orig
            if ts:
                e["modified"], e["modifiedText"], e["relTime"] = ts, nice_date(ts), rel_time(ts)
            out.append(e)
        return out

    # ---------------- navigation
    def _get_location(self):
        return self._location
    location = Property(str, _get_location, notify=locationChanged)

    def _get_title(self):
        return self._title_for(self._location, self._search_query)

    def _title_for(self, loc, query=""):
        if query:
            return f"Search: {query}"
        if loc == HOME:
            return "Home"
        if loc == "/":
            return "Local Disk"
        if loc == "recent:":
            return "Recent Files"
        if loc == "recentdirs:":
            return "Recent Locations"
        if loc == "starred:":
            return "Starred"
        if loc == "trash:":
            return TRASH_NAME
        if loc == "network:":
            return "Network"
        if loc.startswith("network:"):
            return re.sub(r"^\w+://", "", loc[8:]).strip("/")
        root = self._remote_root_for(loc)
        if root and loc == root:
            return re.sub(r"^\w+://([^@/]*@)?", "", self._remote_roots[root]).strip("/")
        if loc.startswith("tag:"):
            return loc[4:]
        return os.path.basename(loc.rstrip("/")) or loc
    title = Property(str, _get_title, notify=locationChanged)

    def _get_crumbs(self):
        loc = self._location
        if loc.startswith("network:") and loc != "network:":
            return [{"name": "Network", "path": "network:", "icon": "network-workgroup"},
                    {"name": self._get_title(), "path": loc, "icon": ""}]
        root = self._remote_root_for(loc)
        if root:
            url = self._remote_roots[root]
            crumbs = [{"name": "Network", "path": "network:", "icon": "network-workgroup"}]
            m = re.match(r"^smb://([^/@]*@)?([^/]+)", url)
            if m:
                crumbs.append({"name": m.group(2), "path": "network:smb://" + m.group(2), "icon": ""})
            share = re.sub(r"^\w+://([^@/]*@)?", "", url).strip("/")
            share = share.split("/", 1)[1] if m and "/" in share else share
            crumbs.append({"name": share or url, "path": root, "icon": ""})
            acc = root
            for part in [x for x in loc[len(root):].split("/") if x]:
                acc += "/" + part
                crumbs.append({"name": part, "path": acc, "icon": ""})
            return crumbs
        if not is_local(loc):
            return [{"name": self._get_title(), "path": loc, "icon": self._place_icon(loc)}]
        crumbs = []
        m = re.match(r"^([A-Za-z]:)/", loc) if IS_WIN else None
        u = re.match(r"^//[^/]+/[^/]+", loc) if IS_WIN else None
        if IS_WIN and not (loc == HOME or loc.startswith(HOME + "/")) and (m or u):
            root = m.group(1) + "/" if m else u.group(0)
            crumbs.append({"name": ("Local Disk (" + m.group(1) + ")") if m else root.replace("/", "\\"),
                           "path": root, "icon": "drive-harddisk" if m else "network-server"})
            acc = root.rstrip("/")
            for part in [p for p in loc[len(root):].split("/") if p]:
                acc = acc + "/" + part
                crumbs.append({"name": part, "path": acc, "icon": ""})
            return crumbs
        if loc == HOME or loc.startswith(HOME + "/"):
            crumbs.append({"name": "Home", "path": HOME, "icon": "user-home"})
            rest = loc[len(HOME):].strip("/")
            acc = HOME
        else:
            crumbs.append({"name": "Local Disk", "path": "/", "icon": "drive-harddisk"})
            rest = loc.strip("/")
            acc = ""
        for part in [p for p in rest.split("/") if p]:
            acc = acc + "/" + part
            crumbs.append({"name": part, "path": acc, "icon": ""})
        return crumbs
    breadcrumbs = Property("QVariantList", _get_crumbs, notify=locationChanged)

    def _place_icon(self, loc):
        return {"recent:": "document-open-recent", "recentdirs:": "document-open-recent", "starred:": "starred", "trash:": "user-trash",
                "network:": "network-workgroup"}.get(loc, "tag")

    def _can_back(self):
        return bool(self._back)
    canBack = Property(bool, _can_back, notify=locationChanged)

    def _can_fwd(self):
        return bool(self._fwd)
    canForward = Property(bool, _can_fwd, notify=locationChanged)

    def _can_up(self):
        return is_local(self._location) and not is_root(self._location)
    canUp = Property(bool, _can_up, notify=locationChanged)

    def _is_home(self):
        return self._location == HOME and not self._search_query
    isHome = Property(bool, _is_home, notify=locationChanged)

    def _is_trash(self):
        return self._location == "trash:"
    isTrash = Property(bool, _is_trash, notify=locationChanged)

    def _is_real(self):
        return is_local(self._location)
    isRealDir = Property(bool, _is_real, notify=locationChanged)

    def _home_path(self):
        return HOME
    homePath = Property(str, _home_path, constant=True)

    def _pdf_search(self):
        return pdf_search_available()
    pdfSearch = Property(bool, _pdf_search, constant=True)

    def _config_dir(self):
        return np(str(CONFIG_DIR))
    configDir = Property(str, _config_dir, constant=True)

    def _home_url(self):
        return QUrl.fromLocalFile(HOME).toString()
    homeUrl = Property(str, _home_url, constant=True)

    def _version(self):
        return APP_VERSION
    version = Property(str, _version, constant=True)

    def _sq(self):
        return self._search_query
    searchQuery = Property(str, _sq, notify=locationChanged)

    def _searching_get(self):
        return self._searching
    searching = Property(bool, _searching_get, notify=busyChanged)

    def _empty_text(self):
        loc = self._location
        if self._search_query:
            return "No matching files"
        return {"recent:": "No recent files", "recentdirs:": "No recent locations", "starred:": "Star files and folders to see them here",
                "trash:": f"{TRASH_NAME} is empty",
                "network:": "No computers found — use Connect to Server"}.get(
            loc, "No files tagged " + loc[4:] if loc.startswith("tag:") else "This folder is empty")
    emptyText = Property(str, _empty_text, notify=locationChanged)

    @Slot(str)
    def navigate(self, loc):
        loc = np((loc or "").strip().strip('"'))
        if loc.startswith("file://"):
            loc = QUrl(loc).toLocalFile()
        if loc.startswith("~"):
            loc = os.path.expanduser(loc)
        if REMOTE_RE.match(loc):
            self._open_remote(loc)
            return
        if is_local(loc):
            loc = np(os.path.normpath(loc))
            if not os.path.isdir(loc):
                if os.path.exists(loc):
                    self.openPath(loc)
                else:
                    self.errorMessage.emit(f"Location not found: {loc}")
                return
            if not os.access(loc, os.R_OK | os.X_OK):
                self.errorMessage.emit(f"Permission denied: {loc}")
                return
        if loc == self._location and not self._search_query:
            self._load(keep=True)
            return
        if self._location:
            self._back.append(self._here())
            self._fwd.clear()
        self._go(loc)

    def _here(self):
        """The current place as a history entry: a folder, or a search (with its results when finished)."""
        if not self._search_query:
            return self._location
        return {"loc": self._location, "q": self._search_query,
                "paths": None if self._searching else [e["path"] for e in self.files._all]}

    def _go_entry(self, entry):
        if not isinstance(entry, dict):
            self._go(entry)
            return
        loc = entry["loc"]
        if is_local(loc) and not os.path.isdir(loc):
            loc = HOME
        self._go(loc)
        if entry.get("paths") is not None:
            # back to finished search results: show them straight away
            self._search_gen += 1
            self._search_query = entry["q"]
            self._searching = False
            self.files.set_entries(self._list_paths([p for p in entry["paths"] if os.path.lexists(p)]))
            self._update_details()
            self.locationChanged.emit()
            self.busyChanged.emit()
        else:
            self.search(entry["q"])

    def _rememberable(self, loc):
        """Places worth reopening next time (not network shares, which may be gone)."""
        if is_local(loc):
            return not self._remote_root_for(loc) and not loc.startswith(f"/run/user/{UID}/")
        return loc in ("recent:", "recentdirs:", "starred:", "trash:") or loc.startswith("tag:")

    def _start_location(self):
        cfg = self.state["cfg"]
        last = cfg.get("lastLocation", "")
        if not cfg.get("reopenLast", True) or not last:
            return HOME
        if last.startswith("tag:"):
            return last if any(t["name"] == last[4:] for t in self.state["tags"]) else HOME
        if not is_local(last):
            return last
        # folder deleted or renamed since: open the nearest folder above it that still exists
        return nearest_folder(last)

    def _go(self, loc):
        prev = self._location
        self._location = loc
        if self._rememberable(loc):
            self.state["cfg"]["lastLocation"] = loc
            self._dirty.add("cfg:lastLocation")
            if is_local(loc):
                rd = [p for p in self.state["recentDirs"] if p != loc]
                self.state["recentDirs"] = ([loc] + rd)[:30]
                self._dirty.add("rd:")
                self._recent_timer.start()
            self._save_timer.start()
        self._search_query = ""
        self._search_gen += 1
        self._searching = False
        self._listing = False
        self._list_gen += 1
        self._clear_watches()
        if is_local(loc):
            self.watcher.addPath(loc)
        elif loc == "trash:":
            for fdir in trash_dirs():
                if os.path.isdir(fdir):
                    self.watcher.addPath(fdir)
        self._apply_view(resort=False)
        # when going up, select the folder we came from
        child = None
        if prev.startswith(loc.rstrip("/") + "/"):
            child = loc.rstrip("/") + "/" + prev[len(loc.rstrip("/")) + 1:].split("/")[0]
        if is_local(loc) and is_network_path(os.path.join(loc, "x")):
            # a folder on a network share is read on another thread, so a slow server can't freeze the window
            self._load_async(child)
        else:
            self._load(keep=False)
            if child:
                self.files.selectPath(child)
        self.locationChanged.emit()
        self.busyChanged.emit()

    def _load_async(self, select=None):
        self._list_gen += 1
        gen, loc = self._list_gen, self._location
        self._listing = True
        self.files.set_entries([], keep_selection=False)
        self._listing_select = select

        def work():
            items, err = [], ""
            try:
                with os.scandir(loc) as it:
                    for de in it:
                        try:
                            st = de.stat(follow_symlinks=True)
                        except OSError:
                            try:
                                st = de.stat(follow_symlinks=False)
                            except OSError:
                                continue
                        items.append((de.path, de.name, st))
            except OSError as ex:
                err = str(ex.strerror or ex)
            self._listed.emit(gen, loc, items, err)
        threading.Thread(target=work, daemon=True).start()

    def _on_listed(self, gen, loc, items, err):
        if gen != self._list_gen or loc != self._location or self._search_query:
            return
        self._listing = False
        if err:
            self.errorMessage.emit(err)
        cache = {}
        entries = [e for e in (self.make_entry(p, n, st, cache) for p, n, st in items) if e]
        self.files.set_entries(entries)
        self._watch_images(entries)
        if self._listing_select:
            self.files.selectPath(self._listing_select)
        self._update_details()
        self.busyChanged.emit()

    def _get_listing(self):
        return self._listing
    listing = Property(bool, _get_listing, notify=busyChanged)

    def _load(self, keep=False):
        if self._search_query:
            return
        if self._listing:                  # a network folder still being read: that listing will do
            return
        loc = self._location
        if keep and is_local(loc) and not os.path.isdir(loc) and not is_network_path(os.path.join(loc, "x")):
            self._go(nearest_folder(loc))  # the open folder was deleted or renamed
            return
        try:
            if is_local(loc):
                entries = self._list_dir(loc)
            elif loc == "recent:":
                entries = self._list_paths(recent_paths())
            elif loc == "recentdirs:":
                entries = self._list_paths([p for p in self.state["recentDirs"] if os.path.isdir(p)])
            elif loc == "starred:":
                entries = self._list_paths([p for p in self.state["starred"] if os.path.exists(p)])
            elif loc == "trash:":
                entries = self._list_trash()
            elif loc.startswith("network:"):
                entries = self._load_network(loc)
            elif loc.startswith("tag:"):
                t = loc[4:]
                entries = self._list_paths([p for p, ts in self.state["tagged"].items()
                                            if t in ts and os.path.exists(p)])
            else:
                entries = []
        except OSError as ex:
            self.errorMessage.emit(str(ex.strerror or ex))
            entries = []
        if loc in ("recent:", "recentdirs:", "starred:") or loc.startswith("tag:") or loc.startswith("network:"):
            for e in entries:
                e["hidden"] = False
        self.files.set_entries(entries, keep_selection=keep)
        self._watch_images(entries if is_local(loc) else [])
        if loc == HOME or keep:
            # Quick access looks inside five folders (OneDrive ones can be slow): after the window is up
            QTimer.singleShot(0, self._scan_quick_access)
        self._update_details()

    def _on_screen(self):
        w = self.window
        return w is not None and w.isVisible() and w.visibility() != QWindow.Visibility.Minimized

    def _clear_watches(self):
        paths = list(self.watcher.directories()) + list(self.watcher.files())
        if paths:
            self.watcher.removePaths(paths)

    def _watch_images(self, entries):
        """Watch image files (not just the folder) so in-place edits refresh their thumbnails."""
        if IS_WIN:                         # FolderPoll notices those by itself
            return
        want = {e["path"] for e in entries if e.get("isImage")}
        if len(want) > 400:
            want = set(sorted(want)[:400])
        have = set(self.watcher.files())
        gone = list(have - want)
        new = list(want - have)
        if gone:
            self.watcher.removePaths(gone)
        if new:
            self.watcher.addPaths(new)

    # ---------------- tabs
    @staticmethod
    def _tab_kind(loc, search):
        if search:
            return "search"
        if loc in ("recent:", "recentdirs:", "starred:"):
            return loc[:-1]
        if loc.startswith("network:") or REMOTE_RE.match(loc):
            return "network"
        if loc.startswith("tag:"):
            return "tag"
        return place_kind(loc)

    def _get_tabs(self):
        out = []
        for i, t in enumerate(self._tabs):
            if i == self._tab:
                loc, title, search = self._location, self._get_title(), bool(self._search_query)
            else:
                loc, title, search = t.get("loc", ""), t.get("title", ""), isinstance(t.get("here"), dict)
            out.append({"title": title, "path": loc, "kind": self._tab_kind(loc, search), "current": i == self._tab})
        return out
    tabs = Property("QVariantList", _get_tabs, notify=tabsChanged)

    def _get_tab(self):
        return self._tab
    currentTab = Property(int, _get_tab, notify=tabsChanged)

    def _can_reopen_tab(self):
        return bool(self._closed_tabs)
    canReopenTab = Property(bool, _can_reopen_tab, notify=tabsChanged)

    def _saved_tab(self, loc):
        return {"here": loc, "back": [], "fwd": [], "sel": [], "loc": loc, "title": self._title_for(loc)}

    def _save_tab(self):
        """Keep the current tab's place, history and selection while another tab is shown."""
        self._tabs[self._tab] = {"here": self._here(), "back": list(self._back), "fwd": list(self._fwd),
                                 "sel": self.files.selectedPaths()[:200], "loc": self._location,
                                 "title": self._get_title()}

    def _show_tab(self, i):
        t = self._tabs[i]
        self._tab = i
        here = t.get("here") or HOME
        if isinstance(here, str) and REMOTE_RE.match(here):
            self._back, self._fwd, self._location = [], [], ""
            self.navigate(here)          # mounts it first
        else:
            self._go_entry(here)
        self._back, self._fwd = list(t.get("back", [])), list(t.get("fwd", []))
        for n, p in enumerate(t.get("sel") or []):
            for row, e in enumerate(self.files._items):
                if e["path"] == p:
                    self.files.click(row, n > 0, False)
                    break
        self.tabsChanged.emit()

    def _tab_target(self, path):
        loc = np((path or "").strip()) or HOME
        if loc.startswith("file://"):
            loc = QUrl(loc).toLocalFile()
        if is_local(loc) and not os.path.isdir(loc):
            loc = parent_dir(loc) if os.path.exists(loc) else HOME
        return loc

    @Slot(str)
    def newTab(self, path):
        """Open a tab next to the current one and switch to it (empty path: Home)."""
        self.openTab(path, True)

    @Slot(str, bool)
    def openTab(self, path, switch):
        loc = self._tab_target(path)
        at = self._tab + 1
        if not switch:
            self._tabs.insert(at, self._saved_tab(loc))
            self.tabsChanged.emit()
            return
        self._save_tab()
        self._tabs.insert(at, self._saved_tab(loc))
        self._location = ""          # a fresh tab starts with no history
        self._show_tab(at)

    @Slot()
    def duplicateTab(self):
        self._save_tab()
        t = self._tabs[self._tab]
        self._tabs.insert(self._tab + 1, {**t, "back": list(t["back"]), "fwd": list(t["fwd"])})
        self._show_tab(self._tab + 1)

    @Slot(int)
    def switchTab(self, i):
        if i == self._tab or not 0 <= i < len(self._tabs):
            return
        self._save_tab()
        self._show_tab(i)

    @Slot(int)
    def cycleTab(self, step):
        if len(self._tabs) > 1:
            self.switchTab((self._tab + step) % len(self._tabs))

    @Slot(int)
    def closeTab(self, i):
        if len(self._tabs) < 2 or not 0 <= i < len(self._tabs):
            return
        if i == self._tab:
            self._save_tab()
        self._closed_tabs = (self._closed_tabs + [(i, self._tabs[i])])[-20:]
        del self._tabs[i]
        if i == self._tab:
            self._show_tab(min(i, len(self._tabs) - 1))
        else:
            if i < self._tab:
                self._tab -= 1
            self.tabsChanged.emit()

    @Slot(int)
    def closeOtherTabs(self, keep):
        if not 0 <= keep < len(self._tabs) or len(self._tabs) < 2:
            return
        if keep != self._tab:
            self.switchTab(keep)
        self._save_tab()
        others = [(n, t) for n, t in enumerate(self._tabs) if n != self._tab]
        self._closed_tabs = (self._closed_tabs + others)[-20:]
        self._tabs, self._tab = [self._tabs[self._tab]], 0
        self.tabsChanged.emit()

    @Slot()
    def reopenClosedTab(self):
        if not self._closed_tabs:
            return
        i, t = self._closed_tabs.pop()
        self._save_tab()
        i = max(0, min(i, len(self._tabs)))
        self._tabs.insert(i, t)
        self._show_tab(i)

    @Slot(int, int, int)
    def tearOffTab(self, i, x, y):
        """A tab dragged out of the tab bar and dropped outside any Harbour tab bar: open it in a
        new window there (Wayland decides the position itself) and close it here."""
        if len(self._tabs) < 2 or not 0 <= i < len(self._tabs):
            return
        path = self._location if i == self._tab else self._tabs[i].get("loc", "")
        args = ["--new-window", "--secondary", f"--pos={int(x)},{int(y)}"] + ([path] if path else [])
        if os.environ.get("HARBOUR_TEAROFF_DRYRUN"):
            self._tearoff_args = args
        else:
            QTimer.singleShot(0, lambda: open_extra_window(path, x, y))
        if i == self._tab:
            self._save_tab()
        del self._tabs[i]
        if i == self._tab:
            self._show_tab(min(i, len(self._tabs) - 1))
        else:
            if i < self._tab:
                self._tab -= 1
            self.tabsChanged.emit()

    @Slot(str)
    def openInNewWindow(self, path):
        """Open a folder in a window of its own, near the mouse pointer."""
        from PySide6.QtGui import QCursor
        p = QCursor.pos()
        args = ["--new-window", "--secondary", f"--pos={p.x()},{p.y()}"] + ([path] if path else [])
        if os.environ.get("HARBOUR_TEAROFF_DRYRUN"):
            self._tearoff_args = args
        else:
            QTimer.singleShot(0, lambda: open_extra_window(path, p.x(), p.y()))

    @Slot(str, result=bool)
    def openFromOutside(self, path):
        """A folder opened from the desktop or another app while this window is open. Opens it in a
        window of its own, or returns False if it should be a new tab here (Settings › Behaviour)."""
        self._sync_state()           # the setting may have been changed in another window
        cfg = self.state["cfg"]
        if cfg.get("openFolders") == "tab":
            return False
        from PySide6.QtGui import QCursor
        path = self._tab_target(path)
        scr = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        g = scr.availableGeometry()
        w, h = min(cfg["winW"], 1100), min(cfg["winH"], 740)       # as Main.qml sizes extra windows
        step = 32 * (len(WINDOWS["extra"]) % 6)                    # so they don't hide each other
        # the middle of the screen the pointer is on, never past its edges
        x = max(g.left(), min(g.left() + (g.width() - w) // 2 + step, g.right() + 1 - w))
        y = max(g.top(), min(g.top() + (g.height() - h) // 2 + step, g.bottom() + 1 - h))
        x, y = x + 160, y + 18       # make_window puts this point of the title bar there

        def show():
            b = open_extra_window(path, x, y)
            if b is not None:
                b.bringToFront()
        if os.environ.get("HARBOUR_TEAROFF_DRYRUN"):
            self._tearoff_args = ["--new-window", "--secondary", f"--pos={x},{y}", path]
        else:
            QTimer.singleShot(0, show)
        return True

    @Slot(str)
    def dragLog(self, msg):
        """A short record of tab/folder drags (drag.log in the settings folder), to see what
        the desktop did with a drag when dragging out doesn't work."""
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            p = CONFIG_DIR / "drag.log"
            lines = p.read_text(encoding="utf-8").splitlines()[-60:] if p.exists() else []
            lines.append(time.strftime("%Y-%m-%d %H:%M:%S ") + QGuiApplication.platformName() + ": " + msg)
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            pass

    @Slot(str)
    def noteTabDrop(self, who):
        """A Harbour tab bar (any window: they all live in this process) took a dragged tab."""
        WINDOWS["tabDrop"] = who

    @Slot(result=str)
    def takeTabDrop(self):
        """Who took the tab that was just dragged: "self", "other" or "" (nobody in Harbour). KDE on
        Wayland doesn't reliably report a drop outside every window as ignored, so Harbour keeps count."""
        who, WINDOWS["tabDrop"] = WINDOWS["tabDrop"], ""
        return who

    @Slot()
    def closeWindow(self):
        """An extra window was closed: it goes once anything it's copying has finished."""
        self._closing_window = True
        if not self._jobs:
            QTimer.singleShot(0, lambda: close_extra_window(self))

    @Slot(result=int)
    def otherWindows(self):
        return len(WINDOWS["extra"])

    def _shell_drags(self):
        return IS_WIN and os.environ.get("HARBOUR_QT_DRAG") != "1"
    shellDrags = Property(bool, _shell_drags, constant=True)

    @Slot(str, result=int)
    def startShellDrag(self, uris):
        """Windows: drag the files with Explorer's own data object (see WinShellDrag). Returns the
        Qt drop action (the same numbers as DROPEFFECT), -1 if it couldn't start."""
        paths = [np(QUrl(u.strip()).toLocalFile()) for u in str(uris).splitlines() if u.strip()]
        paths = [p for p in paths if p and os.path.lexists(p)]
        if not paths or len({os.path.normcase(os.path.dirname(os.path.abspath(p))) for p in paths}) != 1:
            return -1
        try:
            d = WinShellDrag(paths, self._win_hwnd())
        except Exception as ex:
            self.dragLog(f"Windows drag couldn't start: {ex}")
            return -1
        self._drag_outside = False
        try:
            action = d.drag()
        finally:
            d.close()
        self.dragLog(f"Windows drag of {len(paths)} item(s) finished, effect {action}")
        # the system's drag loop swallowed the mouse release: give it to the window, or the item
        # under the pointer would still think it is being dragged
        try:
            from PySide6.QtGui import QCursor, QMouseEvent
            from PySide6.QtCore import QEvent, QPointF
            w = self.window or QGuiApplication.focusWindow()
            if w is not None:
                local = QPointF(w.mapFromGlobal(QCursor.pos()))
                QGuiApplication.sendEvent(w, QMouseEvent(QEvent.Type.MouseButtonRelease, local, QPointF(QCursor.pos()),
                                                         Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton,
                                                         Qt.KeyboardModifier.NoModifier))
        except Exception:
            pass
        return action

    @Slot(str, int)
    def dragFinished(self, uris, action):
        """A drag of files from this window ended. One folder dropped outside every window (where
        nothing took it) opens in a new window, like dragging a tab out."""
        outside = getattr(self, "_drag_outside", False)
        self._drag_outside = False
        if outside or action == 0:
            self.dragLog(f"file drag finished, action {action}, left the window: {outside}")
        if action != 0 or not outside:          # 0 = Qt.IgnoreAction: nobody accepted it
            return
        paths = [QUrl(u.strip()).toLocalFile() for u in str(uris).splitlines() if u.strip()]
        if len(paths) == 1 and os.path.isdir(paths[0]):
            self.openInNewWindow(np(paths[0]))

    @Slot(int, result=str)
    def tabPath(self, i):
        if not 0 <= i < len(self._tabs):
            return ""
        return self._location if i == self._tab else self._tabs[i].get("loc", "")

    @Slot(str, int)
    def acceptTab(self, path, at):
        """A tab dropped here from another Harbour window."""
        loc = self._tab_target(path) if path else HOME
        self._save_tab()
        at = max(0, min(at, len(self._tabs)))
        self._tabs.insert(at, self._saved_tab(loc))
        self._location = ""
        self._show_tab(at)
        if self.window is not None:
            try:
                self.window.raise_()
                self.window.requestActivate()
            except Exception:
                pass

    @Slot(result="QVariant")
    def cursorPos(self):
        from PySide6.QtGui import QCursor
        p = QCursor.pos()
        return {"x": p.x(), "y": p.y()}

    @Slot(int, int)
    def moveTab(self, src, dst):
        n = len(self._tabs)
        if not (0 <= src < n and 0 <= dst < n) or src == dst:
            return
        self._save_tab()
        t = self._tabs.pop(src)
        self._tabs.insert(dst, t)
        if self._tab == src:
            self._tab = dst
        elif src < self._tab <= dst:
            self._tab -= 1
        elif dst <= self._tab < src:
            self._tab += 1
        self.tabsChanged.emit()

    def _remember_tabs(self):
        if self.secondary:           # the main window's tabs are the ones to reopen
            return
        locs = []
        for i, t in enumerate(self._tabs):
            loc = self._location if i == self._tab else t.get("loc", "")
            locs.append(loc if self._rememberable(loc) else HOME)
        cfg = self.state["cfg"]
        if cfg.get("lastTabs") != locs or cfg.get("lastTab") != self._tab:
            cfg["lastTabs"], cfg["lastTab"] = locs, self._tab
            self._dirty.update(("cfg:lastTabs", "cfg:lastTab"))
            self._save_timer.start()

    def _tabs_to_reopen(self, start_path):
        cfg = self.state["cfg"]
        locs = cfg.get("lastTabs") or []
        if not cfg.get("reopenLast", True) or len(locs) < 2:
            return []
        out = []
        for loc in locs:
            if is_local(loc) and not os.path.isdir(loc):
                continue
            if loc.startswith("tag:") and not any(t["name"] == loc[4:] for t in self.state["tags"]):
                continue
            out.append(loc)
        return out

    @Slot()
    def back(self):
        if self._back:
            self._fwd.append(self._here())
            self._go_entry(self._back.pop())

    @Slot()
    def forward(self):
        if self._fwd:
            self._back.append(self._here())
            self._go_entry(self._fwd.pop())

    @Slot()
    def up(self):
        if self._can_up():
            self.navigate(parent_dir(self._location))

    @Slot()
    def refresh(self):
        self._scan_devices()
        self._load(keep=True)

    @Slot(int)
    def activate(self, row):
        e = self.files.entry(row)
        if not e:
            return
        if self._location == "trash:":
            self.infoMessage.emit("Restore the item to open it")
            return
        if e["isDir"]:
            self.navigate(e["path"])
        else:
            self.openPath(e["path"])

    @Slot(str)
    def openPath(self, path):
        if not is_local(path) or os.path.isdir(path):
            self.navigate(path)
            return
        if IS_WIN and win_open_in_photos(path):
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            self.errorMessage.emit("No application can open this file")

    @Slot()
    def openSelected(self):
        paths = self.files.selectedPaths()
        dirs = [p for p in paths if os.path.isdir(p)]
        if len(paths) == 1 and dirs:
            self.navigate(dirs[0])
            return
        for p in paths:
            if not os.path.isdir(p):
                self.openPath(p)

    # ---------------- search
    @Slot()
    def rerunSearch(self):
        """Search again with the same words (after switching "inside files" on or off)."""
        q = self._search_query
        if q:
            self._search_query = ""
            self.search(q)

    @Slot(str)
    def search(self, query):
        query = query.strip()
        if query and query == self._search_query:
            return
        self._search_gen += 1
        gen = self._search_gen
        if not query:
            if self._search_query:
                self._search_query = ""
                self._searching = False
                self._load(keep=False)
                self.locationChanged.emit()
                self.busyChanged.emit()
            return
        self._search_query = query
        self._listing = False
        self._list_gen += 1
        self._search_snips = {}
        self._searching = True
        self.files.set_entries([], keep_selection=False)
        self.locationChanged.emit()
        self.busyChanged.emit()
        base = self._location if is_local(self._location) else HOME
        show_hidden = self.files.show_hidden
        threading.Thread(target=self._search_worker, args=(gen, base, query.casefold(), show_hidden),
                         daemon=True).start()

    def _search_worker(self, gen, base, q, show_hidden):
        found = set()
        batch, total, last = [], 0, time.time()
        for root, dirs, files in os.walk(base, onerror=lambda e: None):
            if gen != self._search_gen:
                return
            if not show_hidden:
                dirs[:] = [d for d in dirs if not d.startswith(".")]
            for n in dirs + files:
                if q in n.casefold() and (show_hidden or not n.startswith(".")):
                    batch.append(np(os.path.join(root, n)))
            if batch and (len(batch) >= 200 or time.time() - last > 0.3):
                self._searchBatch.emit(gen, batch)
                found.update(batch)
                total += len(batch)
                batch, last = [], time.time()
                if total >= 3000:
                    break
        if batch:
            self._searchBatch.emit(gen, batch)
            found.update(batch)
        # second pass: inside text files and documents (names first, so those show up straight away)
        if self.state["cfg"].get("searchContents", True) and len(q) >= 2:
            hits, last = [], time.time()

            def candidates():
                for root, dirs, files in os.walk(base, onerror=lambda e: None):
                    if gen != self._search_gen:
                        return
                    if not show_hidden:
                        dirs[:] = [d for d in dirs if not d.startswith(".")]
                    dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "__pycache__", ".cache", "$Recycle.Bin")]
                    for n in files:
                        p = np(os.path.join(root, n))
                        if p in found or (not show_hidden and n.startswith(".")):
                            continue
                        ext = os.path.splitext(n)[1][1:].lower()
                        if ext in TEXT_EXTS or ext in OFFICE_PARTS or ext == "pdf":
                            yield p, ext
            matches = content_matches(candidates(), q)
            try:
                for m in matches:                 # (path, snippet), or None now and then
                    if gen != self._search_gen:
                        return
                    if m:
                        self._search_snips[m[0]] = m[1]
                        hits.append(m[0])
                    if hits and (len(hits) >= 50 or time.time() - last > 0.4):
                        self._searchBatch.emit(gen, hits)
                        total += len(hits)
                        hits, last = [], time.time()
                        if total >= 3500:
                            break
            finally:
                matches.close()
            if hits:
                self._searchBatch.emit(gen, hits)
        self._searchDone.emit(gen)

    def _on_search_batch(self, gen, paths):
        if gen == self._search_gen:
            entries = self._list_paths(paths)
            base = self._location.rstrip("/")
            for e in entries:
                # where it was found, relative to the searched folder (two files can share a name)
                parent = os.path.dirname(e["path"])
                e["foundIn"] = "" if parent == base else os.path.relpath(parent, base).replace("\\", "/")
                snip = self._search_snips.get(e["path"])
                if snip:     # found inside the file: show where, in the Type column and details
                    e["mimeComment"] = "“" + snip + "”"
                    e["contentMatch"] = snip
            # results arrive in bursts: show them at most ~3 times a second, since every refresh
            # rebuilds the visible rows (16 refreshes in a row froze the window for a second)
            if self._search_pending is None or self._search_pending[0] != gen:
                self._search_pending = (gen, [])
            self._search_pending[1].extend(entries)
            if self.files.count == 0:
                self._flush_search()
            elif not self._search_flush.isActive():
                self._search_flush.start()

    def _flush_search(self):
        self._search_flush.stop()
        pend, self._search_pending = self._search_pending, None
        if pend and pend[0] == self._search_gen and pend[1]:
            self.files.append_entries(pend[1])

    def _on_search_done(self, gen):
        if gen == self._search_gen:
            self._flush_search()
            self._searching = False
            self.busyChanged.emit()

    # ---------------- view options
    def _sort_key(self):
        return self.files.sort_key
    sortKey = Property(str, _sort_key, notify=optionsChanged)

    def _sort_desc(self):
        return self.files.sort_desc
    sortDescending = Property(bool, _sort_desc, notify=optionsChanged)

    def _type_filter(self):
        return self.files.type_filter
    typeFilter = Property(str, _type_filter, notify=optionsChanged)

    def _show_hidden(self):
        return self.files.show_hidden
    showHidden = Property(bool, _show_hidden, notify=optionsChanged)

    @Slot(str)
    def setSortKey(self, k):
        self._sync_state()
        if self.files.sort_key == k:
            key, desc = k, not self.files.sort_desc
        else:
            key, desc = k, k in ("modified", "size")
        if self.state["cfg"]["perFolderView"]:
            self._folder_view(True).update({"sortKey": key, "sortDesc": desc})
        else:
            self.state["sortKey"], self.state["sortDesc"] = key, desc
            self._dirty.add("sort")
        self._save_timer.start()
        self._apply_view(resort=True)

    # ---------------- per-folder view
    def _folder_view(self, create=False):
        fv = self.state["folderViews"]
        loc = self._location
        if create:
            self._dirty.add("fv:" + loc)
        if create and loc not in fv:
            fv[loc] = {}
            while len(fv) > 3000:
                fv.pop(next(iter(fv)))
        return fv.get(loc)

    def _apply_view(self, resort=False):
        cfg = self.state["cfg"]
        eff = {"viewMode": cfg["viewMode"], "zoom": cfg["zoom"],
               "sortKey": self.state.get("sortKey", "name"), "sortDesc": self.state.get("sortDesc", False)}
        fv = self._folder_view() if cfg["perFolderView"] else None
        eff["inheritedFrom"] = ""
        if cfg["perFolderView"] and cfg["inheritView"] and is_local(self._location):
            # subfolders without their own view take it from the nearest customised folder above,
            # layered from the top down so a parent's icon size and a grandparent's sorting both apply
            views = self.state["folderViews"]
            chain, p = [], parent_dir(self._location)
            while True:
                if p in views and views[p]:
                    chain.append(p)
                if is_root(p):
                    break
                p = parent_dir(p)
            for p in reversed(chain):
                eff.update(views[p])
            if chain:
                eff["inheritedFrom"] = chain[0]
        if fv:
            eff.update(fv)
        eff["custom"] = bool(fv)
        self._view = eff
        self.files.sort_key, self.files.sort_desc = eff["sortKey"], eff["sortDesc"]
        if resort:
            self.files.resort()
        self.viewChanged.emit()
        self.optionsChanged.emit()

    def _get_view(self):
        return self._view
    view = Property("QVariantMap", _get_view, notify=viewChanged)

    @Slot(str, "QVariant")
    def setView(self, key, value):
        self._sync_state()
        if key not in ("viewMode", "zoom"):
            return
        if key == "zoom":
            value = int(round(float(value)))
        if self.state["cfg"]["perFolderView"]:
            self._folder_view(True)[key] = value
            self._save_timer.start()
            self._apply_view()
        else:
            self.setCfg(key, value)

    @Slot()
    def resetFolderView(self):
        self._sync_state()
        if self.state["folderViews"].pop(self._location, None) is not None:
            self._dirty.add("fv:" + self._location)
            self._save_timer.start()
        self._apply_view(resort=True)

    @Slot()
    def useViewAsDefault(self):
        self._sync_state()
        v = self._view
        self.state["cfg"]["viewMode"], self.state["cfg"]["zoom"] = v["viewMode"], v["zoom"]
        self.state["sortKey"], self.state["sortDesc"] = v["sortKey"], v["sortDesc"]
        self.state["folderViews"] = {}
        self._save_state()
        self.cfgChanged.emit()
        self._apply_view(resort=True)
        self.infoMessage.emit("All folders now use this view")

    @Slot(str)
    def setTypeFilter(self, f):
        self.files.type_filter = f
        self.files.resort()
        self.optionsChanged.emit()

    @Slot(bool)
    def setShowHidden(self, v):
        self._sync_state()
        self.files.show_hidden = v
        self.state["showHidden"] = v
        self._save_state()
        self.files.resort()
        self.optionsChanged.emit()

    # ---------------- details
    def _get_details(self):
        return self._details
    details = Property("QVariantMap", _get_details, notify=detailsChanged)

    def _update_details(self):
        e = self.files.entry(self.files._current) if self.files._sel else None
        if e is None and is_local(self._location) and not self._search_query:
            e = self.make_entry(self._location)
            if e:
                e["isCurrentFolder"] = True
        if e is None:
            self._details = {}
            self.detailsChanged.emit()
            return
        d = dict(e)
        p = e["path"]
        if not is_local(p):
            d.update({"location": "Network", "locationPath": "", "createdText": "—", "dimensions": "",
                      "typeLine": e["mimeComment"], "tags": [], "starred": False, "isCurrentFolder": False,
                      "contains": "", "isRemote": True})
            self._details = d
            self.detailsChanged.emit()
            return
        parent = os.path.dirname(p.rstrip("/"))
        d["location"] = e.get("origPath") and os.path.dirname(e["origPath"]) or (
            "Home" if parent == HOME else (os.path.basename(parent) or "/"))
        d["locationPath"] = os.path.dirname(e["origPath"]) if e.get("origPath") else parent
        fi = QFileInfo(p)
        bt = fi.birthTime()
        d["createdText"] = nice_date(bt.toSecsSinceEpoch()) if bt.isValid() else "—"
        d["dimensions"] = ""
        if e["isImage"]:
            r = QImageReader(p)
            s = r.size()
            if s.isValid():
                d["dimensions"] = f"{s.width()} × {s.height()}"
        if e["isDir"]:
            try:
                n = len(os.listdir(p))
                d["contains"] = f"{n} item{'s' if n != 1 else ''}"
            except OSError:
                d["contains"] = "—"
            d["typeLine"] = "Folder"
        else:
            d["typeLine"] = f"{e['mimeComment']} • {e['sizeText']}"
        d["tags"] = [t for t in self.state["tags"] if t["name"] in self._file_tags(p)]
        d["starred"] = self.is_starred(p)
        d["isCurrentFolder"] = e.get("isCurrentFolder", False)
        self._details = d
        self.detailsChanged.emit()

    # ---------------- quick access & devices
    def _get_quick(self):
        return self._quick
    quickAccess = Property("QVariantList", _get_quick, notify=quickAccessChanged)

    def _scan_quick_access(self):
        out = []
        for key, label, icon in (("PICTURES", "Pictures", "folder-pictures"), ("MUSIC", "Music", "folder-music"),
                                 ("VIDEOS", "Videos", "folder-videos"), ("DOWNLOAD", "Downloads", "folder-download"),
                                 ("DOCUMENTS", "Documents", "folder-documents")):
            p = USER_DIRS[key]
            if not os.path.isdir(p):
                continue
            latest, img, img_t = 0, "", 0
            try:
                latest = os.stat(p).st_mtime
                with os.scandir(p) as it:
                    for i, de in enumerate(it):
                        if i > 400:
                            break
                        try:
                            t = de.stat().st_mtime
                        except OSError:
                            continue
                        latest = max(latest, t)
                        if key == "PICTURES" and de.is_file():
                            ext = os.path.splitext(de.name)[1][1:].lower()
                            if ext in ("jpg", "jpeg", "png", "webp") and t > img_t:
                                img, img_t = de.path, t
            except OSError:
                pass
            out.append({"key": key, "name": label, "path": p, "icon": icon, "rel": rel_time(latest),
                        "image": QUrl.fromLocalFile(img).toString() + "?v=" + str(int(img_t * 1000)) if img else ""})
        self._quick = out
        self.quickAccessChanged.emit()

    def _get_devices(self):
        return self._devices
    devices = Property("QVariantList", _get_devices, notify=devicesChanged)

    def _get_cloud(self):
        return self._cloud
    cloud = Property("QVariantList", _get_cloud, notify=devicesChanged)

    def _scan_devices_win(self):
        """Listing drives can stall for seconds on a disconnected network drive, so it runs
        in the background and the sidebar fills in when it's done."""
        if getattr(self, "_win_scan_running", False):
            return
        self._win_scan_running = True

        def work():
            try:
                res = self._collect_drives_win()
            except Exception:
                res = None
            self._drivesScanned.emit(res)
        threading.Thread(target=work, daemon=True).start()

    def _on_drives_scanned(self, res):
        self._win_scan_running = False
        if not res:
            return
        devs, cloud, net = res
        changed = (devs != self._devices or cloud != self._cloud or net != self._network)
        self._devices, self._cloud, self._network = devs, cloud, net
        if changed:
            self.devicesChanged.emit()

    def _collect_drives_win(self):
        import ctypes
        devs, net, cloud = [], [], []
        for v in QStorageInfo.mountedVolumes():
            try:
                if not v.isValid() or not v.isReady():
                    continue
                root = np(v.rootPath())
            except Exception:
                continue
            if not re.fullmatch(r"[A-Za-z]:/", root):
                continue
            try:
                dtype = ctypes.windll.kernel32.GetDriveTypeW(root)
            except Exception:
                dtype = 3
            total, free = v.bytesTotal(), v.bytesAvailable()
            label = v.name() or ("Network Drive" if dtype == 4 else "USB Drive" if dtype == 2 else "Local Disk")
            item = {"name": f"{label} ({root[:2]})", "path": root, "fs": qba_str(v.fileSystemType()),
                    "device": root[:2], "mounted": True, "removable": dtype in (2, 5),
                    "canUnmount": dtype in (2, 5),
                    "icon": "network-server" if dtype == 4 else "drive-removable-media" if dtype in (2, 5) else "drive-harddisk",
                    "used": (1 - free / total) if total else 0,
                    "freeText": f"{human_size(free)} free of {human_size(total)}" if total else ""}
            (net if dtype == 4 else devs).append(item)
        devs.sort(key=lambda d: d["path"])
        for label in ("OneDrive", "Dropbox", "Google Drive", "iCloudDrive", "Nextcloud", "MEGA", "Proton Drive"):
            p = HOME + "/" + label
            if os.path.isdir(p):
                cloud.append({"name": "iCloud Drive" if label == "iCloudDrive" else label, "path": p,
                              "icon": "folder-cloud", "freeText": "", "used": 0})
        od = np(os.environ.get("OneDrive", ""))
        if od and os.path.isdir(od) and not any(c["path"] == od for c in cloud):
            cloud.insert(0, {"name": "OneDrive", "path": od, "icon": "folder-cloud", "freeText": "", "used": 0})
        return devs, cloud, net

    def _scan_devices(self):
        if IS_WIN:
            self._scan_devices_win()
            return
        devs, net, cloud, by_dev = [], [], [], {}
        for v in QStorageInfo.mountedVolumes():
            try:
                if not v.isValid() or not v.isReady():
                    continue
                root = v.rootPath()
                fs = qba_str(v.fileSystemType())
                dev = qba_str(v.device())
            except Exception:
                continue
            if fs in SKIP_FS and root not in ("/",):
                if not (fs == "vfat" and root.startswith(("/run/media", "/media", "/mnt"))):
                    continue
            if root.startswith(("/boot", "/efi", "/proc", "/sys", "/dev", "/snap", "/run/user",
                                "/var", "/tmp", "/usr", "/opt", "/srv", "/root", "/.snapshots")):
                continue
            if root.startswith("/home") and root != "/home" and not root.startswith(HOME + "/"):
                continue
            total = v.bytesTotal()
            free = v.bytesAvailable()
            name = "Local Disk" if root == "/" else (v.displayName() or os.path.basename(root))
            if name == root:
                name = os.path.basename(root) or root
            kind = "net" if fs in NETWORK_FS else ("cloud" if fs in CLOUD_FS else "disk")
            if root.startswith(("/run/media", "/media")) and kind == "disk":
                icon = "drive-removable-media"
            elif kind == "net":
                icon = "network-server"
            elif kind == "cloud":
                icon = "folder-cloud"
            else:
                icon = "drive-harddisk"
            item = {"name": name, "path": root, "icon": icon, "fs": fs, "device": dev, "mounted": True,
                    "removable": root.startswith(("/run/media", "/media")),
                    "canUnmount": dev.startswith("/dev/") and root.startswith(("/run/media", "/media", "/mnt")),
                    "used": (1 - free / total) if total else 0,
                    "freeText": f"{human_size(free)} free of {human_size(total)}" if total else ""}
            if kind == "net":
                net.append(item)
            elif kind == "cloud":
                cloud.append(item)
            else:
                # btrfs subvolumes share a device: keep the shortest mount point
                if dev in by_dev and len(by_dev[dev]["path"]) <= len(root):
                    continue
                by_dev[dev] = item
        disks = sorted(by_dev.values(), key=lambda d: (d["path"] != "/", d["path"]))
        unmounted, hot = scan_block_devices() if self.state["cfg"]["sbUnmounted"] else ([], {})
        for d in disks:
            if hot.get(d["device"]):
                d["removable"] = True
                if d["icon"] == "drive-harddisk" and d["path"] != "/":
                    d["icon"] = "drive-removable-media"
        devs = disks + devs + unmounted
        for label, icon in (("Nextcloud", "folder-cloud"), ("ownCloud", "folder-cloud"),
                            ("Dropbox", "folder-cloud"), ("OneDrive", "folder-cloud"),
                            ("Google Drive", "folder-cloud"), ("GoogleDrive", "folder-cloud"),
                            ("gdrive", "folder-cloud"), ("pCloudDrive", "folder-cloud"),
                            ("MEGA", "folder-cloud"), ("Proton Drive", "folder-cloud")):
            p = os.path.join(HOME, label)
            if os.path.isdir(p) and not any(c["path"] == p for c in cloud):
                pretty = {"GoogleDrive": "Google Drive", "gdrive": "Google Drive", "pCloudDrive": "pCloud"}.get(label, label)
                cloud.append({"name": pretty, "path": p, "icon": icon, "freeText": "", "used": 0})
        changed = (devs != self._devices or cloud != self._cloud or net != self._network)
        self._devices, self._cloud, self._network = devs, cloud, net
        if changed:
            self.devicesChanged.emit()

    # ---------------- starred & tags
    def is_starred(self, path):
        return path in self.state["starred"]

    def _file_tags(self, path):
        return self.state["tagged"].get(path, [])

    def tag_colors(self, path):
        names = self._file_tags(path)
        return [t["color"] for t in self.state["tags"] if t["name"] in names]

    def _get_tags(self):
        return self.state["tags"]
    tags = Property("QVariantList", _get_tags, notify=tagsChanged)

    @Slot()
    def toggleStarSelected(self):
        self._sync_state()
        paths = self.files.selectedPaths() or ([self._location] if is_local(self._location) else [])
        if not paths:
            return
        star = not all(self.is_starred(p) for p in paths)
        for p in paths:
            if star and p not in self.state["starred"]:
                self.state["starred"].append(p)
            elif not star and p in self.state["starred"]:
                self.state["starred"].remove(p)
        self._save_state()
        self.files.refresh_decorations()
        if self._location == "starred:":
            self._load(keep=True)
        self._update_details()

    @Slot(str, str)
    def toggleTag(self, path, tag):
        self._sync_state()
        targets = self.files.selectedPaths()
        if path not in targets:
            targets = [path]
        add = not all(tag in self._file_tags(p) for p in targets)
        for p in targets:
            cur = list(self._file_tags(p))
            if add and tag not in cur:
                cur.append(tag)
            elif not add and tag in cur:
                cur.remove(tag)
            if cur:
                self.state["tagged"][p] = cur
            else:
                self.state["tagged"].pop(p, None)
            try:  # Dolphin/Baloo-compatible tags
                if cur:
                    os.setxattr(p, "user.xdg.tags", ",".join(cur).encode())
                else:
                    os.removexattr(p, "user.xdg.tags")
            except (OSError, AttributeError):
                pass
        self._save_state()
        self.files.refresh_decorations()
        if self._location.startswith("tag:"):
            self._load(keep=True)
        self._update_details()

    @Slot(str, result=str)
    def addTag(self, name):
        self._sync_state()
        name = name.strip().replace(",", " ")
        if not name:
            return ""
        if not any(t["name"].casefold() == name.casefold() for t in self.state["tags"]):
            color = TAG_PALETTE[len(self.state["tags"]) % len(TAG_PALETTE)]
            self.state["tags"].append({"name": name, "color": color})
            self._save_state()
            self.tagsChanged.emit()
        return name

    @Slot(str)
    def removeTag(self, name):
        self._sync_state()
        self.state["tags"] = [t for t in self.state["tags"] if t["name"] != name]
        for p in list(self.state["tagged"]):
            ts = [t for t in self.state["tagged"][p] if t != name]
            if ts:
                self.state["tagged"][p] = ts
            else:
                del self.state["tagged"][p]
        self._save_state()
        self.tagsChanged.emit()
        self.files.refresh_decorations()
        if self._location == "tag:" + name:
            self.navigate(HOME)

    # ---------------- clipboard & file operations
    def _can_paste(self):
        md = QGuiApplication.clipboard().mimeData()
        return bool(md and md.hasUrls() and is_local(self._location))
    canPaste = Property(bool, _can_paste, notify=clipboardChanged)

    @Slot(bool)
    def copySelected(self, cut):
        paths = self.files.selectedPaths()
        if not paths:
            return
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(p) for p in paths])
        gnome = ("cut" if cut else "copy") + "\n" + "\n".join(QUrl.fromLocalFile(p).toString() for p in paths)
        md.setData("x-special/gnome-copied-files", QByteArray(gnome.encode()))
        md.setData("application/x-kde-cutselection", QByteArray(b"1" if cut else b"0"))
        md.setText("\n".join(paths))
        self._cut_paths = set(paths) if cut else set()
        QGuiApplication.clipboard().setMimeData(md)
        self.files.refresh_decorations()
        n = len(paths)
        self.infoMessage.emit(f"{'Cut' if cut else 'Copied'} {n} item{'s' if n != 1 else ''}")

    def _clipboard_changed(self):
        """Un-fade cut items once the clipboard holds something else."""
        if not self._cut_paths:
            return
        md = QGuiApplication.clipboard().mimeData()
        urls = {u.toLocalFile() for u in md.urls()} if md and md.hasUrls() else set()
        if urls != self._cut_paths:
            self._cut_paths = set()
            self.files.refresh_decorations()

    @Slot(str, result=str)
    def nativePath(self, path):
        return shown_path(path)

    @Slot(str)
    def copyText(self, text):
        if IS_WIN:
            text = "\n".join(shown_path(line) for line in text.split("\n"))
        QGuiApplication.clipboard().setText(text)
        self.infoMessage.emit("Copied to clipboard")

    @Slot()
    def paste(self):
        if not is_local(self._location):
            return
        md = QGuiApplication.clipboard().mimeData()
        if not md or not md.hasUrls():
            return
        srcs = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        cut = qba_str(md.data("application/x-kde-cutselection")).strip() == "1" or \
            qba_str(md.data("x-special/gnome-copied-files")).startswith("cut")
        self._start_op("move" if cut else "copy", srcs, self._location)
        if cut:
            QGuiApplication.clipboard().clear()

    # ---------------- running operations: each one runs straight away in its own thread,
    # with its own progress window (Pause / Resume / Stop), like Windows 10's copy dialogs
    def _get_busy(self):
        return bool(self._jobs) or bool(self._connecting)
    busy = Property(bool, _get_busy, notify=busyChanged)

    def _primary(self):
        """The newest operation, for the one-line summary in the status bar."""
        return list(self._jobs.values())[-1] if self._jobs else None

    def _job_frac(self, job):
        if job["total"] > 0:
            return min(1.0, job["done"] / job["total"])
        return job["frac"]

    def _get_progress(self):
        j = self._primary()
        return self._job_frac(j) if j else 0.0
    progress = Property(float, _get_progress, notify=busyChanged)

    def _get_op_text(self):
        if self._connecting:
            return self._connecting
        j = self._primary()
        if not j:
            return ""
        more = len(self._jobs) - 1
        return j["verb"] + "…" + (f"  (+{more} more)" if more > 0 else "")
    opText = Property(str, _get_op_text, notify=busyChanged)

    def _job_detail(self, job):
        done, total = job["done"], job["total"]
        if job.get("cancelling"):
            return "Stopping…"
        if job["paused_at"]:
            return (f"{human_size(done)} of {human_size(total)} · " if total > 0 else "") + "Paused"
        if total <= 0:
            return "Preparing…" if job["kind"] in ("copy", "move", "compress") and job["frac"] <= 0 else ""
        el = max(0.001, time.monotonic() - job["started"] - job["paused_total"])
        speed = done / el
        text = f"{human_size(done)} of {human_size(total)}"
        if done > 0 and el > 1.5:
            left = (total - done) / speed if speed > 0 else 0
            mins = int(left // 60)
            eta = "a few seconds left" if left < 10 else (f"{int(left)} s left" if left < 60 else f"about {mins} min left")
            text += f" · {human_size(speed)}/s · {eta}"
        return text

    def _job_row(self, job):
        n = len(job["srcs"])
        what = os.path.basename(job["srcs"][0].rstrip("/")) if n == 1 else f"{n} items"
        dest = job.get("dest") or ""
        to = ""
        if job["kind"] in ("copy", "move", "restore_to", "link", "compress", "pdf") and dest and is_local(dest):
            to = "to “" + (os.path.basename(dest.rstrip("/")) or dest) + "”"
        src_dir = os.path.basename(os.path.dirname(job["srcs"][0].rstrip("/"))) if job["srcs"] else ""
        frm = f"from “{src_dir}” " if src_dir and job["kind"] in ("copy", "move") else ""
        frac = self._job_frac(job)
        speed = job.get("speed", 0.0)
        left = ""
        if job.get("cancelling"):
            left = "Stopping…"
        elif job["paused_at"]:
            left = "Paused"
        elif job["total"] > 0 and speed > 0 and time.monotonic() - job["started"] - job["paused_total"] > 1.5:
            left = time_left_text((job["total"] - job["done"]) / speed)
        elif job["kind"] in ("copy", "move", "compress") and job["total"] <= 0 and frac < 1:
            left = "Calculating…"
        items = ""
        nf = job.get("files_total", 0)
        if nf:
            prog = job.get("prog")
            started = prog.files if prog else 0
            rem = max(0, nf - max(0, started - 1)) if frac < 1 else 0
            items = f"{rem:,} ({human_size(max(0.0, job['total'] - job['done']))})"
        elif job["kind"] not in ("copy", "move"):
            n_ = len(job["srcs"])
            items = f"{max(0, n_ - int(frac * n_)):,}"
        return {"jobId": job["id"], "kind": job["kind"], "heading": f"{job['verb']} {what}",
                "subtitle": (frm + to).strip(), "file": job["name"],
                "progress": frac, "detail": self._job_detail(job),
                "paused": bool(job["paused_at"]), "cancelling": bool(job.get("cancelling")),
                "canPause": job.get("kio_pid") is None, "quick": job["kind"] not in ("copy", "move", "extract", "compress", "pdf"),
                "waiting": bool(job.get("waiting")),
                "verbText": job["verb"], "what": what,
                "fromName": src_dir if job["kind"] in ("copy", "move") else "",
                "toName": (os.path.basename(dest.rstrip("/")) or dest) if to else "",
                "graph": [list(g) for g in job.get("graph", [])], "speed": float(speed),
                "speedText": (human_size(speed) + "/s") if speed > 0 and not job["paused_at"] else "",
                "timeLeft": left, "itemsLeft": items}

    def _job_changed(self, job):
        if job["id"] in self._jobs:
            row = self._job_row(job)
            self.jobModel.update(job["id"], row)
            self.sysProgress.update(job, row)
        self.busyChanged.emit()

    def _get_op_detail(self):
        j = self._primary()
        return self._job_detail(j) if j else ""
    opDetail = Property(str, _get_op_detail, notify=busyChanged)

    def _get_op_file(self):
        j = self._primary()
        return j["name"] if j else ""
    opFile = Property(str, _get_op_file, notify=busyChanged)

    def _get_op_kind(self):
        j = self._primary()
        return j["kind"] if j else ""
    opKind = Property(str, _get_op_kind, notify=busyChanged)

    def _get_kio_active(self):
        return any(j.get("kio_pid") for j in self._jobs.values())
    kioActive = Property(bool, _get_kio_active, notify=busyChanged)

    def _new_job(self, kind, srcs, dest):
        self._job_seq += 1
        verb = {"copy": "Copying", "move": "Moving", "delete": "Deleting", "trash": f"Moving to {TRASH_NAME}:",
                "restore": "Restoring", "restore_to": "Restoring", "link": "Linking", "extract": "Extracting",
                "compress": "Compressing", "pdf": "Making a PDF of"}.get(kind, "Working on")
        run = threading.Event()
        run.set()
        job = {"id": self._job_seq, "kind": kind, "verb": verb, "srcs": list(srcs), "dest": dest,
               "done": 0.0, "total": 0.0, "frac": 0.0, "name": "", "started": time.monotonic(),
               "paused_at": 0.0, "paused_total": 0.0, "run": run, "cancel": False, "conflict_all": {}}
        self._jobs[job["id"]] = job
        row = self._job_row(job)
        self.jobModel.add(row)
        self.sysProgress.start(job, row)
        self.sysProgress.update(job, row)
        self.busyChanged.emit()
        return job

    def _wait_if_paused(self, job):
        """Called by the worker between chunks and items: blocks while the job is paused."""
        while not job["run"].wait(0.2):
            if job["cancel"]:
                raise Cancelled()

    @Slot(int)
    def pauseJob(self, job_id):
        job = self._jobs.get(job_id)
        if job and not job["paused_at"] and job.get("kio_pid") is None:
            job["paused_at"] = time.monotonic()
            job["run"].clear()
            self._job_changed(job)

    @Slot(int)
    def resumeJob(self, job_id):
        job = self._jobs.get(job_id)
        if job and job["paused_at"]:
            job["paused_total"] += time.monotonic() - job["paused_at"]
            job["paused_at"] = 0.0
            job["s_t"], job["s_d"] = time.monotonic(), job["done"]
            job["run"].set()
            self._job_changed(job)

    @Slot(int)
    def cancelJob(self, job_id):
        job = self._jobs.get(job_id)
        if not job:
            return
        job["cancel"] = True
        job["cancelling"] = True
        job["run"].set()                     # a paused job wakes up to stop
        for p in list(job.get("procs") or []):   # a document being converted to PDF
            try:
                p.kill()
            except Exception:
                pass
        if job.get("kio_pid"):
            try:
                os.kill(job["kio_pid"], signal.SIGTERM)    # KDE aborts the job when its client goes
            except OSError:
                pass
        self._job_changed(job)

    def _start_op(self, kind, srcs, dest=None):
        # copies and moves can be handed to KDE: Plasma shows the progress (with pause/cancel),
        # asks KDE's overwrite/rename questions, and the transfer keeps going if Harbour closes
        if kind in ("copy", "move") and srcs and dest and self.state["cfg"].get("useKioTransfers", True):
            kio = kio_client()
            if kio:
                d_abs = os.path.abspath(dest)
                srcs = [p for p in srcs if not (kind == "move" and os.path.dirname(os.path.abspath(p)) == d_abs)]
                bad = [p for p in srcs if d_abs == os.path.abspath(p) or d_abs.startswith(os.path.abspath(p) + os.sep)]
                if bad:
                    self.errorMessage.emit("Cannot copy a folder into itself")
                    return
                if not srcs:
                    return
                urls = [self._kio_url(p) for p in srcs]
                res = QProcess.startDetached(kio, [kind] + urls + [self._kio_url(d_abs)], d_abs)
                ok, pid = (res[0], res[1]) if isinstance(res, tuple) else (bool(res), 0)
                if ok:
                    targets = [os.path.join(d_abs, os.path.basename(os.path.abspath(p))) for p in srcs]
                    if pid:
                        self._track_kio(int(pid), kind, srcs, targets)
                    else:
                        self.infoMessage.emit(("Moving" if kind == "move" else "Copying") + " with KDE…")
                    return
        if not srcs:
            return
        job = self._new_job(kind, srcs, dest)
        job["hwnd"] = self._win_hwnd() if IS_WIN else 0
        threading.Thread(target=self._op_worker, args=(kind, list(srcs), dest, job), daemon=True).start()

    def _op_worker(self, kind, srcs, dest, job):
        errors, done_paths, admin = [], [], []
        job["skipped"] = []                 # (path, reason) for items inside folders that couldn't be copied
        stop = lambda: job["cancel"]
        self._tls.job = job                 # so _ask_conflict and remote copies know which job asks

        def finish(result):
            result["id"] = job["id"]
            self._opDone.emit(kind, result)
        prog = None
        if kind in ("copy", "move"):
            # count bytes for anything that has to be copied (a move within one drive is just a rename)
            try:
                d_dev = os.stat(dest).st_dev
                need = [p for p in srcs if kind == "copy" or os.lstat(p).st_dev != d_dev]
                self._opBytes.emit(job["id"], 0.0, 0.0, "")
                stats = [tree_stats(p, stop) for p in need]
                total = sum(b for b, _ in stats)
                job["files_total"] = sum(c for _, c in stats)
            except Cancelled:
                finish({"errors": [], "paths": [], "admin": [], "cancelled": True})
                return
            except OSError:
                total = 0
            prog = Progress(total, lambda d, t, n: self._opBytes.emit(job["id"], float(d), float(t), n), stop,
                            lambda: self._wait_if_paused(job))
            job["prog"] = prog
        if kind == "compress":
            self._compress_worker(srcs, dest, job, finish, stop)
            return
        if kind == "pdf":
            self._pdf_worker(srcs, dest, job, finish, stop)
            return
        total = len(srcs)
        protected = []                      # (Windows operation, source, where it should end up or "", Trash info)
        for i, s in enumerate(srcs):
            try:
                self._wait_if_paused(job)
            except Cancelled:
                pass
            if stop():
                finish({"errors": [], "paths": done_paths, "admin": admin, "cancelled": True})
                return
            try:
                if kind in ("copy", "move"):
                    s_abs = os.path.abspath(s)
                    d_abs = os.path.abspath(dest)
                    if d_abs == s_abs or d_abs.startswith(s_abs + os.sep):
                        raise OSError("Cannot copy a folder into itself")
                    target = os.path.join(dest, os.path.basename(s_abs))
                    if kind == "move" and os.path.dirname(s_abs) == d_abs:
                        continue
                    if (needs_permission(dest, "folder" if os.path.isdir(s) else "file")
                            or kind == "move" and needs_permission(s, "remove")):
                        # Windows asks about a name that's taken; a copy beside the original gets a new one
                        name = os.path.basename(unique_path(target)) if os.path.dirname(s_abs) == d_abs else None
                        protected.append(((kind, s, dest, name), s, os.path.join(dest, name) if name else target, None))
                        continue
                    copied = []
                    final = self._place(s_abs, target, prog, kind == "move", copied)
                    if final:
                        done_paths.append(final)
                    if kind == "move":
                        self._finish_move(s_abs, copied, job["skipped"])
                elif kind == "extract":
                    mode, _, then = dest.partition("+")
                    done_paths.append(extract_archive(s, mode))
                    if then == "trash":
                        r = QFile.moveToTrash(s)
                        if not (r[0] if isinstance(r, tuple) else bool(r)):
                            raise OSError(f"extracted, but the archive couldn't be moved to the {TRASH_NAME}")
                elif kind == "link":
                    s_abs = os.path.abspath(s)
                    target = unique_path(os.path.join(dest, os.path.basename(s_abs)))
                    os.symlink(s_abs, target)
                    done_paths.append(target)
                elif kind in ("trash", "delete") and not in_trash(s) and needs_permission(s, "remove"):
                    protected.append((("delete", s), s, "", None))
                    continue
                elif kind == "trash":
                    r = QFile.moveToTrash(s)
                    ok = r[0] if isinstance(r, tuple) else bool(r)
                    if not ok and not IS_WIN:
                        ok = freedesktop_trash(s)
                    if not ok:
                        raise OSError(f"Could not move to the {TRASH_NAME}")
                elif kind == "delete":
                    try:
                        force_remove(s)
                    except NeedsAdmin as na:
                        if in_trash(s):
                            admin.append(s)
                        raise OSError(f"permission denied — {na}")
                    trash_forget(s)
                elif kind == "restore_to":
                    name, info = trash_original(s)
                    if in_trash(dest) or any(np(dest) == np(d) for d in trash_dirs()):
                        raise OSError(f"can't restore into the {TRASH_NAME}")
                    target = unique_path(os.path.join(dest, name))
                    if needs_permission(dest, "folder" if os.path.isdir(s) else "file"):
                        protected.append((("move", s, dest, os.path.basename(target)), s, target, info))
                        continue
                    shutil.move(s, target)
                    if info and os.path.exists(info):
                        os.remove(info)
                    done_paths.append(np(target))
                elif kind == "restore":
                    d_, top_ = _trash_top(s)
                    orig, _ts, info = trash_meta(d_, top_) if d_ else ("", 0, None)
                    if not orig:
                        raise OSError("Original location unknown")
                    os.makedirs(os.path.dirname(orig), exist_ok=True)
                    target = unique_path(orig)
                    if needs_permission(os.path.dirname(orig), "folder" if os.path.isdir(s) else "file"):
                        protected.append((("move", s, os.path.dirname(orig), os.path.basename(target)), s, target, info))
                        continue
                    shutil.move(s, target)
                    if info and os.path.exists(info):
                        os.remove(info)
                    done_paths.append(target)
            except Cancelled:
                finish({"errors": [], "paths": done_paths, "admin": admin, "cancelled": True})
                return
            except Exception as ex:
                msg = getattr(ex, "strerror", None) or str(ex)
                errors.append(f"{os.path.basename(s)}: {msg}")
            self._opProgress.emit(job["id"], (i + 1) / total)
        refused = self._do_protected(kind, protected, job, errors, done_paths) if protected else False
        if kind == "delete" and dest == "empty-trash":
            finish_empty_trash()
        finish({"errors": errors, "paths": done_paths, "admin": admin, "skippedItems": job["skipped"], "refused": refused})

    def _do_protected(self, kind, protected, job, errors, done_paths):
        """What Windows wants an administrator's permission for, all at once so it asks once.
        Returns True if the person said no (or stopped it)."""
        res = win_file_ops([op for op, _s, _t, _i in protected], job["hwnd"], recycle=kind == "trash")
        for _op, s, target, info in protected:
            gone = not os.path.lexists(s)
            if (gone or kind == "copy") and (not target or os.path.lexists(target)):
                if target and (res == "" or kind != "copy"):
                    done_paths.append(np(target))
                if info and os.path.exists(info):
                    try:
                        os.remove(info)
                    except OSError:
                        pass
            elif res not in ("", "cancelled"):
                errors.append(f"{os.path.basename(s)}: {res}")
        return res == "cancelled"

    def _compress_worker(self, srcs, dest, job, finish, stop):
        try:
            self._opBytes.emit(job["id"], 0.0, 0.0, "")
            stats = [tree_stats(p, stop) for p in srcs]
            job["files_total"] = sum(c for _, c in stats)
            prog = Progress(sum(b for b, _ in stats),
                            lambda d, t, n: self._opBytes.emit(job["id"], float(d), float(t), n), stop,
                            lambda: self._wait_if_paused(job))
            job["prog"] = prog

            def pause_proc(proc):                   # 7-Zip runs on its own: freeze it while paused
                if job["paused_at"] and not job["cancel"]:
                    suspend_process(proc, True)
                    try:
                        self._wait_if_paused(job)
                    finally:
                        suspend_process(proc, False)
            compress_items(srcs, dest, prog, pause_proc)
        except Cancelled:
            finish({"errors": [], "paths": [], "admin": [], "cancelled": True})
            return
        except Exception as ex:
            msg = getattr(ex, "strerror", None) or str(ex)
            finish({"errors": [f"{os.path.basename(dest)}: {msg}"], "paths": [], "admin": []})
            return
        self._opProgress.emit(job["id"], 1.0)
        finish({"errors": [], "paths": [dest], "admin": []})

    def _pdf_worker(self, srcs, dest, job, finish, stop):
        procs = job.setdefault("procs", [])
        n = len(srcs)

        def step(i, name):
            self._wait_if_paused(job)
            self._opBytes.emit(job["id"], 0.0, 0.0, name)
            self._opProgress.emit(job["id"], i / n)
        def drop_placeholder():
            try:
                if os.path.getsize(dest) == 0:
                    os.remove(dest)
            except OSError:
                pass
        try:
            pages, skipped = merge_to_pdf(srcs, dest, step, stop, procs)
        except Cancelled:
            drop_placeholder()
            finish({"errors": [], "paths": [], "admin": [], "cancelled": True})
            return
        except Exception as ex:
            drop_placeholder()
            finish({"errors": [str(ex)], "paths": [], "admin": []})
            return
        self._opProgress.emit(job["id"], 1.0)
        finish({"errors": [], "paths": [dest], "admin": [], "pages": pages, "skipped": skipped})

    # ---------------- name clashes during copy / move
    def _place(self, s, t, prog, move, copied):
        """Put s at t, asking about anything already there. Returns the final path, or None if skipped.
        `copied` collects sources that were copied (not renamed) so a move can remove them afterwards."""
        if os.path.lexists(t):
            if os.path.abspath(s) == os.path.abspath(t):      # copying onto itself: keep both
                t = unique_path(t)
            else:
                s_dir = os.path.isdir(s) and not os.path.islink(s)
                t_dir = os.path.isdir(t) and not os.path.islink(t)
                choice = self._ask_conflict(s, t, s_dir and t_dir)
                if choice == "skip":
                    return None
                if choice == "rename":
                    t = unique_path(t)
                elif choice == "merge" and s_dir and t_dir:
                    skipped = self._skip_list()
                    for de in sorted(os.scandir(s), key=lambda d: d.name):
                        try:
                            self._place(de.path, os.path.join(t, de.name), prog, move, copied)
                        except OSError as ex:
                            why = source_problem(ex, de.path) if skipped is not None else ""
                            if not why:
                                raise
                            skipped.append((de.path, why))
                    return t
                else:                                              # replace, safely
                    if move and not s_dir and not t_dir and self._dev(s) == self._dev(os.path.dirname(t)):
                        os.replace(s, t)
                        return t
                    tmp = unique_path(t + ".harbour-part")
                    try:
                        self._copy_item(s, tmp, prog)
                    except BaseException:
                        if os.path.lexists(tmp):
                            try:
                                force_remove(tmp)
                            except Exception:
                                pass
                        raise
                    force_remove(t)                                # only once the new copy is complete
                    os.rename(tmp, t)
                    copied.append(s)
                    return t
        if move:
            try:
                os.rename(s, t)                                    # same drive: instant
                return t
            except OSError as ex:
                if ex.errno != errno.EXDEV:
                    raise
        try:
            self._copy_item(s, t, prog)
        except BaseException:
            if os.path.lexists(t):                                 # only ever a path we created
                try:
                    force_remove(t)
                except Exception:
                    pass
            raise
        copied.append(s)
        return t

    def _remote_url(self, path):
        """The smb:// / sftp:// address of a path inside a network folder, else ""."""
        root = self._remote_root_for(os.path.abspath(path))
        if root:
            return self._kio_url(path)
        return kio_fuse_url(os.path.abspath(path))

    def _copy_item(self, s, t, prog):
        """Copy s to t. Writing into a network share through kio-fuse can fail with
        "Input/output error" (it buffers the file and uploads it when closed), so copies
        to or from a network folder go through KDE's own network code instead."""
        if not IS_WIN and kio_client() and (self._remote_url(os.path.dirname(t)) or self._remote_url(s)):
            self._kio_copy(s, t, prog)
            return
        try:
            copy_with_progress(s, t, prog, self._skip_list())
        except OSError as ex:
            if ex.errno == errno.EIO and not IS_WIN and kio_client():
                if os.path.lexists(t):
                    try:
                        force_remove(t)
                    except OSError:
                        pass
                self._kio_copy(s, t, prog)
                return
            raise

    def _skip_list(self):
        """The running copy/move job's list of items skipped because they vanished or couldn't be read."""
        job = getattr(self._tls, "job", None)
        return job.get("skipped") if isinstance(job, dict) else None

    def _kio_copy(self, s, t, prog):
        src = self._remote_url(s) or QUrl.fromLocalFile(os.path.abspath(s)).toString()
        dst = self._remote_url(t) or QUrl.fromLocalFile(os.path.abspath(t)).toString()
        size = tree_size(s)
        if prog:
            prog.file(os.path.basename(s))
        proc = subprocess.Popen([kio_client(), "--noninteractive", "copy", src, dst],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        seen = 0
        try:
            while proc.poll() is None:
                time.sleep(0.3)
                if prog and prog.stop():
                    proc.terminate()
                    raise Cancelled()
                now = 0
                for cand in (t, t + ".part"):
                    if os.path.lexists(cand):
                        try:
                            now = max(now, tree_size(cand))
                        except OSError:
                            pass
                now = min(now, size)
                if prog and now > seen:
                    prog.done += now - seen
                    prog.report()
                    seen = now
        except BaseException:
            if proc.poll() is None:
                proc.kill()
            raise
        err = (proc.stderr.read() or b"").decode("utf-8", "ignore").strip()
        if proc.returncode != 0 or not os.path.lexists(t):
            # kio-fuse can be slow to show a new file: ask KDE whether it arrived
            if proc.returncode == 0:
                for _ in range(20):
                    time.sleep(0.25)
                    if os.path.lexists(t):
                        break
            if not os.path.lexists(t) and proc.returncode != 0:
                raise OSError(errno.EIO, err.splitlines()[-1] if err else "the network copy failed")
        if prog and size > seen:
            prog.done += size - seen
            prog.report(force=True)

    def _finish_move(self, src, copied, skipped=()):
        """After a move, remove what was copied; anything skipped stays where it was (including
        files inside a folder that couldn't be read, so a move never loses what it didn't copy)."""
        keep = [os.path.normcase(os.path.abspath(k)) for k, _ in skipped if os.path.lexists(k)]

        def kept(path):
            path = os.path.normcase(os.path.abspath(path))
            return any(path == k or path.startswith(k + os.sep) for k in keep)
        for p in copied:
            if not os.path.lexists(p):
                continue
            pa = os.path.normcase(os.path.abspath(p))
            if not any(k == pa or k.startswith(pa + os.sep) for k in keep):
                force_remove(p)
            elif os.path.isdir(p) and not os.path.islink(p) and not kept(p):
                for root, dirs, files in os.walk(p, topdown=False):
                    for name in files + [d for d in dirs if os.path.islink(os.path.join(root, d))]:
                        fp = os.path.join(root, name)
                        if not kept(fp):
                            try:
                                force_remove(fp)
                            except OSError:
                                pass
                    if not kept(root):
                        try:
                            os.rmdir(root)                         # only succeeds when empty
                        except OSError:
                            pass
        if os.path.isdir(src) and not os.path.islink(src):
            for root, dirs, files in os.walk(src, topdown=False):
                try:
                    os.rmdir(root)                                 # only succeeds when empty
                except OSError:
                    pass

    def _describe(self, p):
        try:
            st = os.stat(p)
        except OSError:
            return {"size": "", "date": "", "url": "", "isImage": False, "icon": "text-x-generic"}
        isdir = stat.S_ISDIR(st.st_mode)
        if isdir:
            try:
                n = len(os.listdir(p))
                size = f"{n} item{'s' if n != 1 else ''}"
            except OSError:
                size = "Folder"
        else:
            size = human_size(st.st_size)
        e = self.make_entry(p) or {}
        return {"size": size, "date": nice_date(st.st_mtime), "url": e.get("thumb") or e.get("url", ""),
                "isImage": e.get("isImage", False), "icon": e.get("iconName", "text-x-generic"),
                "newer": st.st_mtime}

    def _ask_conflict(self, src, dst, both_dirs):
        job = getattr(self._tls, "job", None) or {"cancel": False, "conflict_all": {}, "run": None}
        key = "dir" if both_dirs else "file"
        if key in job["conflict_all"]:
            return job["conflict_all"][key]
        # several operations can run at once: ask one question at a time
        while not self._conflict_lock.acquire(timeout=0.2):
            if job["cancel"]:
                raise Cancelled()
        try:
            if key in job["conflict_all"]:
                return job["conflict_all"][key]
            return self._ask_conflict_locked(src, dst, both_dirs, job, key)
        finally:
            self._conflict_lock.release()

    def _ask_conflict_locked(self, src, dst, both_dirs, job, key):
        if job.get("id") in self._jobs:
            job["waiting"] = True
            self._opBytes.emit(job["id"], float(job["done"]), float(job["total"]), job["name"])
        a, b = self._describe(dst), self._describe(src)
        info = {"name": os.path.basename(dst), "isDir": both_dirs, "jobId": job.get("id", 0), "job": self._job_row(job)["heading"] if job.get("id") in self._jobs else "",
                "existing": a, "incoming": b,
                "existingIn": os.path.basename(os.path.dirname(dst)) or "/",
                "incomingFrom": os.path.basename(os.path.dirname(src)) or "/",
                "incomingNewer": b.get("newer", 0) > a.get("newer", 0)}
        self._conflict_event = threading.Event()
        self._conflict_answer = None
        self._conflictQ.emit(info)
        try:
            while not self._conflict_event.wait(0.2):
                if job["cancel"]:
                    self._conflictQ.emit({})       # take the question down
                    raise Cancelled()
        finally:
            job["waiting"] = False
            if job.get("id") in self._jobs:
                self._opBytes.emit(job["id"], float(job["done"]), float(job["total"]), job["name"])
        choice, apply_all = self._conflict_answer or ("cancel", False)
        if choice == "cancel":
            job["cancel"] = True
            raise Cancelled()
        if apply_all:
            job["conflict_all"][key] = choice
        return choice

    def _on_conflict(self, info):
        self._conflict = info
        self.conflictChanged.emit()

    def _get_conflict(self):
        return self._conflict
    conflict = Property("QVariantMap", _get_conflict, notify=conflictChanged)

    @Slot(str, bool)
    def resolveConflict(self, choice, apply_all):
        self._conflict_answer = (choice, bool(apply_all))
        self._conflict = {}
        self.conflictChanged.emit()
        ev = getattr(self, "_conflict_event", None)
        if ev:
            ev.set()

    def _on_op_progress(self, job_id, frac):
        job = self._jobs.get(job_id)
        if job:
            job["frac"] = frac
            self._job_changed(job)

    def _on_op_bytes(self, job_id, done, total, name):
        job = self._jobs.get(job_id)
        if job:
            job["done"], job["total"] = done, total
            if name:
                job["name"] = name
            self._sample_speed(job)
            self._job_changed(job)

    def _sample_speed(self, job):
        """About twice a second, note the transfer speed against how far along it is,
        for the speed graph in the transfers window."""
        now = time.monotonic()
        if job["paused_at"] or job["total"] <= 0:
            job["s_t"], job["s_d"] = now, job["done"]
            return
        if "s_t" not in job:
            job["s_t"], job["s_d"] = now, job["done"]
            return
        dt = now - job["s_t"]
        if dt < 0.5:
            return
        inst = max(0.0, (job["done"] - job["s_d"]) / dt)
        prev = job.get("speed", 0.0)
        job["speed"] = inst if prev <= 0 else prev * 0.6 + inst * 0.4
        job["s_t"], job["s_d"] = now, job["done"]
        g = job.setdefault("graph", [])
        g.append((round(min(1.0, job["done"] / job["total"]), 4), job["speed"]))
        if len(g) > 240:                     # keep it light: drop every other point
            del g[::2]

    # ---- following a KDE (kioclient) transfer so Harbour can show its progress too
    def _track_kio(self, pid, kind, srcs, targets):
        job = self._new_job(kind, srcs, os.path.dirname(targets[0]) if targets else "")
        job["kio_pid"] = pid
        job["verb"] += " with KDE"
        self._job_changed(job)
        threading.Thread(target=self._kio_watch, args=(pid, list(srcs), targets, job), daemon=True).start()

    def _kio_watch(self, pid, srcs, targets, job):
        """Follow a KDE transfer by the data arriving at the destination (KIO writes '.part'
        files while copying), not just by the kioclient process, which can exit early."""
        try:
            total = sum(tree_size(p) for p in srcs)
        except Exception:
            total = 0
        label = os.path.basename(srcs[0]) if len(srcs) == 1 else f"{len(srcs)} items"
        cross = job["kind"] == "move" and any(self._dev(p) != self._dev(os.path.dirname(targets[0])) for p in srcs)
        last, still, started = -1, 0, time.monotonic()
        while True:
            if job["id"] not in self._jobs:
                return
            done = 0
            for t in targets:
                for cand in (t, t + ".part"):
                    if os.path.lexists(cand):
                        try:
                            done += tree_size(cand)
                        except Exception:
                            pass
            self._opBytes.emit(job["id"], float(min(done, total)), float(total), label)
            arrived = total == 0 or done >= total
            if job["kind"] == "move":
                originals_gone = not any(os.path.lexists(p) for p in srcs)
                finished = originals_gone and all(os.path.lexists(t) for t in targets) and (arrived or not cross)
            else:
                finished = arrived and not any(os.path.lexists(t + ".part") for t in targets) \
                           and all(os.path.lexists(t) for t in targets)
            if finished:
                self._kioDone.emit(pid, "done")
                return
            alive = pid_alive(pid)
            still = 0 if done != last else still + 1
            last = done
            # the process is gone and nothing has changed for ~6 s: it stopped (cancelled or failed)
            if not alive and still >= 8 and time.monotonic() - started > 3:
                self._kioDone.emit(pid, "stopped")
                return
            time.sleep(0.75)

    def _dev(self, p):
        try:
            return os.stat(p).st_dev
        except OSError:
            return None

    def _on_kio_done(self, pid, how):
        job = next((j for j in self._jobs.values() if j.get("kio_pid") == pid), None)
        if not job:
            return
        done, total = job["done"], job["total"]
        cancelled = job.get("cancelling")
        self._end_job(job)
        self._load(keep=True)
        if cancelled:
            self.infoMessage.emit("Stopped")
        elif how == "done":
            self.infoMessage.emit(("Moved" if job["kind"] == "move" else "Copied") + (f" {human_size(total)}" if total else ""))
        else:
            self.errorMessage.emit(f"The transfer stopped — {human_size(done)} of {human_size(total)} arrived" if total
                                   else "The transfer stopped")

    def _end_job(self, job, ok=True, message=""):
        self._jobs.pop(job["id"], None)
        self.jobModel.remove(job["id"])
        self.sysProgress.end(job, ok, message)
        if not self._jobs and getattr(self, "_closing_window", False):
            QTimer.singleShot(0, lambda: close_extra_window(self))
        self.busyChanged.emit()
        if not self._jobs and self._quit_when_idle:
            QTimer.singleShot(300, self.quitApp)

    # ---- recent folders in the menu of Harbour's taskbar icon
    _jump_lock = threading.Lock()

    def _show_recent_on_taskbar(self):
        if "--selftest" in sys.argv:             # never touch the real list from the self-test
            return
        if IS_WIN:
            threading.Thread(target=self._jump_list_worker, args=(list(self.state["recentDirs"]),),
                             name="jump-list", daemon=True).start()
        elif self.state["recentDirs"]:
            kde_remember_folder(self.state["recentDirs"][0])

    def _jump_list_worker(self, folders):
        try:
            with Backend._jump_lock:
                removed = win_update_jump_list(folders)
            if removed:
                self._jumpRemoved.emit(removed)
        except Exception as ex:
            print("harbour: recent folders on the taskbar:", ex, file=sys.stderr)

    def _forget_recent(self, paths):
        """Taken off the list on the taskbar: forgotten until they are opened again."""
        self._sync_state()
        self.state["recentDirs"] = [p for p in self.state["recentDirs"] if p not in paths]
        self._dirty.add("rd:")
        self._save_timer.start()

    def _kio_url(self, path):
        """Network folders are browsed through kio-fuse; give KDE the real smb:// / sftp:// address."""
        from urllib.parse import quote
        root = self._remote_root_for(os.path.abspath(path))
        if root:
            return self._remote_roots[root].rstrip("/") + quote(os.path.abspath(path)[len(root):])
        return QUrl.fromLocalFile(path).toString()

    def _has_kio(self):
        return kio_client() is not None
    hasKio = Property(bool, _has_kio, constant=True)

    # ---- single window while finishing in the background
    showRequested = Signal(str)

    def _start_server(self):
        self._background = False
        if self.secondary:           # a window torn off another: the first Harbour keeps the socket
            return
        self._server = QLocalServer(self)
        if not self._server.listen(SOCKET_NAME):
            probe = QLocalSocket()
            probe.connectToServer(SOCKET_NAME)
            if probe.waitForConnected(200):          # another Harbour owns it: leave it alone
                probe.disconnectFromServer()
                return
            QLocalServer.removeServer(SOCKET_NAME)   # stale socket from a crash
            if not self._server.listen(SOCKET_NAME):
                return
        self._server.newConnection.connect(self._on_connection)

    def _on_connection(self):
        conn = self._server.nextPendingConnection()
        if conn is None:
            return

        def read():
            try:
                msg = json.loads(bytes(conn.readAll().data()).decode() or "{}")
            except Exception:
                msg = {}
            if msg.get("ping") and self._is_resident():
                conn.write(b"ok\n")
                conn.flush()
            elif msg.get("show") and (self._background or self._is_resident() or self._takes_as_tab(msg.get("path"))):
                conn.write(b"ok\n")
                conn.flush()
                self.showRequested.emit(msg.get("path", ""))
            else:
                conn.write(b"no\n")
                conn.flush()
            conn.disconnectFromServer()
        conn.readyRead.connect(read)

    def _takes_as_tab(self, path):
        """A folder opened from outside becomes a tab here, if that's the setting."""
        if not path:
            return False
        self._sync_state()
        return self.state["cfg"].get("openFolders") == "tab"

    @Slot(bool)
    def setBackground(self, on):
        self._background = bool(on)

    # ---- Windows: stay ready in the background
    residentChanged = Signal()
    _winE = Signal()
    start_hidden = False
    secondary = False          # an extra window (a tab dragged out): no tray, no Win+E, closes for real
    window = None

    def _is_secondary(self):
        return bool(self.secondary)
    isSecondary = Property(bool, _is_secondary, constant=True)

    def _is_resident(self):
        return IS_WIN and not self.secondary and bool(self.state["cfg"].get("winResident"))
    resident = Property(bool, _is_resident, notify=residentChanged)

    def _get_start_hidden(self):
        return self.start_hidden
    startHidden = Property(bool, _get_start_hidden, constant=True)

    @Slot(bool)
    def setResident(self, on):
        self.setCfg("winResidentOffered", True)
        self.setCfg("winResident", bool(on))
        err = win_set_run_at_login(bool(on)) if FROZEN else ""
        if on:
            self.start_win_e_hook()
        if err:
            self.errorMessage.emit(err)
        self._update_win_e_hook()
        self.residentChanged.emit()

    def start_win_e_hook(self):
        if IS_WIN and not getattr(self, "_win_e_hook", None):
            self._winE.connect(lambda: self.showRequested.emit(""))
            self._mergeOutside.connect(self._merge_outside)
            self._win_e_hook = WinEHook(self._winE.emit, self._merge_key_pressed)
            self.cfgChanged.connect(self._update_win_e_hook)
            self._update_win_e_hook()

    def _update_win_e_hook(self):
        hook = getattr(self, "_win_e_hook", None)
        if hook:
            cfg = self.state["cfg"]
            hook.enabled = self._is_resident() and bool(cfg.get("winDefault"))
            hook.merge_keys = win_hotkey((cfg.get("shortcuts") or {}).get("mergePdf") or "") \
                if cfg.get("winMergeOutside") else None

    # ---- Windows: the merge shortcut on the desktop and in File Explorer
    _mergeOutside = Signal(list, str)

    def _merge_key_pressed(self, hwnd):
        """On the keyboard hook's thread, which must not wait for File Explorer's answer."""
        def work():
            try:
                self._mergeOutside.emit(explorer_selection(hwnd), "")
            except Exception as ex:
                self._mergeOutside.emit([], f"Can't tell which files are selected: {ex}")
        threading.Thread(target=work, name="explorer-selection", daemon=True).start()

    def _merge_outside(self, paths, problem):
        problems = [problem] if problem else []
        before = set(self._jobs)
        if not problem:
            def note(msg):
                problems.append(msg)
            self.errorMessage.connect(note)
            try:
                self.mergeToPdf(paths)
            finally:
                self.errorMessage.disconnect(note)
        for i in set(self._jobs) - before:
            self._jobs[i]["outside"] = True         # what goes wrong later is told outside too
        for msg in problems:
            self._tell_outside(msg)

    def _tell_outside(self, msg):
        """A Windows notification, for when Harbour's own window isn't what you're looking at."""
        tray = getattr(self, "_tray", None)
        if tray is not None:
            tray.tell(msg)

    trayAction = Signal(str)
    _quit_when_idle = False

    @Slot(float, float, result="QVariantMap")
    def workArea(self, x, y):
        """The part of the screen at (x, y) that windows can use (without the taskbar)."""
        from PySide6.QtCore import QPoint
        scr = QGuiApplication.screenAt(QPoint(int(x), int(y))) or QGuiApplication.primaryScreen()
        g = scr.availableGeometry()
        return {"x": g.x(), "y": g.y(), "width": g.width(), "height": g.height()}

    @Slot()
    def quitApp(self):
        """Quit from the tray icon: straight away, or once running transfers have finished."""
        if self._jobs:
            self._quit_when_idle = True
            self.notify("Harbour", "Harbour will quit when the running transfers finish")
            return
        self._save_state()
        QGuiApplication.quit()

    @Slot()
    def bringToFront(self):
        if self.window is not None:
            win_bring_to_front(self.window)

    @Slot(str, str)
    def notify(self, title, body):
        """Desktop notification (Plasma's notification centre)."""
        if shutil.which("notify-send"):
            QProcess.startDetached("notify-send", ["-a", "Harbour", "-i", "harbour", title, body])
        elif shutil.which("gdbus"):
            QProcess.startDetached("gdbus", ["call", "--session", "--dest", "org.freedesktop.Notifications",
                                             "--object-path", "/org/freedesktop/Notifications",
                                             "--method", "org.freedesktop.Notifications.Notify",
                                             "Harbour", "0", "harbour", title, body, "[]", "{}", "6000"])

    @Slot()
    def cancelOp(self):
        """Stop everything that is running."""
        for job_id in list(self._jobs):
            self.cancelJob(job_id)

    def _on_op_done(self, kind, result):
        job = self._jobs.get(result.get("id"))
        skipped = [] if result.get("cancelled") else (result.get("skippedItems") or [])
        skip_msg = ""
        if skipped:
            names = ", ".join("“" + os.path.basename(p.rstrip("/\\")) + "”" for p, _ in skipped[:3])
            more = f" and {len(skipped) - 3} more" if len(skipped) > 3 else ""
            gone = all(w.startswith("no longer") for _, w in skipped)
            unread = all(w.startswith("couldn't") for _, w in skipped)
            one = len(skipped) == 1
            it = "it was" if one else "they were"
            why = (f"{it} removed during the copy" if gone else
                   f"{'it' if one else 'they'} couldn't be read" if unread else
                   "removed during the copy or couldn't be read")
            skip_msg = f"{'Copied' if kind == 'copy' else 'Moved'} the rest, but skipped {names}{more}: {why}"
            if kind == "move" and not gone:
                skip_msg += " (left where it was)" if one else " (left where they were)"
        if job:
            errs = result.get("errors") or []
            stopped = result.get("cancelled") or result.get("refused")
            self._end_job(job, not errs and not skipped and not stopped,
                          "Stopped" if stopped else (errs[0] if errs else skip_msg))
            if job.get("outside") and not result.get("cancelled"):
                left = result.get("skipped") or []
                if errs:
                    self._tell_outside(errs[0])
                elif left:
                    self._tell_outside(f"The PDF is made, but {len(left)} of the files couldn't go in it")
        if result.get("refused"):
            self.infoMessage.emit("Not everything was done: Windows didn't get permission, or it was stopped")
        if result.get("cancelled"):
            self.infoMessage.emit("Stopped — the item being moved was left where it was"
                                  if kind == "move" else "Stopped")
        if result.get("admin"):
            self.adminNeeded.emit(result["admin"])
        elif result["errors"]:
            extra = f" (+{len(result['errors']) - 1} more)" if len(result["errors"]) > 1 else ""
            self.errorMessage.emit(result["errors"][0] + extra + (" — " + skip_msg if skip_msg else ""))
        elif skip_msg:
            self.errorMessage.emit(skip_msg)
        self._load(keep=True)
        if kind == "extract" and result["paths"]:
            n = len(result["paths"])
            self.infoMessage.emit("Extracted to “" + os.path.basename(result["paths"][-1]) + "”" if n == 1
                                  else f"Extracted {n} archives")
        if kind == "compress" and result["paths"]:
            self.infoMessage.emit("Compressed to “" + os.path.basename(result["paths"][-1]) + "”")
        if kind == "pdf" and result["paths"]:
            pg = result.get("pages", 0)
            sk = result.get("skipped") or []
            self.infoMessage.emit(f"Made “{os.path.basename(result['paths'][-1])}” ({pg} page{'s' if pg != 1 else ''})"
                                  + (f" — skipped {len(sk)} that can't go in a PDF" if sk else ""))
        if kind in ("copy", "move", "link", "extract", "compress", "pdf") and result["paths"]:
            self._select_new(result["paths"])
        if kind == "pdf" and result["paths"]:
            self.openPath(result["paths"][-1])          # show it in the default PDF app
        if kind in ("restore", "restore_to") and result["paths"]:
            n = len(result["paths"])
            where = "" if kind == "restore" else " to “" + (os.path.basename(os.path.dirname(result["paths"][-1])) or "/") + "”"
            self.infoMessage.emit(f"Restored {n} item{'s' if n != 1 else ''}{where}")

    def _select_new(self, paths):
        """Select what just arrived in this folder, so the view scrolls to it even in a long list."""
        def key(p):
            return os.path.normcase(os.path.normpath(np(str(p))))
        here = key(self._location) if is_local(self._location) else None
        want = {key(p) for p in paths if here and key(os.path.dirname(np(str(p)))) == here}
        if not want:
            return
        rows = [i for i, e in enumerate(self.files._items) if key(e["path"]) in want]
        for n, row in enumerate(sorted(rows, key=lambda r: r == rows[-1])):
            self.files.click(row, n > 0, False)

    @Slot("QVariantList", bool)
    def dropUrls(self, urls, move):
        if not is_local(self._location):
            self.errorMessage.emit("Can't drop files here")
            return
        srcs = [QUrl(u).toLocalFile() if str(u).startswith("file:") else str(u) for u in urls]
        srcs = [p for p in srcs if p and os.path.exists(p)]
        self._start_op("move" if move else "copy", srcs, self._location)

    @Slot(str)
    def extractSelected(self, mode):
        paths = [p for p in self.files.selectedPaths() if archive_stem(os.path.basename(p))]
        if not paths:
            self.errorMessage.emit("Select a zip, rar, 7z or tar archive")
            return
        self._start_op("extract", paths, self._extract_mode(mode))

    def _extract_mode(self, mode):
        base = "folder" if mode.startswith("folder") else "here"
        return base + ("+trash" if mode.endswith("+trash") else "")

    @Slot(str, str)
    def extractPath(self, path, mode):
        if archive_stem(os.path.basename(path)):
            self._start_op("extract", [path], self._extract_mode(mode))

    @Slot(str)
    def compressSelected(self, fmt):
        self.compressPaths(self.files.selectedPaths(), fmt)

    @Slot("QVariantList", str)
    def compressPaths(self, paths, fmt):
        paths = [np(str(p)) for p in paths if p]
        paths = [p for p in paths if is_local(p) and os.path.lexists(p)]
        ext = "." + fmt.lstrip(".").lower()
        if not paths or ext not in COMPRESS_FORMATS:
            return
        if ext == ".7z" and not seven_zip_tool():
            self.errorMessage.emit("Install 7-Zip to make .7z archives")
            return
        dest = compress_target(paths, ext)
        if not os.access(os.path.dirname(dest), os.W_OK):
            self.errorMessage.emit("No permission to write in " + os.path.dirname(dest))
            return
        try:
            open(dest, "xb").close()               # claim the name, so a second Compress picks another
        except OSError as ex:
            self.errorMessage.emit(f"Can't create {os.path.basename(dest)}: {ex.strerror or ex}")
            return
        self._start_op("compress", paths, dest)

    @Slot("QVariantList")
    def mergeToPdf(self, paths):
        """Put the PDFs, pictures, text files and documents among `paths` into one new PDF."""
        paths = [np(str(p)) for p in paths if p]
        ok = [p for p in paths if is_local(p) and pdf_kind(p)]
        if not ok:
            self.errorMessage.emit("Select PDFs, pictures or documents to put in a PDF")
            return
        if len(ok) == 1 and pdf_kind(ok[0]) == "pdf":
            self.errorMessage.emit("Select two or more files to merge into one PDF")
            return
        dest = merged_pdf_target(ok)
        if not os.access(os.path.dirname(dest), os.W_OK):
            self.errorMessage.emit("No permission to write in " + os.path.dirname(dest))
            return
        try:
            open(dest, "xb").close()               # claim the name
        except OSError as ex:
            self.errorMessage.emit(f"Can't create {os.path.basename(dest)}: {ex.strerror or ex}")
            return
        self._start_op("pdf", ok, dest)

    @Slot("QVariantList", result=int)
    def pdfCount(self, paths):
        """How many of these can go into a PDF (for the right-click menu)."""
        return sum(1 for p in paths if p and is_local(str(p)) and pdf_kind(np(str(p))))

    @Slot("QVariantList", result=str)
    def pdfName(self, paths):
        ok = [np(str(p)) for p in paths if p and is_local(str(p)) and pdf_kind(np(str(p)))]
        return os.path.basename(merged_pdf_target(ok)) if ok else ""

    @Slot("QVariantList", str, result=str)
    def compressName(self, paths, fmt):
        paths = [np(str(p)) for p in paths if p]
        if not paths or not all(is_local(p) for p in paths):
            return ""
        return os.path.basename(compress_target(paths, "." + fmt.lstrip(".")))

    def _has_7z(self):
        return bool(seven_zip_tool())
    has7z = Property(bool, _has_7z, constant=True)

    @Slot("QVariantList", result=int)
    def archiveCount(self, paths):
        return sum(1 for p in paths if archive_stem(os.path.basename(str(p))))

    @Slot(str, result=str)
    def archiveStem(self, path):
        return archive_stem(os.path.basename(path)) or ""

    def _trash_name(self):
        return TRASH_NAME
    trashName = Property(str, _trash_name, constant=True)

    deleteForGood = Signal("QVariantList")      # no Recycle Bin there: ask before deleting for good

    def _without_shares(self, paths):
        """Leave out whole network shares: deleting one would wipe everything on it."""
        keep = [p for p in paths if not is_share_root(p)]
        if len(keep) < len(paths):
            self.errorMessage.emit("Harbour doesn't delete whole network shares, only what's in them")
        return keep

    def _trash_or_ask(self, paths):
        paths = self._without_shares(paths)
        binless = [p for p in paths if not has_trash(p)]
        rest = [p for p in paths if p not in binless]
        if rest:
            self._start_op("trash", rest)
        if binless:
            self.deleteForGood.emit(binless)

    @Slot()
    def trashSelected(self):
        if self._location == "trash:":
            return
        self._trash_or_ask(self.files.selectedPaths())

    @Slot("QVariantList")
    def deletePaths(self, paths):
        self._start_op("delete", [str(p) for p in paths])

    @Slot()
    def deleteSelected(self):
        self._start_op("delete", self._without_shares(self.files.selectedPaths()))

    @Slot()
    def restoreSelected(self):
        self._start_op("restore", self.files.selectedPaths())

    @Slot("QVariantList")
    def adminDelete(self, paths):
        """Remove Trash items that belong to another user, via pkexec (KDE asks for the password).
        Restricted to items inside the Trash."""
        if IS_WIN:
            self.errorMessage.emit("Windows won't let Harbour delete this — try emptying the Recycle Bin from the desktop")
            return
        fdirs = [os.path.abspath(d) for d in trash_dirs()]
        targets = [os.path.abspath(str(p)) for p in paths]
        targets = [p for p in targets if os.path.dirname(p) in fdirs]
        if not targets:
            return
        if not shutil.which("pkexec"):
            self.copyText(" ".join("sudo rm -rf -- " + shlex.quote(p) for p in targets))
            self.errorMessage.emit("pkexec isn't installed — a sudo command to remove it was copied to your clipboard")
            return
        proc = QProcess(self)
        self._procs.append(proc)

        def done(code, _status):
            if proc in self._procs:
                self._procs.remove(proc)
            for p in targets:
                info = os.path.join(_info_dir(os.path.dirname(p)), os.path.basename(p) + ".trashinfo")
                if not os.path.lexists(p) and os.path.exists(info):
                    try:
                        os.remove(info)
                    except OSError:
                        pass
            if code == 0:
                self.infoMessage.emit("Deleted")
            elif code in (126, 127):
                self.infoMessage.emit("Cancelled")
            else:
                err = qba_str(proc.readAllStandardError()).strip()
                self.errorMessage.emit((err.splitlines() or ["Couldn't delete"])[-1][:200])
            self._load(keep=False)
        proc.finished.connect(done)
        proc.start("pkexec", ["rm", "-rf", "--"] + targets)

    @Slot()
    def emptyTrash(self):
        paths = [p for p, _o, _t in trash_items()]
        if not paths:
            clean_trash_info()
            self._load(keep=False)
            return
        self._start_op("delete", paths, "empty-trash")

    @Slot(str, str, result=bool)
    def rename(self, path, new_name):
        self._sync_state()
        new_name = new_name.strip()
        if not new_name or "/" in new_name or new_name in (".", ".."):
            self.errorMessage.emit("Invalid name")
            return False
        target = os.path.join(os.path.dirname(path), new_name)
        if target == path:
            return True
        if os.path.lexists(target):
            self.errorMessage.emit(f"“{new_name}” already exists")
            return False
        if needs_permission(path, "remove"):
            def then(res):
                if os.path.lexists(target) and not os.path.lexists(path):
                    self._renamed(path, target)
                elif res in ("", "cancelled"):
                    self.infoMessage.emit("Not renamed: Windows didn't get permission")
                else:
                    self.errorMessage.emit(f"Not renamed: {res}")
            self._ask_windows([("rename", path, new_name)], then)
            return True
        try:
            os.rename(path, target)
        except OSError as ex:
            self.errorMessage.emit(ex.strerror or str(ex))
            return False
        self._renamed(path, target)
        return True

    def _renamed(self, path, target):
        """Stars and tags follow a renamed item, and it stays selected."""
        self._sync_state()
        for lst in (self.state["starred"],):
            if path in lst:
                lst[lst.index(path)] = target
        if path in self.state["tagged"]:
            self.state["tagged"][target] = self.state["tagged"].pop(path)
        self._save_state()
        self._load(keep=False)
        self.files.selectPath(target)

    # ---------------- rename several items at once
    bulkRenameReady = Signal()                   # the names already in the folders are known: check again
    bulkRenameDone = Signal(str)                 # "" or what went wrong
    undoRenameChanged = Signal()
    _bulkListed = Signal(int, object)
    _bulkFinished = Signal(object)

    @Slot("QVariantList")
    def bulkRenameBegin(self, paths):
        """Remember what is being renamed, in the order shown, and look (on another thread, as it may be a
        slow network folder) which names are taken."""
        known = {e["path"]: e for e in self.files._all}
        items = []
        for p in map(str, paths):
            e = known.get(p)
            if e is None:
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                e = {"isDir": os.path.isdir(p), "modified": st.st_mtime}
            items.append({"path": p, "name": os.path.basename(p), "isDir": e["isDir"], "modified": e["modified"]})
        self._bulk = {"items": items, "siblings": {}}
        self._bulk_gen += 1
        gen, folders = self._bulk_gen, {parent_dir(it["path"]) for it in items}

        def work():
            found = {}
            for f in folders:
                try:
                    found[f] = os.listdir(f)
                except OSError:
                    pass
            try:
                self._bulkListed.emit(gen, found)
            except RuntimeError:                 # Harbour is closing
                pass
        threading.Thread(target=work, daemon=True).start()

    def _on_bulk_listed(self, gen, found):
        if gen == self._bulk_gen:
            self._bulk["siblings"] = found
            self.bulkRenameReady.emit()

    @Slot("QVariantMap", result="QVariantMap")
    def bulkRenamePreview(self, opts):
        items = self._bulk["items"]
        names, error = bulk_rename_names(items, opts)
        probs = bulk_rename_problems(items, names, self._bulk["siblings"])
        return {"rows": [{"old": it["name"], "new": n, "changed": n != it["name"], "problem": p, "isDir": it["isDir"]}
                         for it, n, p in zip(items, names, probs)],
                "changed": sum(n != it["name"] for it, n in zip(items, names)),
                "problems": sum(bool(p) for p in probs), "error": error}

    @Slot("QVariantMap", result=bool)
    def bulkRename(self, opts):
        """Start renaming; bulkRenameDone tells how it went. False: nothing to do, or a name isn't right."""
        items = self._bulk["items"]
        names, error = bulk_rename_names(items, opts)
        if self._bulk_busy or error or any(bulk_rename_problems(items, names, self._bulk["siblings"])):
            return False
        pairs = [(it["path"], parent_dir(it["path"]).rstrip("/") + "/" + n)
                 for it, n in zip(items, names) if n != it["name"]]
        if not pairs:
            return False
        self._run_bulk(lambda: bulk_rename_steps(pairs), len(pairs), False)
        return True

    @Slot()
    def undoBulkRename(self):
        if self._bulk_busy or not self._rename_undo:
            return
        steps, count = self._rename_undo.pop()
        self.undoRenameChanged.emit()
        self._run_bulk(lambda: [(dst, src, os.path.basename(dst)) for src, dst, _n in reversed(steps)], count, True)

    def _run_bulk(self, plan, count, undo):
        self._bulk_busy = True
        hwnd = self._win_hwnd() if IS_WIN else 0

        def work():
            steps = []
            try:
                steps = plan()
                err = run_renames_as_admin(steps, hwnd) if renames_need_permission(steps) else run_renames(steps)
            except Exception as ex:              # never leave the window waiting
                err = f"Couldn't rename: {ex}"
            try:
                self._bulkFinished.emit({"steps": steps, "count": count, "undo": undo, "error": err})
            except RuntimeError:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _on_bulk_finished(self, r):
        self._bulk_busy = False
        steps, n = r["steps"], r["count"]
        if r["error"]:
            if r["undo"]:
                self.errorMessage.emit(r["error"])
            self._load(keep=True)
            self.bulkRenameDone.emit(r["error"])
            return
        self._sync_state()
        # stars and tags stay with the files, also with those inside a renamed folder
        sources = {src for src, _dst, _n in steps}

        def moved(p):
            up = p
            while up not in sources:
                if is_root(up) or parent_dir(up) == up:
                    return p
                up = parent_dir(up)
            return follow_renames(p, steps)
        self.state["starred"] = [moved(p) if is_local(p) else p for p in self.state["starred"]]
        self.state["tagged"] = {moved(p) if is_local(p) else p: t for p, t in self.state["tagged"].items()}
        self._save_state()
        # the last step of each item says where it is now
        ends = {}
        for src, dst, _n in steps:
            ends[dst] = ends.pop(src, src)
        if self._search_query:                   # search results aren't read again: swap the renamed ones
            now = {old: new for new, old in ends.items()}
            cache = {}
            self.files.set_entries([e for e in (self.make_entry(follow_renames(old["path"], steps), cache=cache)
                                                if old["path"] in now else old for old in self.files._all) if e])
        else:
            self._load(keep=False)
        shown = {e["path"] for e in self.files._items}
        self.files._sel = {p for p in ends if p in shown}
        self.files._refresh_rows()
        self._update_details()
        if r["undo"]:
            self.infoMessage.emit(f"{n} item{'s have their old names' if n != 1 else ' has its old name'} back")
        else:
            self._rename_undo = self._rename_undo[-19:] + [(steps, n)]
            self.undoRenameChanged.emit()
            self.infoMessage.emit(f"Renamed {n} item{'s' if n != 1 else ''}. Ctrl+Z puts the old names back")
        self.bulkRenameDone.emit("")

    def _undo_rename_count(self):
        return self._rename_undo[-1][1] if self._rename_undo else 0
    undoRenameCount = Property(int, _undo_rename_count, notify=undoRenameChanged)

    @Slot(result=str)
    def newFolder(self):
        return self._new_item(True)

    @Slot(result=str)
    def newFile(self):
        return self._new_item(False)

    def _new_item(self, folder):
        if not is_local(self._location):
            return ""
        target = unique_path(os.path.join(self._location, "New Folder" if folder else "New File.txt"))
        if needs_permission(self._location, "folder" if folder else "file"):
            # ask for the name first: making it and then renaming it would mean two administrator prompts
            self.nameNeeded.emit(self._location, os.path.basename(target), folder)
            return ""
        try:
            if folder:
                os.mkdir(target)
            else:
                open(target, "x").close()
        except OSError as ex:
            self.errorMessage.emit(ex.strerror or str(ex))
            return ""
        self._load(keep=False)
        self.files.selectPath(target)
        self.renameRequested.emit(target)
        return target

    def _ask_windows(self, ops, then):
        """Have Windows do this with its administrator prompt; then(result) runs on the window's thread."""
        hwnd = self._win_hwnd()

        def work():
            res = win_file_ops(ops, hwnd)
            try:
                self._askedWindows.emit((then, res))
            except RuntimeError:                 # Harbour is closing
                pass
        threading.Thread(target=work, daemon=True).start()

    @Slot(str, str, bool, result=bool)
    def newWithPermission(self, folder, name, is_dir):
        """Make a folder or empty file where Windows wants an administrator's permission."""
        name = name.strip()
        problem = name_problem(name, name)
        target = folder.rstrip("/") + "/" + name
        if not problem and os.path.lexists(target):
            problem = f"“{name}” already exists"
        if problem:
            self.errorMessage.emit(problem)
            return False

        def then(res):
            if os.path.lexists(target):
                self._load(keep=False)
                self.files.selectPath(target)
            elif res in ("", "cancelled"):
                self.infoMessage.emit(f"“{name}” wasn't made: Windows didn't get permission")
            else:
                self.errorMessage.emit(f"“{name}” wasn't made: {res}")
        self._ask_windows([("new folder" if is_dir else "new file", folder, name)], then)
        return True

    # ---------------- open with, terminal, share
    @Slot(str, result="QVariantList")
    def appsFor(self, path):
        if IS_WIN:
            return [] if os.path.isdir(path) else [{"id": "__choose__", "name": "Choose an app…", "icon": "application-x-executable"}]
        if os.path.isdir(path):
            mime = "inode/directory"
            names = [mime]
        else:
            mt = self.mdb.mimeTypeForFile(path)
            mime = mt.name()
            names = [mime] + list(mt.allAncestors())
        defaults, added, removed = read_mime_lists()
        cache = read_mime_cache()
        ids = []
        for n in names:
            for src in (defaults, added, cache):
                for did in src.get(n, []):
                    if did not in ids and did not in removed.get(n, []):
                        ids.append(did)
        out = []
        for did in ids:
            p = find_desktop(did)
            if not p:
                continue
            d = parse_desktop(p)
            if not d or not d["exec"] or d["path"].endswith("org.kde.dolphin.desktop") and mime != "inode/directory":
                continue
            if d["path"].endswith(APP_ID + ".desktop"):
                continue
            out.append({"id": did, "name": d["name"], "icon": d["icon"] or "application-x-executable"})
            if len(out) >= 14:
                break
        return out

    @Slot(str, str)
    def openWith(self, desktop_id, path):
        if IS_WIN:
            subprocess.Popen(["rundll32.exe", "shell32.dll,OpenAs_RunDLL", path.replace("/", "\\")], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return
        p = find_desktop(desktop_id)
        d = parse_desktop(p) if p else None
        if not d:
            self.errorMessage.emit("Application not found")
            return
        cmd = build_exec(d["exec"], path, d["name"], d["icon"], d["path"])
        if not cmd:
            return
        QProcess.startDetached(cmd[0], cmd[1:], os.path.dirname(path) if not os.path.isdir(path) else path)

    @Slot(str)
    def openTerminal(self, path):
        path = path if os.path.isdir(path) else os.path.dirname(path)
        if IS_WIN:
            win_path = path.replace("/", "\\")
            if shutil.which("wt"):
                subprocess.Popen(["wt", "-d", win_path], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            else:
                subprocess.Popen(["cmd", "/c", "start", "", "powershell", "-NoExit"], cwd=win_path, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return
        for term, args in (("konsole", ["--workdir", path]), ("kitty", ["--directory", path]),
                           ("alacritty", ["--working-directory", path]), ("foot", ["-D", path]),
                           ("gnome-terminal", ["--working-directory", path]), ("xterm", [])):
            if shutil.which(term):
                QProcess.startDetached(term, args, path)
                return
        self.errorMessage.emit("No terminal emulator found")

    RUN_EXT = {".sh": ["bash"], ".bash": ["bash"], ".zsh": ["zsh"], ".fish": ["fish"],
               ".py": ["python3"], ".pl": ["perl"], ".rb": ["ruby"], ".js": ["node"]}

    WIN_RUN = {".exe": [], ".com": [], ".bat": [], ".cmd": [], ".ps1": ["powershell", "-ExecutionPolicy", "Bypass", "-File"],
               ".py": ["python"]}

    @Slot(str, result=bool)
    def isRunnable(self, path):
        """Programs, scripts and AppImages that make sense to run in a terminal."""
        if not is_local(path) or not os.path.isfile(path):
            return False
        if IS_WIN:
            return os.path.splitext(path.lower())[1] in self.WIN_RUN
        low = path.lower()
        if low.endswith(".appimage") or os.path.splitext(low)[1] in self.RUN_EXT:
            return True
        if not os.access(path, os.X_OK):
            return False
        try:
            with open(path, "rb") as f:
                head = f.read(4)
        except OSError:
            return False
        return head[:2] == b"#!" or head == b"\x7fELF"

    @Slot(str)
    def runInTerminal(self, path):
        """Run a program or script in a terminal that stays open afterwards, so its output can be read."""
        if not os.path.isfile(path):
            return
        if IS_WIN:
            ext = os.path.splitext(path.lower())[1]
            if ext not in self.WIN_RUN:
                self.errorMessage.emit("This file isn't a program or script")
                return
            wp = path.replace("/", "\\")
            line = subprocess.list2cmdline(self.WIN_RUN[ext] + [wp])
            folder = os.path.dirname(wp)
            # cmd /k keeps the window open afterwards so the output can be read
            subprocess.Popen(["cmd", "/c", "start", "", "cmd", "/k", line], cwd=folder, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return
        folder = os.path.dirname(path)
        ext = os.path.splitext(path.lower())[1]
        if os.access(path, os.X_OK):
            prog = [path]
        elif ext in self.RUN_EXT and shutil.which(self.RUN_EXT[ext][0]):
            prog = self.RUN_EXT[ext] + [path]
        elif path.lower().endswith(".appimage"):
            try:                                         # AppImages have to be executable to run
                os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
            except OSError as ex:
                self.errorMessage.emit(f"Can't make it executable: {ex.strerror or ex}")
                return
            prog = [path]
        else:
            self.errorMessage.emit("This file isn't a program or script")
            return
        line = " ".join(shlex.quote(p) for p in prog)
        shell = os.environ.get("SHELL") or "/bin/bash"
        # run it, then leave an interactive shell in that folder (works the same in every terminal)
        wrapped = ["bash", "-c", line + '; echo; echo "[exited with code $?]"; exec ' + shlex.quote(shell)]
        for term, args in (("konsole", ["--workdir", folder, "-e"]), ("kitty", ["--directory", folder]),
                           ("alacritty", ["--working-directory", folder, "-e"]), ("foot", ["-D", folder]),
                           ("gnome-terminal", ["--working-directory", folder, "--"]), ("xterm", ["-e"])):
            if shutil.which(term):
                QProcess.startDetached(term, args + wrapped, folder)
                return
        self.errorMessage.emit("No terminal emulator found")

    @Slot(str)
    def openInDolphin(self, path):
        """Open in the system's own file manager: File Explorer on Windows, Dolphin on KDE."""
        if IS_WIN:
            if path == "remote:/" or path.startswith("network:"):
                target = "shell:NetworkPlacesFolder"
            else:
                target = path.replace("/", "\\")
            QProcess.startDetached("explorer.exe", [target])
            return
        if shutil.which("dolphin"):
            QProcess.startDetached("dolphin", [path])
        else:
            self.errorMessage.emit("Dolphin is not installed")

    def _has_kdeconnect(self):
        return bool(shutil.which("kdeconnect-handler"))
    hasKdeConnect = Property(bool, _has_kdeconnect, constant=True)

    @Slot(str)
    def shareKdeConnect(self, path):
        QProcess.startDetached("kdeconnect-handler", [QUrl.fromLocalFile(path).toString()])

    @Slot(str)
    def showInFolder(self, path):
        parent = os.path.dirname(path.rstrip("/"))
        self.navigate(parent)
        self.files.selectPath(path)

    # ---------------- properties dialog
    @Slot(str, result="QVariantMap")
    def properties(self, path):
        e = self.make_entry(path)
        if not e:
            return {}
        try:
            st = os.lstat(path)
        except OSError:
            return e
        d = dict(e)
        d["fullPath"] = path
        d["permissions"] = stat.filemode(st.st_mode)
        try:
            import pwd, grp
            d["owner"] = f"{pwd.getpwuid(st.st_uid).pw_name}:{grp.getgrgid(st.st_gid).gr_name}"
        except Exception:
            d["owner"] = f"{st.st_uid}:{st.st_gid}"
        d["accessedText"] = nice_date(st.st_atime)
        bt = QFileInfo(path).birthTime()
        d["createdText"] = nice_date(bt.toSecsSinceEpoch()) if bt.isValid() else "—"
        d["isLink"] = os.path.islink(path)
        d["linkTarget"] = os.readlink(path) if d["isLink"] else ""
        d["sizeLong"] = f"{human_size(st.st_size)} ({st.st_size:,} bytes)" if not e["isDir"] else "Calculating…"
        d["writable"] = os.access(path, os.W_OK)
        d["executable"] = bool(st.st_mode & stat.S_IXUSR) and not e["isDir"]
        if e["isDir"]:
            threading.Thread(target=self._size_worker, args=(path,), daemon=True).start()
        return d

    def _size_worker(self, path):
        total, files, dirs = 0, 0, 0
        for root, ds, fs in os.walk(path, onerror=lambda e: None):
            dirs += len(ds)
            for f in fs:
                try:
                    total += os.lstat(os.path.join(root, f)).st_size
                    files += 1
                except OSError:
                    pass
        self._sizeDone.emit(path, f"{human_size(total)} ({total:,} bytes) — {files:,} files, {dirs:,} folders")

    @Slot(str, bool)
    def setExecutable(self, path, on):
        try:
            m = os.stat(path).st_mode
            os.chmod(path, m | 0o111 if on else m & ~0o111)
        except OSError as ex:
            self.errorMessage.emit(ex.strerror or str(ex))

    # ---------------- network
    def _virtual(self, name, path, icon, comment):
        return {"name": name, "path": path, "url": "", "isDir": True, "size": 0, "sizeText": "",
                "modified": 0, "modifiedText": "", "relTime": "", "iconName": icon, "isImage": False,
                "isVideo": False, "mime": "inode/directory", "mimeComment": comment, "origPath": "",
                "hidden": False, "isArchive": False, "thumb": "", "isPdf": False}

    def _remote_root_for(self, loc):
        for root in self._remote_roots:
            if loc == root or loc.startswith(root + "/"):
                return root
        return None

    def _load_network(self, loc):
        gen = self._search_gen
        if loc == "network:":
            entries = []
            for p in self.state["netPlaces"]:
                entries.append(self._virtual(re.sub(r"^\w+://([^@/]*@)?", "", p).strip("/"), p, "folder-remote",
                                             "Saved server"))
            for local, url in self._remote_roots.items():
                if url not in self.state["netPlaces"] and os.path.isdir(local):
                    e = self.make_entry(local)
                    if e:
                        e["name"] = re.sub(r"^\w+://([^@/]*@)?", "", url).strip("/")
                        e["iconName"], e["mimeComment"] = "folder-remote", "Connected share"
                        entries.append(e)
            for d in self._network:
                e = self.make_entry(d["path"])
                if e:
                    e["name"], e["iconName"], e["mimeComment"] = d["name"], "network-server", "Mounted share"
                    entries.append(e)
            gvfs = f"/run/user/{UID}/gvfs"
            try:
                for de in os.scandir(gvfs):
                    e = self.make_entry(de.path)
                    if e:
                        e["iconName"], e["mimeComment"] = "network-server", "GNOME share"
                        entries.append(e)
            except OSError:
                pass
            worker = self._discover_worker
            args = (gen,)
        else:
            entries = []
            worker = self._shares_worker
            args = (gen, loc[8:])
        self._searching = True
        self.busyChanged.emit()
        threading.Thread(target=worker, args=args, daemon=True).start()
        return entries

    def _discover_worker(self, gen):
        out = []
        for h in discover_hosts():
            if h["scheme"] == "smb":
                out.append(self._virtual(h["name"], "network:smb://" + h["host"], "network-server",
                                         "Windows share (SMB) · " + h["addr"]))
            else:
                out.append(self._virtual(h["name"] + " (SFTP)", "sftp://" + h["host"] + "/",
                                         "network-server", "SSH / SFTP · " + h["addr"]))
        self._netBatch.emit(gen, {"entries": out})

    def _shares_worker(self, gen, url):
        m = re.match(r"^smb://([^/]+)", url)
        if not m:
            self._netBatch.emit(gen, {"entries": [], "error": "Unsupported address"})
            return
        host = m.group(1)
        shares, err = smb_shares(host)
        entries = [self._virtual(n, f"smb://{host}/{n}", "folder-remote", "Shared folder") for n in shares or []]
        self._netBatch.emit(gen, {"entries": entries, "error": err if shares is None else ""})

    def _on_net_batch(self, gen, res):
        if gen != self._search_gen:
            return
        known = {e["path"] for e in self.files._all}
        new = [e for e in res.get("entries", []) if e["path"] not in known]
        if new:
            self.files.append_entries(new)
        if res.get("error"):
            self.errorMessage.emit(res["error"])
        self._searching = False
        self.busyChanged.emit()

    def _open_remote(self, url, remember=False):
        if self._connecting:
            self.errorMessage.emit("Still connecting to another server")
            return
        self._connecting = "Connecting to " + re.sub(r"^\w+://([^@/]*@)?", "", url).split("/")[0] + "…"
        self.busyChanged.emit()

        def work():
            path, err = kiofuse_mount(url)
            self._remoteReady.emit(url if not remember else "remember:" + url, path or "", err or "")
        threading.Thread(target=work, daemon=True).start()

    def _on_remote_ready(self, url, path, err):
        remember = url.startswith("remember:")
        url = url[9:] if remember else url
        self._connecting = ""
        self.busyChanged.emit()
        if not path:
            self.errorMessage.emit(err or "Couldn't connect")
            return
        clean = strip_password(url)
        self._remote_roots[path.rstrip("/")] = clean
        if remember and clean not in self.state["netPlaces"]:
            self.state["netPlaces"].append(clean)
            self._save_state()
            self.devicesChanged.emit()
        self.navigate(path)

    @Slot(str, str, str, bool)
    def connectServer(self, address, user, password, remember):
        address = address.strip()
        if not address:
            return
        if "://" not in address:
            address = "smb://" + address.lstrip("/\\").replace("\\", "/")
        if not REMOTE_RE.match(address):
            self.errorMessage.emit("Use an address like smb://server/share or sftp://user@server/")
            return
        if user.strip():
            from urllib.parse import quote
            scheme, rest = address.split("://", 1)
            rest = rest.split("@", 1)[-1]
            cred = quote(user.strip(), safe="") + (":" + quote(password, safe="") if password else "")
            address = f"{scheme}://{cred}@{rest}"
        self._open_remote(address, remember)

    @Slot(str)
    def forgetServer(self, url):
        self._sync_state()
        if url in self.state["netPlaces"]:
            self.state["netPlaces"].remove(url)
            self._save_state()
            self.devicesChanged.emit()
            if self._location == "network:":
                self._load(keep=False)

    @Slot(str, result=bool)
    def isSavedServer(self, url):
        return url in self.state["netPlaces"]

    @Slot(str)
    def saveServer(self, url):
        self._sync_state()
        url = strip_password(url)
        if url and url not in self.state["netPlaces"]:
            self.state["netPlaces"].append(url)
            self._save_state()
            self.devicesChanged.emit()
            self.infoMessage.emit("Server saved")

    def _get_remote_url(self):
        root = self._remote_root_for(self._location)
        if not root:
            return ""
        return self._remote_roots[root] + self._location[len(root):]
    remoteUrl = Property(str, _get_remote_url, notify=locationChanged)

    # ---------------- settings / theme
    def _get_cfg(self):
        return dict(self.state["cfg"])
    cfg = Property("QVariantMap", _get_cfg, notify=cfgChanged)

    def _get_theme(self):
        return self._theme
    theme = Property("QVariantMap", _get_theme, notify=cfgChanged)

    def _get_theme_list(self):
        out = []
        for n, t in THEMES.items():
            out.append({"name": n, "bg": t["bg"], "sidebar": t["sidebar"], "card": t["card"],
                        "text": t["text"], "sub": t["sub"]})
        return out
    themeList = Property("QVariantList", _get_theme_list, constant=True)

    def _get_accents(self):
        return ACCENTS
    accents = Property("QVariantList", _get_accents, constant=True)

    @Slot(str, "QVariant")
    def setCfg(self, key, value):
        self._sync_state()
        cfg = self.state["cfg"]
        if key not in DEFAULT_CFG:
            return
        default = DEFAULT_CFG[key]
        if hasattr(value, "toVariant"):      # a JS array/object from QML arrives as QJSValue
            value = value.toVariant()
        if isinstance(default, dict):
            value = {str(k): str(v or "") for k, v in dict(value or {}).items()}
        elif isinstance(default, list):
            value = [str(x) for x in (value or [])]
        elif isinstance(default, bool):
            value = bool(value)
        elif isinstance(default, int):
            try:
                value = int(round(float(value)))
            except (TypeError, ValueError):
                return
        else:
            value = "" if value is None else str(value)
        if cfg.get(key) == value:
            return
        cfg[key] = value
        self._dirty.add("cfg:" + key)
        if key in ("theme", "accent", "accentSystem"):
            self._theme = build_theme(cfg["theme"], self._accent())
        if key == "foldersFirst":
            self.files.folders_first = value
            self.files.resort()
        if key == "sbUnmounted":
            self._scan_devices()
        if key in ("viewMode", "zoom", "perFolderView", "inheritView"):
            self._apply_view(resort=key in ("perFolderView", "inheritView"))
        if key == "updateRepo":
            self._upd_state, self._upd_info = "idle", {}
            self.updateChanged.emit()
        self._save_timer.start()
        self.cfgChanged.emit()

    # ---- top bar buttons: two zones, "left" (above the sidebar) and "right" (after the address bar)
    def _zone_key(self, zone):
        return "toolbarLeft" if zone == "left" else "toolbar"

    def _zone(self, zone):
        return list(self.state["cfg"].get(self._zone_key(zone)) or [])

    def _set_zone(self, zone, items):
        self._sync_state()
        self.state["cfg"][self._zone_key(zone)] = items
        self._save_state()
        self.cfgChanged.emit()

    @Slot(str, str)
    def toolbarAdd(self, zone, action_id):
        if not action_id or action_id in self._zone("left") + self._zone("right"):
            return
        self._set_zone(zone, self._zone(zone) + [action_id])

    @Slot(str, int)
    def toolbarRemove(self, zone, index):
        items = self._zone(zone)
        if 0 <= index < len(items):
            items.pop(index)
            self._set_zone(zone, items)

    @Slot(str, int, int)
    def toolbarMove(self, zone, index, delta):
        """Move a button left (-1) or right (+1); past either end it jumps to the other zone."""
        items = self._zone(zone)
        if not 0 <= index < len(items):
            return
        j = index + delta
        if zone == "left" and j >= len(items):
            item = items.pop(index)
            self._set_zone("left", items)
            self._set_zone("right", [item] + self._zone("right"))
        elif zone == "right" and j < 0:
            item = items.pop(index)
            self._set_zone("right", items)
            self._set_zone("left", self._zone("left") + [item])
        else:
            j = max(0, min(len(items) - 1, j))
            items.insert(j, items.pop(index))
            self._set_zone(zone, items)

    @Slot()
    def resetToolbar(self):
        self._sync_state()
        self.state["cfg"]["toolbarLeft"] = list(DEFAULT_CFG["toolbarLeft"])
        self.state["cfg"]["toolbar"] = list(DEFAULT_CFG["toolbar"])
        self._save_state()
        self.cfgChanged.emit()

    # (older names, kept for anything still calling them)
    @Slot(str)
    def addToolbarButton(self, action_id):
        self.toolbarAdd("right", action_id)

    @Slot(int)
    def removeToolbarButton(self, index):
        self.toolbarRemove("right", index)

    @Slot(int, int)
    def moveToolbarButton(self, index, delta):
        self.toolbarMove("right", index, delta)

    @Slot(int, int, bool)
    def saveWindow(self, w, h, maximized):
        self._sync_state()
        cfg = self.state["cfg"]
        cfg["maximized"] = bool(maximized)
        if not maximized:
            cfg["winW"], cfg["winH"] = int(w), int(h)
        self._save_state()

    @Slot()
    def resetSettings(self):
        self._sync_state()
        keep = {k: self.state["cfg"].get(k) for k in ("winW", "winH", "maximized", "lastLocation", "lastTabs", "lastTab")}
        self.state["cfg"] = dict(DEFAULT_CFG, **keep)
        self._theme = build_theme(DEFAULT_CFG["theme"], DEFAULT_CFG["accent"])
        self.files.folders_first = True
        self.files.resort()
        self._save_state()
        self.cfgChanged.emit()

    # ---------------- pinned folders
    def _get_pinned(self):
        out = []
        for p in self.state["places"]:
            path = p.get("path", "")
            ok = path == "trash:" or os.path.isdir(path)
            out.append({"name": p.get("name") or os.path.basename(path.rstrip("/")) or path, "path": path,
                        "kind": place_kind(path), "icon": self._folder_icon(path) if is_local(path) else "user-trash",
                        "missing": not ok, "color": p.get("color", "")})
        return out
    pinned = Property("QVariantList", _get_pinned, notify=pinnedChanged)   # the editable "Places" list

    def _places_changed(self):
        self._save_state()
        self.pinnedChanged.emit()

    @Slot("QVariantList")
    def pinPaths(self, items):
        self._sync_state()
        places = self.state["places"]
        have = {p["path"] for p in places}
        added = 0
        for u in items:
            p = QUrl(u).toLocalFile() if str(u).startswith("file:") else str(u)
            p = np(p)
            p = p if is_root(p) else (p.rstrip("/") or "/")
            if os.path.isdir(p) and p not in have:
                at = next((i for i, x in enumerate(places) if x["path"] == "trash:"), len(places))
                places.insert(at, {"path": p, "name": os.path.basename(p) or p})
                have.add(p)
                added += 1
        if added:
            self._places_changed()
        elif items:
            self.infoMessage.emit("Only folders can be added to Places")

    @Slot(str)
    def unpin(self, path):
        self._sync_state()
        before = len(self.state["places"])
        self.state["places"] = [p for p in self.state["places"] if p["path"] != path]
        if len(self.state["places"]) != before:
            self._places_changed()

    @Slot(str, int)
    def movePin(self, path, delta):
        self._sync_state()
        lst = self.state["places"]
        i = next((k for k, p in enumerate(lst) if p["path"] == path), -1)
        if i >= 0:
            j = max(0, min(len(lst) - 1, i + delta))
            lst.insert(j, lst.pop(i))
            self._places_changed()

    @Slot(str, str)
    def renamePlace(self, path, name):
        self._sync_state()
        name = name.strip()
        for p in self.state["places"]:
            if p["path"] == path and name and p.get("name") != name:
                p["name"] = name
                self._places_changed()
                return

    @Slot(str, str)
    def setPlaceColor(self, path, color):
        """Give a place's sidebar icon a colour ("" puts the usual colour back)."""
        self._sync_state()
        color = color.strip().lower()
        if color and not re.fullmatch(r"#[0-9a-f]{6}", color):
            return
        for p in self.state["places"]:
            if p["path"] == path and p.get("color", "") != color:
                if color:
                    p["color"] = color
                else:
                    p.pop("color", None)
                self._places_changed()
                return

    def _folder_colours(self):
        return FOLDER_COLOURS
    folderColours = Property("QVariantList", _folder_colours, constant=True)

    @Slot()
    def resetPlaces(self):
        self._sync_state()
        self.state["places"] = default_places()
        self._places_changed()

    @Slot(str, result=bool)
    def isPinned(self, path):
        return any(p["path"] == path for p in self.state["places"])

    # ---------------- remote section
    def _get_remote_places(self):
        out = []
        for url in self.state["netPlaces"]:
            out.append({"name": re.sub(r"^\w+://([^@/]*@)?", "", url).strip("/"), "path": url, "kind": "server"})
        for d in self._network:
            out.append({"name": d["name"], "path": d["path"], "kind": "mount", "device": d.get("device", "")})
        return out
    remotePlaces = Property("QVariantList", _get_remote_places, notify=devicesChanged)

    # ---------------- drag & drop targets
    def _paths_from(self, urls):
        out = []
        for u in urls:
            u = str(u).strip()
            if not u:
                continue
            p = QUrl(u).toLocalFile() if u.startswith("file:") else u
            if p and os.path.lexists(p):
                out.append(p)
        return out

    # ---- drops of files that aren't files yet (Outlook emails and attachments, items from
    # other apps): Windows passes a list of names (FileGroupDescriptorW) instead of paths
    @staticmethod
    def _descriptor_names(data):
        data = bytes(data or b"")
        if len(data) < 4:
            return []
        count = int.from_bytes(data[:4], "little")
        names = []
        for i in range(min(count, 500)):
            off = 4 + i * 592 + 72
            raw = data[off:off + 520]
            if len(raw) < 2:
                break
            name = raw.decode("utf-16-le", "ignore").split("\0", 1)[0]
            name = os.path.basename(name.replace("\\", "/")) if name else ""
            if name:
                names.append(re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "file")
        return names

    @Slot("QVariantList", "QByteArray", "QByteArray", str)
    def dropVirtual(self, formats, descriptor, contents, dest):
        dest = QUrl(dest).toLocalFile() if str(dest).startswith("file:") else str(dest)
        if not dest or not os.path.isdir(dest):
            self.errorMessage.emit("Can't drop files here")
            return
        names = self._descriptor_names(descriptor.data() if hasattr(descriptor, "data") else descriptor)
        if not names:
            self.errorMessage.emit("Nothing that can be saved as a file was dropped")
            return
        tmp = tempfile.mkdtemp(prefix="harbour-drop-")
        fmts = " ".join(str(f) for f in formats)
        from_outlook = "RenPrivate" in fmts or "Outlook" in fmts
        if from_outlook and IS_WIN:
            self._save_from_outlook(names, tmp, dest)
            return
        body = bytes(contents.data() if hasattr(contents, "data") else (contents or b""))
        if len(names) == 1 and body:
            path = os.path.join(tmp, names[0])
            with open(path, "wb") as f:
                f.write(body)
            self._start_op("move", [np(path)], dest)
            return
        self.errorMessage.emit("The app these came from doesn't hand them over as files. Save them to a folder there first")

    @Slot()
    def prepareOutlook(self):
        """Something from Outlook is being dragged over a window: make sure the helper is up."""
        if IS_WIN:
            outlook_helper().ensure()

    def _save_from_outlook(self, names, tmp, dest):
        """Ask the running (classic) Outlook to save what's being dragged — the selected emails
        as .msg files, or the attachments by name — then move them in like any other drop."""
        h = outlook_helper()
        warm = h.running()
        t0 = time.monotonic()
        self.infoMessage.emit("Getting " + (names[0] if len(names) == 1 else f"{len(names)} items") + " from Outlook…")

        def done(code, msg):
            self.dragLog(f"Outlook drop of {len(names)} item(s): {time.monotonic() - t0:.1f} s, helper "
                         f"{'was ready' if warm else 'had to start'}, code {code} {msg}")
            got = [np(os.path.join(tmp, n)) for n in sorted(os.listdir(tmp))] if os.path.isdir(tmp) else []
            if got:
                self._start_op("move", got, dest)
            if code != 0 or not got:
                self.errorMessage.emit("Outlook didn't hand over the files" + (f": {msg}" if msg else "")
                                       + ". (The new Outlook app can't do this; drag from classic Outlook or save them first.)")
        h.request(tmp, names, done)

    @Slot(str, str, str)
    def extractFromArk(self, service, obj_path, dest):
        """Files dragged out of Ark: tell Ark where they were dropped and it extracts them there
        (the same way Dolphin does it)."""
        dest = QUrl(dest).toLocalFile() if str(dest).startswith("file:") else str(dest)
        service, obj_path = (service or "").strip(), (obj_path or "").strip()
        if not service or not obj_path or not os.path.isdir(dest):
            self.errorMessage.emit("Can't drop files here")
            return
        before = set(os.listdir(dest))
        tool = shutil.which("gdbus")
        if tool:
            args = ["call", "--session", "--dest", service, "--object-path", obj_path,
                    "--method", "org.kde.ark.DndExtract.extractSelectedFilesTo", dest]
        else:
            tool = shutil.which("qdbus6") or shutil.which("qdbus")
            args = [service, obj_path, "org.kde.ark.DndExtract.extractSelectedFilesTo", dest]
        if not tool:
            self.errorMessage.emit("Can't talk to Ark (gdbus or qdbus is missing)")
            return
        proc = QProcess(self)
        self._procs.append(proc)

        def done(code, _status):
            self._procs.remove(proc)
            err = bytes(proc.readAllStandardError().data()).decode("utf-8", "ignore").strip()
            if code != 0:
                self.errorMessage.emit("Ark didn't extract the files" + (f": {err.splitlines()[-1]}" if err else ""))
                return
            self._load(keep=True)
            new = [np(os.path.join(dest, n)) for n in sorted(set(os.listdir(dest)) - before)]
            if new:
                self._select_new(new)
        proc.finished.connect(done)
        proc.start(tool, args)

    @Slot("QVariantList", str, str)
    def dropUrlsTo(self, urls, dest, mode):
        srcs = self._paths_from(urls)
        self.dragLog(f"drop to {dest} as {mode}: {len(srcs)} of {len(urls or [])} item(s) found")
        if not srcs:
            self.errorMessage.emit("The dropped items couldn't be found")
            return
        if not dest or not os.path.isdir(dest):
            self.errorMessage.emit("Can't drop files here")
            return
        trashed = [p for p in srcs if in_trash(p)]
        if trashed:   # dragged out of the Trash: restore them here
            self._start_op("restore_to", trashed, dest)
            return
        if mode == "auto":
            try:
                same = os.stat(srcs[0]).st_dev == os.stat(dest).st_dev
            except OSError:
                same = False
            mode = "move" if same else "copy"
        if mode not in ("copy", "move", "link"):
            return
        same_dir = lambda p: os.path.normcase(os.path.dirname(os.path.abspath(p))) == os.path.normcase(os.path.abspath(dest))
        srcs = [p for p in srcs if not (mode == "move" and same_dir(p))]
        if srcs:
            self._start_op(mode, srcs, dest)

    @Slot("QVariantList", str, result=bool)
    def isNoopDrop(self, urls, dest):
        srcs = self._paths_from(urls)
        d = os.path.abspath(dest or "")
        return bool(srcs) and all(os.path.dirname(os.path.abspath(p)) == d or os.path.abspath(p) == d for p in srcs)

    @Slot("QVariantList")
    def trashPaths(self, urls):
        self._trash_or_ask([p for p in self._paths_from(urls) if not in_trash(p)])

    @Slot("QVariantList", result=bool)
    def fromTrash(self, urls):
        return any(in_trash(p) for p in self._paths_from(urls))

    @Slot(str)
    def restoreSelectedTo(self, folder):
        dest = QUrl(folder).toLocalFile() if folder.startswith("file:") else folder
        paths = [p for p in self.files.selectedPaths() if in_trash(p)]
        if paths and os.path.isdir(dest):
            self._start_op("restore_to", paths, dest)

    @Slot("QVariantList", str)
    def tagPaths(self, urls, tag):
        self._sync_state()
        paths = self._paths_from(urls)
        for p in paths:
            cur = list(self._file_tags(p))
            if tag not in cur:
                cur.append(tag)
                self.state["tagged"][p] = cur
                try:
                    os.setxattr(p, "user.xdg.tags", ",".join(cur).encode())
                except (OSError, AttributeError):
                    pass
        if paths:
            self._save_state()
            self.files.refresh_decorations()
            self._update_details()
            self.infoMessage.emit(f"Tagged {len(paths)} item{'s' if len(paths) != 1 else ''} “{tag}”")

    # ---------------- mounting
    def _run_udisks(self, args, on_ok, fail_msg):
        if not shutil.which("udisksctl"):
            self.errorMessage.emit("udisksctl not found (install udisks2)")
            return
        p = QProcess(self)
        self._procs.append(p)

        def done(code, _status):
            out = qba_str(p.readAllStandardOutput()).strip()
            err = qba_str(p.readAllStandardError()).strip()
            if p in self._procs:
                self._procs.remove(p)
            if code == 0:
                on_ok(out)
            else:
                self.errorMessage.emit((err.splitlines()[-1] if err else fail_msg)[:200])
            self._scan_devices()
        p.finished.connect(done)
        p.start("udisksctl", args)

    @Slot(str)
    def mountDevice(self, dev):
        def ok(out):
            m = re.search(r" at (/.*?)\.?$", out)
            self._scan_devices()
            if m and os.path.isdir(m.group(1)):
                self.navigate(m.group(1))
        self.infoMessage.emit("Mounting…")
        self._run_udisks(["mount", "-b", dev], ok, "Mount failed")

    @Slot(str, str, bool)
    def unmountDevice(self, dev, mountpoint, power_off):
        if IS_WIN:
            if self._location == mountpoint or self._location.startswith(mountpoint):
                self.navigate(HOME)
            self._clear_watches()
            drive = mountpoint[:2] + "\\"
            ps = ("(New-Object -ComObject Shell.Application).Namespace(17).ParseName('" + drive +
                  "').InvokeVerb('Eject')")
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.infoMessage.emit("Ejecting " + mountpoint[:2] + " — wait for Windows to say it's safe to remove")
            QTimer.singleShot(2500, self._scan_devices)
            return
        if mountpoint and mountpoint != "/" and (self._location == mountpoint or self._location.startswith(mountpoint + "/")):
            self.navigate(HOME)
        self._clear_watches()

        def ok(_out):
            if power_off:
                QProcess.startDetached("udisksctl", ["power-off", "-b", dev])
                self.infoMessage.emit("Safe to remove")
            else:
                self.infoMessage.emit("Unmounted")
            if is_local(self._location):
                self.watcher.addPath(self._location)
        self._run_udisks(["unmount", "-b", dev], ok, "Unmount failed — is something still using it?")

    # ---------------- updates (GitHub releases)
    def _get_upd_state(self):
        return self._upd_state
    updateState = Property(str, _get_upd_state, notify=updateChanged)

    def _get_upd_info(self):
        return self._upd_info
    updateInfo = Property("QVariantMap", _get_upd_info, notify=updateChanged)

    def _get_upd_progress(self):
        return self._upd_progress
    updateProgress = Property(float, _get_upd_progress, notify=updateChanged)

    def _get_app_icon(self):
        return QUrl.fromLocalFile(os.path.join(self._get_app_dir(), APP_ID + ".svg")).toString()
    appIcon = Property(str, _get_app_icon, constant=True)

    def _get_app_dir(self):
        return APP_DIR
    appDir = Property(str, _get_app_dir, constant=True)

    def _is_windows(self):
        return IS_WIN
    isWindows = Property(bool, _is_windows, constant=True)

    windowsDefaultChanged = Signal()
    customActionsChanged = Signal()
    _drivesScanned = Signal(object)

    # ---------------- right-click actions: from apps, and the user's own
    def _custom_for(self, paths):
        out = []
        for a in self.state.get("customActions", []):
            target, exts = a.get("target", "both"), [e.strip().lower().lstrip(".") for e in a.get("exts", "").split(",") if e.strip()]
            ok = True
            for p in paths:
                isdir = os.path.isdir(p)
                if (target == "files" and isdir) or (target == "folders" and not isdir):
                    ok = False
                elif exts and not isdir and os.path.splitext(p)[1].lower().lstrip(".") not in exts:
                    ok = False
                if not ok:
                    break
            if ok:
                out.append({"id": a["id"], "name": a.get("name") or "Untitled", "icon": "", "custom": True})
        return out

    def _app_actions_for(self, paths):
        if not paths:
            return []
        if IS_WIN:
            shell = self._win_menu_actions(paths)
            if shell is not None:
                return shell
            common = None
            for p in paths:
                vs = {v["id"]: v for v in win_shell_verbs(p, os.path.isdir(p))}
                common = vs if common is None else {k: v for k, v in common.items() if k in vs}
            return sorted((common or {}).values(), key=lambda v: v["name"].lower())
        info = []
        for p in paths:
            isdir = os.path.isdir(p)
            if isdir:
                names = ["inode/directory"]
            else:
                mt = self.mdb.mimeTypeForFile(p)
                names = [mt.name()] + list(mt.allAncestors())
            info.append((names, isdir))
        n = len(paths)
        out = []
        for it in kde_service_menus():
            if it["min"] and n < it["min"] or it["max"] and n > it["max"]:
                continue
            if all(mime_matches(it["mimes"], names, isdir) for names, isdir in info):
                out.append(it)
        return sorted(out, key=lambda v: ((v["group"] or "").lower(), v["name"].lower()))

    def _win_hwnd(self):
        """The window's handle for Windows dialogs, 0 if it has no real one (off-screen self-test)."""
        try:
            import ctypes
            h = int(self.window.winId()) if self.window is not None else 0
            return h if h and ctypes.windll.user32.IsWindow(ctypes.c_void_p(h)) else 0
        except Exception:
            return 0

    def _open_win_menu(self, paths):
        """The Windows right-click menu for items that share a folder (None if they don't, or it fails)."""
        if not paths or len({os.path.normcase(os.path.dirname(os.path.abspath(p))) for p in paths}) != 1:
            return None
        try:
            here = os.path.normcase(os.path.abspath(paths[0])) == os.path.normcase(os.path.abspath(self.location or "."))
            return WinShellMenu(paths, self._win_hwnd(), paths[0] if here else "")
        except Exception as ex:
            print(f"Windows menu: {ex}", file=sys.stderr)
            return None

    def _win_menu_actions(self, paths):
        """Everything in the Windows right-click menu ("Show more options"), as More Options entries."""
        key = tuple(paths)
        hit = getattr(self, "_win_menu_cache", None)
        if hit and hit[0] == key and time.monotonic() - hit[1] < 5:
            return hit[2]
        m = self._open_win_menu(paths)
        if m is None:
            return None
        try:
            out, seen = [], {}
            entries = m.items()
            by_verb = {v["verb"]: v["app"] for v in win_shell_verbs(paths[0], os.path.isdir(paths[0]))}
            for trail, cid in entries:
                label = " › ".join(trail)
                # entries can share a name (New+ templates that only differ in their type): each has its own id
                nth = seen[label] = seen.get(label, 0) + 1
                verb = m.verbs.get(cid, "")
                out.append({"id": "shell:" + label + (f"\t{nth}" if nth > 1 else ""), "name": trail[-1], "group": " › ".join(trail[:-1]), "icon": m.icons.get(cid, ""),
                            "menuIcons": [m.icons.get(tuple(trail[:k]), "") for k in range(1, len(trail))],
                            "verb": verb, "app": "Windows" if verb in _WIN_MENU_OWN_VERBS else by_verb.get(verb, "")})
        except Exception as ex:
            print(f"Windows menu: {ex}", file=sys.stderr)
            out = None
        finally:
            m.close()
        self._win_menu_cache = (key, time.monotonic(), out)
        return out

    def _run_win_menu(self, label, paths):
        m = self._open_win_menu(paths)
        if m is None:
            self.errorMessage.emit("Windows couldn't make a menu for these items")
            return
        label, _, nth = label.partition("\t")
        same = [c for t, c in m.items() if " › ".join(t) == label]
        cid = same[int(nth or 1) - 1] if len(same) >= int(nth or 1) else None
        if cid is None:
            m.close()
            self.errorMessage.emit("That option isn't in the Windows menu for these items any more")
            return
        try:
            folder = paths[0] if os.path.isdir(paths[0]) and len(paths) == 1 else os.path.dirname(paths[0])
            m.invoke(cid, folder)
        finally:
            # some extensions finish in the background with the menu they came from: keep the last one
            old = getattr(self, "_win_menu_last", None)
            self._win_menu_last = m
            if old is not None:
                old.close()
        self._win_menu_cache = None

    @Slot("QVariantList", result="QVariantList")
    def contextActions(self, paths):
        """Everything for More Options: your own actions first, then the ones apps added."""
        paths = [np(str(p)) for p in (paths.toVariant() if hasattr(paths, "toVariant") else paths) if is_local(str(p))]
        if not paths:
            return []
        pinned = set(self.state["cfg"].get("ctxPinned", []))
        out = self._custom_for(paths)
        for a in self._app_actions_for(paths):
            label = (a["group"] + " › " + a["name"]) if a.get("group") else a["name"]
            out.append({"id": a["id"], "name": label, "icon": a.get("icon", ""), "custom": False,
                        "label": a["name"], "group": a.get("group", ""), "app": a.get("app", ""),
                        "appIcon": a.get("appIcon", ""), "verb": a.get("verb", ""), "menuIcons": a.get("menuIcons")})
        for a in out:
            a["pinned"] = a["id"] in pinned
        return out

    @Slot("QVariantList", result="QVariantMap")
    def actionMenus(self, actions):
        """contextActions as menus with a submenu per app (see action_tree): "main" has the submenus that are in
        the main menu, "more" what More Options shows, "all" everything, to choose from."""
        actions = actions.toVariant() if hasattr(actions, "toVariant") else list(actions)
        pinned = set(self.state["cfg"].get("ctxPinned", []))
        main, more = split_action_tree(actions, pinned)
        everything = action_tree(actions)
        for n in everything:
            if "items" in n:
                n["pinned"] = n["id"] in pinned
        return {"main": main, "more": more, "all": everything}

    @Slot(str, "QVariantList")
    def runContextAction(self, action_id, paths):
        paths = [np(str(p)) for p in (paths.toVariant() if hasattr(paths, "toVariant") else paths) if is_local(str(p))]
        if not paths:
            return
        try:
            if action_id.startswith("custom:"):
                a = next((x for x in self.state.get("customActions", []) if x["id"] == action_id), None)
                if a:
                    self._run_custom(a, paths)
                return
            if IS_WIN and action_id.startswith("shell:"):
                self._run_win_menu(action_id[6:], paths)
                return
            if IS_WIN:
                for p in paths:
                    v = next((x for x in win_shell_verbs(p, os.path.isdir(p)) if x["id"] == action_id), None)
                    if v:
                        win_run_verb(v["exec"], p)
                return
            it = next((x for x in kde_service_menus() if x["id"] == action_id), None)
            if not it:
                self.errorMessage.emit("That action isn't installed any more")
                return
            folder = paths[0] if os.path.isdir(paths[0]) else os.path.dirname(paths[0])
            for cmd in expand_exec(it["exec"], paths):
                QProcess.startDetached(cmd[0], cmd[1:], folder)
        except Exception as ex:
            self.errorMessage.emit(f"Couldn't run it: {ex}")

    def _run_custom(self, a, paths):
        cmd = a.get("command", "").strip()
        if not cmd:
            return
        q = (lambda p: '"' + p.replace("/", "\\") + '"') if IS_WIN else shlex.quote
        per_item = "{paths}" not in cmd
        groups = [[p] for p in paths] if per_item else [paths]
        for g in groups:
            first = g[0]
            folder = first if os.path.isdir(first) else os.path.dirname(first)
            line = (cmd.replace("{paths}", " ".join(q(p) for p in g)).replace("{path}", q(first))
                    .replace("{name}", q(os.path.basename(first.rstrip("/"))))
                    .replace("{folder}", q(folder)))
            if per_item and not any(t in cmd for t in ("{path}", "{name}", "{folder}")):
                line += " " + q(first)
            if a.get("terminal"):
                self._terminal_line(line, folder)
            elif IS_WIN:
                subprocess.Popen(line, shell=True, cwd=folder.replace("/", "\\"), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            else:
                QProcess.startDetached("bash", ["-c", line], folder)

    def _terminal_line(self, line, folder):
        """Run a command line in a terminal window that stays open afterwards."""
        if IS_WIN:
            subprocess.Popen(["cmd", "/c", "start", "", "cmd", "/k", line], cwd=folder.replace("/", "\\"), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return
        shell = os.environ.get("SHELL") or "/bin/bash"
        wrapped = ["bash", "-c", line + '; echo; echo "[exited with code $?]"; exec ' + shlex.quote(shell)]
        for term, args in (("konsole", ["--workdir", folder, "-e"]), ("kitty", ["--directory", folder]),
                           ("alacritty", ["--working-directory", folder, "-e"]), ("foot", ["-D", folder]),
                           ("gnome-terminal", ["--working-directory", folder, "--"]), ("xterm", ["-e"])):
            if shutil.which(term):
                QProcess.startDetached(term, args + wrapped, folder)
                return
        self.errorMessage.emit("No terminal emulator found")

    @Slot(str, bool)
    def setActionPinned(self, action_id, on):
        cur = [x for x in self.state["cfg"].get("ctxPinned", []) if x != action_id]
        if on:
            cur.append(action_id)
        self.setCfg("ctxPinned", cur)

    def _get_custom_actions(self):
        pinned = set(self.state["cfg"].get("ctxPinned", []))
        return [dict(a, pinned=a["id"] in pinned) for a in self.state.get("customActions", [])]
    customActions = Property("QVariantList", _get_custom_actions, notify=customActionsChanged)

    @Slot("QVariantMap", result=str)
    def saveCustomAction(self, a):
        a = a.toVariant() if hasattr(a, "toVariant") else dict(a)
        self._sync_state()
        name = str(a.get("name", "")).strip()
        command = str(a.get("command", "")).strip()
        if not name or not command:
            self.errorMessage.emit("Give the action a name and a command")
            return ""
        acts = self.state.setdefault("customActions", [])
        aid = str(a.get("id") or "") or "custom:" + str(int(time.time() * 1000))
        item = {"id": aid, "name": name, "command": command, "target": str(a.get("target") or "both"),
                "exts": str(a.get("exts") or ""), "terminal": bool(a.get("terminal"))}
        for i, x in enumerate(acts):
            if x["id"] == aid:
                acts[i] = item
                break
        else:
            acts.append(item)
        self._save_state()
        self.setActionPinned(aid, bool(a.get("pinned")))
        self.customActionsChanged.emit()
        return aid

    @Slot(str)
    def deleteCustomAction(self, aid):
        self._sync_state()
        self.state["customActions"] = [x for x in self.state.get("customActions", []) if x["id"] != aid]
        self._save_state()
        self.setActionPinned(aid, False)
        self.customActionsChanged.emit()

    @Slot(result="QVariantList")
    def installedActions(self):
        """Every app action Harbour knows about, for Settings › Context Menu: a row per submenu (with "count"),
        each followed by its entries (which have its name as "menu"), then the entries without one."""
        pinned = set(self.state["cfg"].get("ctxPinned", []))
        acts, where = {}, {}
        hit = getattr(self, "_installed_cache", None)
        if hit and time.monotonic() - hit[0] < 30:          # flipping a switch doesn't ask Windows again
            acts, where = hit[1:]
        elif IS_WIN:
            sample = os.path.join(CONFIG_DIR, "sample.txt")
            try:
                if not os.path.exists(sample):
                    open(sample, "w").close()
            except OSError:
                pass
            for p, kind in ((np(sample), "files"), (np(HOME), "folders")):
                for a in self._app_actions_for([p]):
                    # the sample's own name is in some entries ("Add to sample.zip"): those only fit that file
                    if "sample" in a["name"]:
                        continue
                    acts.setdefault(a["id"], a)
                    where.setdefault(a["id"], []).append(kind)
            self._installed_cache = (time.monotonic(), acts, where)
        else:
            for a in kde_service_menus():
                acts[a["id"]] = a
                where[a["id"]] = [m.split("/")[-1] for m in a["mimes"][:3]]
                if len(a["mimes"]) > 3:
                    where[a["id"]][-1] += "…"
        out, loose = [], []
        for n in action_tree(list(acts.values())):
            if "items" not in n:
                loose.append(self._settings_row(n, where, pinned, ""))
                continue
            leaves = list(tree_leaves(n["items"]))
            out.append({"id": n["id"], "name": n["name"], "menu": "", "count": len(leaves), "where": "",
                        "pinned": n["id"] in pinned})
            out += [self._settings_row(a, where, pinned, n["name"]) for a in leaves]
        # submenus in the main menu that the samples don't have (made for one kind of file): so they can be taken out
        have = {a["id"] for a in out}
        out += [{"id": i, "name": i[5:], "menu": "", "count": 0, "where": "some kinds of file", "pinned": True}
                for i in sorted(pinned) if i.startswith("menu:") and i not in have]
        return out + sorted(loose, key=lambda a: a["name"].lower())

    @staticmethod
    def _settings_row(a, where, pinned, menu):
        inner = [t for t in (a.get("group") or "").split(" › ")[1:]]
        return {"id": a["id"], "name": " › ".join(inner + [a["name"]]), "menu": menu, "count": 0,
                "where": ", ".join(where.get(a["id"], [])), "pinned": a["id"] in pinned}

    def _get_win_default(self):
        return win_default_state()
    windowsDefault = Property(bool, _get_win_default, notify=windowsDefaultChanged)

    lastStart = 0.0

    def _accent(self):
        cfg = self.state["cfg"]
        if cfg.get("accentSystem"):
            a = system_accent()
            if a:
                return a
        return cfg["accent"]

    def _watch_system_accent(self):
        """Pick up accent changes made in KDE / Windows settings while Harbour is open."""
        self._sys_accent = system_accent()

        def check():
            if not self.state["cfg"].get("accentSystem"):
                return
            a = system_accent()
            if a and a != self._sys_accent:
                self._sys_accent = a
                self._theme = build_theme(self.state["cfg"]["theme"], a)
                self.cfgChanged.emit()
        self._accent_timer = QTimer(self, interval=3000)
        self._accent_timer.timeout.connect(check)
        self._accent_timer.start()

    def _get_system_accent(self):
        return system_accent()
    systemAccent = Property(str, _get_system_accent, notify=cfgChanged)

    def check_windows_default(self):
        """If Harbour is meant to be the default, make sure Windows still points at this copy
        (after an update, a reinstall somewhere else, or something resetting it)."""
        if not FROZEN:
            return
        if not self.state["cfg"].get("winDefault"):
            if not win_default_state():
                return
            self.setCfg("winDefault", True)     # set before this setting existed
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_E_KEY + r"\command") as k:
                ok = os.path.normcase(sys.executable) in os.path.normcase(str(winreg.QueryValueEx(k, "")[0]))
        except OSError:
            ok = False
        if not ok:
            win_set_default(True)
            self.windowsDefaultChanged.emit()
        if not self.state["cfg"].get("winResidentOffered"):
            # made the default before "stay ready" existed: Win+E needs it on new Windows 11, and it
            # makes opening instant, so switch it on once (it can be turned off in Settings)
            self.setCfg("winResidentOffered", True)
            if not self._is_resident():
                self.setResident(True)
        if self._is_resident():
            win_set_run_at_login(True)      # points at this copy, after an update or a move
        self._update_win_e_hook()

    @Slot(bool)
    def setWindowsDefault(self, on):
        self.setCfg("winDefault", bool(on))
        err = win_set_default(on)
        if on and not self._is_resident():
            self.setResident(True)
        self._update_win_e_hook()
        if err:
            self.errorMessage.emit(err)
        else:
            self.infoMessage.emit("Win+E and folders now open in Harbour" if on else "Win+E and folders open in File Explorer again")
        self.windowsDefaultChanged.emit()

    @Slot()
    def checkForUpdates(self):
        self._check_updates(False)

    def _check_updates(self, silent):
        if self._upd_state in ("checking", "downloading"):
            return
        self._upd_silent = silent
        self._upd_state = "checking"
        self.updateChanged.emit()
        repo = self.state["cfg"].get("updateRepo") or DEFAULT_REPO
        threading.Thread(target=self._update_check_worker, args=(repo,), daemon=True).start()

    def _update_check_worker(self, repo):
        """Find the newest version without the rate-limited GitHub API:
        releases/latest redirects to the newest tag, and the raw file on main has APP_VERSION."""
        candidates = []
        # 1) newest release
        try:
            where = final_url(f"https://github.com/{repo}/releases/latest")
            m = re.search(r"/releases/tag/([^/?#]+)$", where)
            if m:
                tag = unquote(m.group(1))
                asset = f"https://github.com/{repo}/releases/download/{tag}/{APP_ID}.zip"
                if FROZEN:
                    asset = f"https://github.com/{repo}/releases/download/{tag}/Harbour-Setup.exe"
                    if not url_exists(asset):
                        asset = ""
                elif not url_exists(asset):
                    asset = f"https://github.com/{repo}/archive/refs/tags/{tag}.zip"
                candidates.append({"version": tag.lstrip("vV"), "notes": "", "published": "",
                                   "url": f"https://github.com/{repo}/releases/tag/{tag}",
                                   "zip": asset, "source": "release", "tag": tag})
        except urllib.error.HTTPError as ex:
            if ex.code == 404:
                self._updResult.emit({"state": "error", "message": f"Couldn't find github.com/{repo} — is the repository public?"})
            else:
                self._updResult.emit({"state": "error", "message": rate_limit_message(ex) or f"GitHub returned an error ({ex.code})"})
            return
        except Exception as ex:
            self._updResult.emit({"state": "error", "message": f"Couldn't reach GitHub: {getattr(ex, 'reason', None) or ex}"})
            return
        # 2) newest code on the main branch (may lag a few minutes behind a push) — not for the
        #    packaged Windows app, which can only take a built installer
        for branch in (() if FROZEN else ("main", "master")):
            try:
                with http_get(f"https://raw.githubusercontent.com/{repo}/{branch}/{APP_ID}.py") as r:
                    head = r.read(8192).decode("utf-8", "ignore")
                m = re.search(r'^APP_VERSION = "([^"]+)"', head, re.M)
                if m:
                    candidates.append({"version": m.group(1), "notes": "", "published": "",
                                       "url": f"https://github.com/{repo}/commits/{branch}",
                                       "zip": f"https://codeload.github.com/{repo}/zip/refs/heads/{branch}",
                                       "source": "branch"})
                break
            except Exception:
                continue
        if not candidates:
            self._updResult.emit({"state": "error", "message": f"No version information found on github.com/{repo}"})
            return
        best = max(candidates, key=lambda c: (ver_tuple(c["version"]), c["source"] == "release"))
        newer = ver_tuple(best["version"]) > ver_tuple(APP_VERSION)
        if newer and best["source"] == "release":
            try:   # release notes are a nice-to-have; one API call, ignored if it fails
                with http_get(f"https://api.github.com/repos/{repo}/releases/tags/{best['tag']}", timeout=8) as r:
                    rel = json.load(r)
                best["notes"] = (rel.get("body") or "").strip()
                best["published"] = (rel.get("published_at") or "")[:10]
            except Exception:
                pass
        best["state"] = "available" if newer else "uptodate"
        self._updResult.emit(best)

    def _on_upd_result(self, info):
        info = dict(info)
        st = info.pop("state", "error")
        if st in ("error", "none") and self._upd_info.get("version") and st == "error" and self._upd_state == "downloading":
            info = dict(self._upd_info, message=info.get("message", ""))
        self._upd_state = st
        self._upd_info = info
        self.updateChanged.emit()
        if st == "available" and self._upd_silent:
            self.infoMessage.emit(f"Harbour {info.get('version')} is available — see Settings › Updates")
        elif st == "installed":
            self.infoMessage.emit("Update installed — restart Harbour to use it")
        elif st == "error" and not self._upd_silent:
            self.errorMessage.emit(info.get("message", "Update failed"))

    def _on_upd_progress(self, frac):
        self._upd_progress = frac
        self.updateChanged.emit()

    @Slot()
    def installUpdate(self):
        if self._upd_state != "available" or not self._upd_info.get("zip"):
            return
        self._upd_state, self._upd_progress, self._upd_silent = "downloading", 0.0, False
        self.updateChanged.emit()
        threading.Thread(target=self._install_worker, args=(self._get_app_dir(), dict(self._upd_info)),
                         daemon=True).start()

    def _install_worker(self, app_dir, info):
        try:
            if FROZEN:
                # download the installer; it runs (quietly) when Harbour restarts
                dest = os.path.join(tempfile.gettempdir(), "Harbour-Setup.exe")
                with http_get(info["zip"], timeout=60) as r, open(dest, "wb") as f:
                    total = int(r.headers.get("Content-Length") or 0)
                    done = 0
                    while True:
                        chunk = r.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        if total:
                            self._updProgress.emit(min(1.0, done / total))
                self._pending_installer = dest
                self._updResult.emit(dict(info, state="installed"))
                return
            if os.path.isdir(os.path.join(app_dir, ".git")):
                r = subprocess.run(["git", "-C", app_dir, "pull", "--ff-only"], capture_output=True,
                                   text=True, timeout=180)
                if r.returncode != 0:
                    raise RuntimeError(r.stderr.strip() or "git pull failed")
            else:
                if not os.access(app_dir, os.W_OK):
                    raise RuntimeError(f"no write permission for {app_dir}")
                with tempfile.TemporaryDirectory() as tmp:
                    zpath = os.path.join(tmp, "update.zip")
                    with http_get(info["zip"], timeout=60) as r, open(zpath, "wb") as f:
                        total = int(r.headers.get("Content-Length") or 0)
                        done = 0
                        while True:
                            chunk = r.read(65536)
                            if not chunk:
                                break
                            f.write(chunk)
                            done += len(chunk)
                            if total:
                                self._updProgress.emit(min(1.0, done / total))
                    ex_dir = os.path.join(tmp, "x")
                    with zipfile.ZipFile(zpath) as z:
                        z.extractall(ex_dir)
                    src = None
                    for root, _dirs, fs in os.walk(ex_dir):
                        if "harbour.py" in fs and os.path.isfile(os.path.join(root, "qml", "Main.qml")):
                            src = root
                            break
                    if not src:
                        raise RuntimeError("the release doesn't contain Harbour")
                    backup = os.path.join(app_dir, ".backup")
                    shutil.rmtree(backup, ignore_errors=True)
                    os.makedirs(backup)
                    shutil.copy2(os.path.join(app_dir, "harbour.py"), backup)
                    if os.path.isdir(os.path.join(app_dir, "qml")):
                        shutil.copytree(os.path.join(app_dir, "qml"), os.path.join(backup, "qml"))
                    for name in os.listdir(src):
                        sp, dp = os.path.join(src, name), os.path.join(app_dir, name)
                        if os.path.isdir(sp):
                            shutil.copytree(sp, dp, dirs_exist_ok=True)
                        else:
                            shutil.copy2(sp, dp)
            self._post_update(app_dir)
            self._updResult.emit(dict(info, state="installed"))
        except Exception as ex:
            self._updResult.emit(dict(info, state="error", message=f"Update failed: {ex}"))

    def _post_update(self, app_dir):
        """Keep the menu icon and launcher in sync after an in-app update."""
        if IS_WIN:
            return
        try:
            svg = os.path.join(app_dir, APP_ID + ".svg")
            if os.path.isfile(svg):
                icons = os.path.join(DATA_HOME, "icons", "hicolor", "scalable", "apps")
                os.makedirs(icons, exist_ok=True)
                shutil.copy2(svg, os.path.join(icons, APP_ID + ".svg"))
            refresh_icon_cache()
            desk = os.path.join(DATA_HOME, "applications", APP_ID + ".desktop")
            if os.path.isfile(desk):
                txt = open(desk, encoding="utf-8").read()
                new = re.sub(r"^Icon=.*$", "Icon=" + APP_ID, txt, flags=re.M)
                if new != txt:
                    open(desk, "w", encoding="utf-8").write(new)
        except OSError:
            pass

    @Slot()
    def restartApp(self):
        if FROZEN:
            self._save_state()
            inst = getattr(self, "_pending_installer", "")
            if inst and os.path.isfile(inst):
                # the installer replaces the app and starts it again when it's done
                subprocess.Popen([inst, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"])
            else:
                QProcess.startDetached(sys.executable, ["--new-window"] + ([self._location] if is_local(self._location) else []))
            QGuiApplication.quit()
            return
        args = [os.path.abspath(__file__), "--new-window"]
        if is_local(self._location):
            args.append(self._location)
        self._save_state()
        QProcess.startDetached(sys.executable, args)
        QGuiApplication.quit()

    @Slot(str)
    def openUrl(self, url):
        """Open a web link in the default browser, reporting real errors instead of failing silently."""
        url = url.strip()
        if not url:
            return
        if not re.match(r"^[a-z]+:", url):
            url = "https://" + url
        QGuiApplication.clipboard().setText(url)
        launcher = next((l for l in (["xdg-open"], ["kde-open"], ["gio", "open"]) if shutil.which(l[0])), None)
        if not launcher:
            if not QDesktopServices.openUrl(QUrl(url)):
                self.errorMessage.emit("Couldn't open a browser — the link is on your clipboard")
            return
        p = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        for var in ("QT_QUICK_CONTROLS_STYLE", "QML2_IMPORT_PATH", "QML_IMPORT_PATH"):
            env.remove(var)
        p.setProcessEnvironment(env)
        self._procs.append(p)

        def done(code, _status):
            err = qba_str(p.readAllStandardError()).strip()
            if p in self._procs:
                self._procs.remove(p)
            if code != 0:
                last = err.splitlines()[-1] if err else f"{launcher[0]} exited with code {code}"
                self.errorMessage.emit(f"Couldn't open the browser: {last[:160]} — link copied to clipboard")
        p.finished.connect(done)
        p.start(launcher[0], launcher[1:] + [url])
        self.infoMessage.emit("Opening in your browser — the link is also on your clipboard")


SOCKET_NAME = f"harbour-{UID if not IS_WIN else os.environ.get('USERNAME', 'user')}"


def ping_running():
    """True when a Harbour is already waiting in the background."""
    sock = QLocalSocket()
    sock.connectToServer(SOCKET_NAME)
    if not sock.waitForConnected(300):
        return False
    sock.write(b'{"ping": true}\n')
    sock.flush()
    ok = sock.waitForReadyRead(1000) and bytes(sock.readAll().data()).strip() == b"ok"
    sock.disconnectFromServer()
    return ok


def hand_off_to_running(start):
    """If a Harbour is finishing a transfer in the background, bring its window back
    (opening `start` there) instead of starting a second copy. Returns True if it took over."""
    sock = QLocalSocket()
    sock.connectToServer(SOCKET_NAME)
    if not sock.waitForConnected(300):
        return False
    if IS_WIN:
        try:      # this process was just started by a click, so it may pass the focus on
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        except Exception:
            pass
    sock.write((json.dumps({"show": True, "path": start or ""}) + "\n").encode())
    sock.flush()
    sock.waitForBytesWritten(500)
    answer = b""
    if sock.waitForReadyRead(1000):
        answer = bytes(sock.readAll().data()).strip()
    sock.disconnectFromServer()
    return answer == b"ok"


def apply_kde_icon_theme():
    """When not running under the Plasma platform theme, pick up the user's icon theme."""
    if IS_WIN or (QIcon.themeName() and QIcon.themeName() != "hicolor"):
        return
    kg = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config")), "kdeglobals")
    cp = configparser.RawConfigParser(strict=False, delimiters=("=",), interpolation=None)
    try:
        cp.read(kg, encoding="utf-8")
        theme = cp.get("Icons", "Theme", fallback="breeze-dark")
    except Exception:
        theme = "breeze-dark"
    QIcon.setThemeName(theme)


# ----------------------------------------------------------------- Windows: snapping with our own title bar

class WinSnapFilter:
    """Harbour draws its own title bar, which Windows treats as a borderless window — and Snap,
    Win+arrow keys and FancyZones ignore those. This gives the window the normal resizable /
    maximisable styles again and removes the system frame they bring, so it looks the same."""

    def __init__(self, app, window):
        import ctypes
        from ctypes import wintypes
        from PySide6.QtCore import QAbstractNativeEventFilter
        self.ct, self.wt = ctypes, wintypes
        self.u32 = ctypes.windll.user32
        self.u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        self.u32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        self.u32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        self.u32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        self.window, self.hwnd = window, None
        outer = self

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]
        self.RECT, self.MONITORINFO = RECT, MONITORINFO

        class Filter(QAbstractNativeEventFilter):
            def nativeEventFilter(self, event_type, message):
                try:
                    return outer.on_message(event_type, message)
                except Exception:
                    return False, 0
        self.filter = Filter()
        app.installNativeEventFilter(self.filter)

    def frameless(self):
        return bool(self.window.flags() & Qt.WindowType.FramelessWindowHint)

    def apply(self):
        """(Re)apply the window styles; called after showing and when the title bar setting changes."""
        if not self.frameless():
            self.hwnd = None
            return
        hwnd = int(self.window.winId())
        self.hwnd = hwnd
        WS_POPUP, WS_CAPTION, WS_THICKFRAME = 0x80000000, 0x00C00000, 0x00040000
        WS_MINIMIZEBOX, WS_MAXIMIZEBOX, WS_SYSMENU = 0x00020000, 0x00010000, 0x00080000
        st = self.u32.GetWindowLongPtrW(hwnd, -16) & 0xFFFFFFFF
        new = (st & ~WS_POPUP) | WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU
        if new != st:
            self.u32.SetWindowLongPtrW(hwnd, -16, self.ct.c_ssize_t(self.ct.c_int32(new).value).value)
            # SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
            self.u32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0020 | 0x0002 | 0x0001 | 0x0004 | 0x0010)
        try:     # Windows 11: rounded corners and the usual shadow
            dwm = self.ct.windll.dwmapi
            pref = self.ct.c_int(2)
            dwm.DwmSetWindowAttribute(hwnd, 33, self.ct.byref(pref), 4)
        except Exception:
            pass

    def on_message(self, event_type, message):
        if self.hwnd is None or bytes(event_type) != b"windows_generic_MSG":
            return False, 0
        msg = self.wt.MSG.from_address(int(message))
        if msg.hWnd != self.hwnd or msg.message != 0x0083 or not msg.wParam:      # WM_NCCALCSIZE
            return False, 0
        # no system frame: the whole window is ours. When maximised, keep it inside the work
        # area (Windows would otherwise push the edges off-screen by the frame thickness).
        if self.u32.IsZoomed(msg.hWnd):
            rect = self.RECT.from_address(msg.lParam)
            mon = self.u32.MonitorFromWindow(msg.hWnd, 2)
            info = self.MONITORINFO()
            info.cbSize = self.ct.sizeof(self.MONITORINFO)
            if self.u32.GetMonitorInfoW(mon, self.ct.byref(info)):
                rect.left, rect.top, rect.right, rect.bottom = (info.rcWork.left, info.rcWork.top,
                                                                info.rcWork.right, info.rcWork.bottom)
        return True, 0


# ----------------------------------------------------------------- start-up timings

STARTUP_MARKS = []
ICON_STATS = [0.0, 0]          # time spent getting Windows icons, how many


def mark(name):
    STARTUP_MARKS.append((name, time.time()))


def process_start_time():
    """When the OS started this process (Windows), so the timings include the launcher and imports."""
    if not IS_WIN:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        ft = [wintypes.FILETIME() for _ in range(4)]
        h = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.kernel32.GetProcessTimes(h, *[ctypes.byref(f) for f in ft]):
            v = (ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime
            return v / 1e7 - 11644473600
    except Exception:
        pass
    return None


def save_startup_times():
    """Keep the last few start-up timings in the settings folder (startup.log) for troubleshooting."""
    try:
        t0 = process_start_time() or _T_START
        line = time.strftime("%Y-%m-%d %H:%M:%S") + "  " + "  ".join(
            f"{n} {t - t0:.2f}s" for n, t in [("python", _T_START)] + STARTUP_MARKS)
        if IS_WIN:
            line += f"  (icons {ICON_STATS[0]:.2f}s for {ICON_STATS[1]})"
        p = CONFIG_DIR / "startup.log"
        old = p.read_text(encoding="utf-8").splitlines()[-9:] if p.exists() else []
        p.write_text("\n".join(old + [line]) + "\n", encoding="utf-8")
        return STARTUP_MARKS[-1][1] - t0 if STARTUP_MARKS else 0
    except Exception:
        return 0


def run_selftest(app, engine, backend):
    """--selftest: load the whole interface off-screen, click through the main views and fail on
    any QML error. Used by the automatic builds on Linux and Windows."""
    import traceback
    from PySide6.QtCore import QMetaObject, Q_ARG, Q_RETURN_ARG
    problems = []
    for _ in range(300):
        if any(n == "shown" for n, _t in STARTUP_MARKS):
            break
        app.processEvents()
        time.sleep(0.01)
    SELFTEST_LOG.append(f"READY_AT={time.time():.3f}")
    SELFTEST_LOG.append("STARTUP " + "  ".join(f"{n} {t - (process_start_time() or _T_START):.2f}s"
                                              for n, t in [("python", _T_START)] + STARTUP_MARKS))
    root = engine.rootObjects()[0] if engine.rootObjects() else None
    if root is None:
        print("SELFTEST FAIL: the window did not load")
        return 1
    # inside home, so Move to Trash uses the user's own Trash / Recycle Bin
    tmp = np(tempfile.mkdtemp(prefix="harbour-selftest-", dir=HOME))
    try:
        from PySide6.QtGui import QImage
        os.makedirs(os.path.join(tmp, "Folder A", "inner"))
        for n in ("notes.txt", "archive.zip", "script.sh" if not IS_WIN else "tool.bat", "gone.txt"):
            open(os.path.join(tmp, n), "w").write("x")
        img = QImage(32, 32, QImage.Format.Format_RGB32)
        img.fill(0x3366cc)
        img.save(os.path.join(tmp, "photo.png"))

        def check(cond, what):
            if not cond:
                raise AssertionError(what)

        def write_pdf(path, text):
            objs = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
                    "<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 100]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
                    None, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
            stream = f"BT /F1 12 Tf 10 50 Td ({text}) Tj ET"
            objs[3] = f"<</Length {len(stream)}>>\nstream\n{stream}\nendstream"
            out, offs = "%PDF-1.4\n", []
            for i, o in enumerate(objs, 1):
                offs.append(len(out))
                out += f"{i} 0 obj\n{o}\nendobj\n"
            x = len(out)
            out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offs)
            out += f"trailer\n<</Size {len(objs) + 1}/Root 1 0 R>>\nstartxref\n{x}\n%%EOF\n"
            open(path, "w", encoding="latin-1").write(out)

        def check_pdf_search():
            if not pdf_search_available():
                SELFTEST_LOG.append("note: no PDF reader here, PDF search not tested")
                return
            write_pdf(os.path.join(tmp, "manual.pdf"), "zebra crossing marker")
            open(os.path.join(tmp, "animals.txt"), "w").write("Stripes: a ZEBRA has them\n")
            open(os.path.join(tmp, "tiere.txt"), "w", encoding="utf-8").write("Straße: noch ein Zebra\n")
            backend.navigate(tmp)
            backend.setCfg("searchContents", True)
            backend.search("zebra")
            for _ in range(200):
                spin(30)
                if not backend._searching:
                    break
            hits = [e for e in backend.files._all if e["path"].endswith("manual.pdf")]
            check(hits and hits[0].get("contentMatch"), "PDF text not found by search")
            for nm in ("animals.txt", "tiere.txt"):        # plain ASCII text and UTF-8 text, any case
                check(any(e["path"].endswith(nm) and e.get("contentMatch") for e in backend.files._all),
                      f"text in {nm} not found by search")
            # ...looked for by helper processes, not on the window's thread
            check(CONTENT_POOL["used"] > 0, "content search didn't use its helper processes")
            backend.search("")
            for nm in ("animals.txt", "tiere.txt"):
                os.remove(os.path.join(tmp, nm))

        def spin(ms=300):
            end = time.monotonic() + ms / 1000
            while time.monotonic() < end:
                app.processEvents()
                time.sleep(0.01)

        def check_tear_off():
            fa = np(os.path.join(tmp, "Folder A"))
            backend.navigate(tmp)
            backend.openTab(fa, False)
            n0 = len(backend.tabs)
            i = next(k for k, t in enumerate(backend.tabs) if t["path"] == fa)
            os.environ["HARBOUR_TEAROFF_DRYRUN"] = "1"
            try:
                backend.tearOffTab(i, 500, 300)
            finally:
                os.environ.pop("HARBOUR_TEAROFF_DRYRUN", None)
            args = getattr(backend, "_tearoff_args", [])
            check(len(backend.tabs) == n0 - 1 and "--secondary" in args and fa in args and "--pos=500,300" in args,
                  f"tear off: {args} {backend.tabs}")
            backend.acceptTab(fa, 0)
            check(backend.tabs[0]["path"] == fa and backend.currentTab == 0 and backend.location == fa,
                  f"accept a tab from another window: {backend.tabs}")
            backend.closeTab(0)
            # a folder dragged out of the window and dropped where nothing takes it opens in a new window
            from PySide6.QtGui import QDragLeaveEvent
            QGuiApplication.sendEvent(root, QDragLeaveEvent())
            check(getattr(backend, "_drag_outside", False), "the window didn't notice the drag leaving")
            os.environ["HARBOUR_TEAROFF_DRYRUN"] = "1"
            try:
                backend._tearoff_args = []
                backend.dragFinished(QUrl.fromLocalFile(fa).toString() + "\r\n", 2)       # copied somewhere: no window
                check(not backend._tearoff_args, "a new window opened for a drop that was taken")
                backend._drag_outside = True
                backend.dragFinished(QUrl.fromLocalFile(fa).toString() + "\r\n", 0)
                check("--secondary" in backend._tearoff_args and fa in backend._tearoff_args,
                      f"folder dragged out: {backend._tearoff_args}")
                backend._tearoff_args = []
                backend._drag_outside = False
                backend.dragFinished(QUrl.fromLocalFile(fa).toString(), 0)                  # let go inside the window
                check(not backend._tearoff_args, "a new window opened for a drag that stayed inside")
            finally:
                os.environ.pop("HARBOUR_TEAROFF_DRYRUN", None)
            # a real extra window: in this process, with its own place and tabs, and it closes cleanly
            t0 = time.monotonic()
            b2 = open_extra_window(fa, 200, 200)
            spin(300)
            took = time.monotonic() - t0
            print(f"extra window opened in {took:.2f}s", file=sys.stderr)
            check(b2 is not None and b2.window is not None and b2.window.isVisible(), "the extra window didn't open")
            if b2 is not None:
                check(b2.location == fa and backend.location != fa and b2.secondary and not backend.secondary,
                      f"extra window shows {b2.location}, main {backend.location}")
                check(len(b2.tabs) == 1, f"extra window tabs: {b2.tabs}")
                b2.closeWindow()
                spin(400)
                from PySide6.QtCore import QCoreApplication, QEvent
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)   # as the event loop would
                spin(100)
                check(b2 not in WINDOWS["extra"] and b2.window is None, "the extra window didn't close")
                check(root.isVisible(), "closing the extra window closed the main one")
            check(backend._server is not None and backend._server.isListening(), "the main window lost its socket")

        def check_open_from_outside():
            fa = np(os.path.join(tmp, "Folder A"))
            backend.navigate(tmp)
            n0, extra0 = len(backend.tabs), len(WINDOWS["extra"])
            before = backend.state["cfg"]["openFolders"]
            try:
                backend.setCfg("openFolders", "window")
                check(not backend._takes_as_tab(fa), "a folder would become a tab with the new window setting")
                backend.showRequested.emit(fa)               # as when a folder is opened on the desktop
                spin(800)
                extra = WINDOWS["extra"][extra0:]
                check(len(extra) == 1 and extra[0].location == fa, f"no new window for the folder: {extra}")
                check(len(backend.tabs) == n0 and backend.location == tmp, "the open window changed too")
                for b in extra:
                    g, w = b.window.screen().availableGeometry(), b.window
                    check(w.x() >= g.left() and w.y() >= g.top(), f"new window off the screen: {w.geometry()} on {g}")
                    b.closeWindow()
                spin(400)
                backend.setCfg("openFolders", "tab")
                check(backend._takes_as_tab(fa) and not backend._takes_as_tab(""), "the new tab setting isn't used")
                backend.showRequested.emit(fa)
                spin(400)
                check(len(WINDOWS["extra"]) == extra0, "a new window opened with the new tab setting")
                check(len(backend.tabs) == n0 + 1 and backend.location == fa, f"no new tab: {backend.tabs}")
                backend.closeTab(backend.currentTab)
            finally:
                backend.setCfg("openFolders", before)

        def check_tabs():
            fa, inner = np(os.path.join(tmp, "Folder A")), np(os.path.join(tmp, "Folder A", "inner"))
            backend.navigate(tmp)
            n0 = len(backend.tabs)
            backend.newTab(fa)
            spin(200)
            check(len(backend.tabs) == n0 + 1 and backend.location == fa, f"new tab: {backend.tabs}")
            check(not backend.canBack, "a new tab should start with no history")
            first = backend.currentTab
            backend.navigate(inner)
            backend.switchTab(first - 1)
            check(backend.location == tmp, f"switching back shows {backend.location}")
            backend.switchTab(first)
            check(backend.location == inner and backend.canBack, "the tab lost its place or history")
            backend.back()
            check(backend.location == fa, "back inside a tab")
            backend.openTab(HOME, False)
            check(backend.currentTab == first and len(backend.tabs) == n0 + 2, "background tab switched")
            backend.moveTab(first + 1, 0)
            check(backend.currentTab == first + 1 and backend.tabs[0]["path"] == HOME, f"move: {backend.tabs}")
            backend.closeTab(backend.currentTab)
            check(len(backend.tabs) == n0 + 1 and backend.location != fa, "close tab")
            backend.reopenClosedTab()
            check(backend.location == fa, "reopen closed tab")
            check(backend.state["cfg"]["lastTabs"][backend.currentTab] == fa, "tabs not remembered")
            backend.setCfg("tabBar", "multi")
            spin(200)
            backend.closeOtherTabs(backend.currentTab)
            check(len(backend.tabs) == 1 and backend.location == fa, "close other tabs")
            spin(200)
            backend.setCfg("tabBar", "always")
            backend.state["cfg"]["lastTabs"] = [tmp, fa, np("/definitely/not/here")]
            check(backend._tabs_to_reopen(tmp) == [tmp, fa], "tabs to reopen")

        def check_resident():
            if not IS_WIN:
                return
            hits = []
            backend.showRequested.connect(lambda p: hits.append(p))
            backend.setCfg("winDefault", True)
            backend.setResident(True)
            check(backend.resident, "stay-ready setting not on")
            spin(500)
            hook = getattr(backend, "_win_e_hook", None)
            check(hook is not None and hook.thread.is_alive() and hook.enabled, "Win+E hook not running")
            if os.environ.get("CI"):
                import ctypes
                u32 = ctypes.windll.user32
                for vk, up in ((0x5B, 0), (0x45, 0), (0x45, 2), (0x5B, 2)):
                    u32.keybd_event(vk, 0, up, 0)
                    spin(60)
                spin(800)
                check(hits == [""], f"Win+E was not caught: {hits}")
            tray = getattr(backend, "_tray", None)
            from PySide6.QtWidgets import QSystemTrayIcon
            check(tray is not None, "no tray icon")
            if QSystemTrayIcon.isSystemTrayAvailable():
                check(tray.icon.isVisible(), "tray icon hidden while running in the background")
            backend.setResident(False)
            backend.setCfg("winDefault", False)
            check(not hook.enabled, "Win+E hook still on after turning it off")
            check(not tray.icon.isVisible(), "tray icon still shown after turning it off")

        def check_merge_outside():
            """The merge shortcut on files selected in File Explorer and on the desktop."""
            check(win_hotkey("Ctrl+Shift+Z") == (0x5A, {"ctrl", "shift"}), "Ctrl+Shift+Z")
            check(win_hotkey("F8") == (0x77, set()) and win_hotkey("Meta+Alt+Home") == (0x24, {"win", "alt"}), "F8, Win+Alt+Home")
            check(win_hotkey("") is None and win_hotkey("Z") is None and win_hotkey("Shift+Z") is None,
                  "keys that type something must not be taken outside Harbour")
            # what goes wrong is told in a notification, as Harbour's window may be hidden
            told = []
            backend._tell_outside = told.append
            shown = len(SELFTEST_LOG)
            backend._merge_outside([], "")
            backend._merge_outside([], "no answer")
            check(len(told) == 2 and told[0].startswith("Select PDFs") and told[1] == "no answer", f"told {told}")
            del SELFTEST_LOG[shown:]
            if not IS_WIN or not os.environ.get("CI"):
                del backend._tell_outside
                return                                  # needs real key presses in File Explorer
            import ctypes
            from ctypes import wintypes
            u32 = ctypes.WinDLL("user32")
            u32.GetForegroundWindow.restype = u32.FindWindowW.restype = wintypes.HWND
            backend.start_win_e_hook()
            hook = backend._win_e_hook
            opened = []
            backend.openPath = opened.append
            spin(500)

            def press(*vks):
                for vk in vks:
                    u32.keybd_event(vk, 0, 0, 0)
                    spin(40)
                for vk in reversed(vks):
                    u32.keybd_event(vk, 0, 2, 0)
                    spin(40)

            def powershell(script):
                r = subprocess.Popen(["powershell", "-NoProfile", "-Command", script], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, creationflags=0x08000000)
                while r.poll() is None:
                    spin(50)
                return r.stdout.read().decode(errors="replace").strip()

            def to_front(hwnd):
                for _ in range(20):
                    if u32.GetForegroundWindow() == hwnd:
                        return True
                    u32.keybd_event(0xE8, 0, 0, 0)       # Windows lets the app with the last key press do this
                    u32.keybd_event(0xE8, 0, 2, 0)
                    u32.SetForegroundWindow(wintypes.HWND(hwnd))
                    spin(200)
                return False

            def merged(folder, name):
                out = os.path.join(folder, name)
                press(0x11, 0x10, 0x5A)
                for _ in range(500):
                    spin(20)
                    if told or (opened and not backend._jobs):
                        break
                check(not told, f"merging outside Harbour: {told}")
                check([os.path.basename(p) for p in opened] == [name] and os.path.getsize(out) > 0, f"opened {opened}")
                opened.clear()

            from pypdf import PdfReader
            told.clear()
            ed = os.path.join(tmp, "explorer merge")
            os.makedirs(ed)
            for n in ("one", "two", "three"):
                write_pdf(os.path.join(ed, n + ".pdf"), n)
            select = ("$n = 0; foreach ($f in 'one.pdf', 'two.pdf') { $i = $d.Folder.ParseName($f); "
                      "$d.SelectItem($i, $(if ($n++) { 1 } else { 13 })) }; ")
            got = powershell(
                f"$s = New-Object -ComObject Shell.Application; explorer.exe '{shown_path(ed)}'; "
                "foreach ($t in 1..60) { Start-Sleep -Milliseconds 250; "
                # by name: the temporary folder's path can be a short one (RUNNER~1)
                "$w = $s.Windows() | Where-Object { $_.Document.Folder.Self.Name -eq 'explorer merge' }; "
                "if ($w) { break } }; $d = $w.Document; " + select + "Start-Sleep -Milliseconds 500; "
                "\"HWND=$($w.HWND) SELECTED=$($d.SelectedItems().Count) of \" + "
                "(@($s.Windows() | ForEach-Object { $_.LocationURL }) -join ' ') + "
                "\" explorer running: $(@(Get-Process explorer -ErrorAction SilentlyContinue).Count)\"")
            m = re.search(r"HWND=(\d+) SELECTED=2", got)
            check(m, f"File Explorer window not ready: {got}")
            win_hwnd = int(m[1])
            check(to_front(win_hwnd), f"File Explorer not in front, but {win_class(u32.GetForegroundWindow() or 0)}")
            check(sorted(os.path.basename(p) for p in explorer_selection(win_hwnd)) == ["one.pdf", "two.pdf"],
                  f"selection read as {explorer_selection(win_hwnd)}")
            merged(ed, "one (merged).pdf")
            check(len(PdfReader(os.path.join(ed, "one (merged).pdf")).pages) == 2, "should have the two selected pages")
            # switched off, the keys are left alone
            backend.setCfg("winMergeOutside", False)
            to_front(win_hwnd)
            press(0x11, 0x10, 0x5A)
            spin(1500)
            check(not opened and not told and hook.merge_keys is None, "merged although it is switched off")
            backend.setCfg("winMergeOutside", True)
            u32.PostMessageW(wintypes.HWND(win_hwnd), 0x10, 0, 0)
            spin(500)

            desk = powershell("[Environment]::GetFolderPath('Desktop')")
            mine = [os.path.join(desk, n) for n in ("harbour test 1.pdf", "harbour test 2.pdf", "harbour test 1 (merged).pdf")]
            check(not any(os.path.exists(p) for p in mine), "the desktop already has the test's files")
            try:
                for p in mine[:2]:
                    write_pdf(p, "desktop")
                progman = u32.FindWindowW("Progman", None)
                check(progman, "no desktop")
                got = powershell(
                    "Start-Sleep 2; $v = New-Object -ComObject Shell.Application; $h = 0; "
                    "$d = $v.Windows().FindWindowSW(0, $null, 8, [ref]$h, 1).Document; "
                    + select.replace("one.pdf", "harbour test 1.pdf").replace("two.pdf", "harbour test 2.pdf")
                    + "\"SELECTED=$($d.SelectedItems().Count)\"")
                check("SELECTED=2" in got, f"desktop files not selected: {got}")
                u32.keybd_event(0x5B, 0, 0, 0)          # Win+D shows the desktop
                press(0x44)
                u32.keybd_event(0x5B, 0, 2, 0)
                spin(1500)
                if win_class(u32.GetForegroundWindow() or 0) not in ("Progman", "WorkerW"):
                    check(to_front(progman), f"desktop not in front, but {win_class(u32.GetForegroundWindow() or 0)}")
                merged(desk, "harbour test 1 (merged).pdf")
            finally:
                for p in mine:
                    if os.path.exists(p):
                        os.remove(p)
            del backend.openPath, backend._tell_outside
            print("merged from File Explorer and the desktop", file=sys.stderr)

        def press(key, mods=Qt.KeyboardModifier.NoModifier):
            from PySide6.QtCore import QEvent
            from PySide6.QtGui import QKeyEvent
            for t in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QGuiApplication.sendEvent(root, QKeyEvent(t, key, mods))

        def delete_with_keys(share, names):
            """Select names in share, press Delete: a question comes up; Esc keeps the files, Enter deletes them."""
            from PySide6.QtCore import QObject as _QO
            dlg = root.findChild(_QO, "confirmDialog")
            backend.navigate(share)
            for _ in range(100):
                spin(30)
                if not backend.listing and backend.files.count:
                    break
            QMetaObject.invokeMethod(root, "focusFiles")
            for answer in (Qt.Key.Key_Escape, Qt.Key.Key_Return):
                backend.files.selectAll()
                check(sorted(os.path.basename(p) for p in backend.files.selectedPaths()) == sorted(names),
                      f"not selected on the network share: {backend.files.selectedPaths()}")
                press(Qt.Key.Key_Delete)
                spin(400)
                check(dlg.property("opened"), "Delete on a network share didn't ask")
                check(sorted(os.listdir(share)) == sorted(names), "deleted on a network share before asking")
                press(answer)
                for _ in range(100):
                    spin(30)
                    if not backend.busy and not dlg.property("visible"):
                        break
                check(not dlg.property("visible"), "the question didn't close from the keyboard")
                left = os.listdir(share)
                check(sorted(left) == (sorted(names) if answer == Qt.Key.Key_Escape else []),
                      f"after {answer} on a network share: {left}")

        def check_recent_on_taskbar():
            fa, inner = np(os.path.join(tmp, "Folder A")), np(os.path.join(tmp, "Folder A", "inner"))
            twin = np(os.path.join(tmp, "Twin", "inner"))
            os.makedirs(twin)
            root_dir = np(os.path.splitdrive(tmp)[0]) or "/"
            got = jump_list_entries([fa, inner, tmp + "/not there", twin, root_dir])
            check([e[1] for e in got] == [fa, inner, twin, root_dir], f"listed {got}")
            check([e[0] for e in got] == ["Folder A", "inner (Folder A)", "inner (Twin)", shown_path(root_dir)], f"named {got}")
            check([e[1] for e in jump_list_entries([fa, inner, twin], [fa], 1)] == [inner], "removed or too many listed")
            before = list(backend.state["recentDirs"])
            backend.state["recentDirs"] = [fa, inner]
            backend._forget_recent([fa])
            check(backend.state["recentDirs"] == [inner], "a folder taken off the list is still remembered")
            backend.state["recentDirs"] = before
            if not IS_WIN:
                return
            import ctypes
            from ctypes import wintypes
            split = ctypes.windll.shell32.CommandLineToArgvW
            split.argtypes, split.restype = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)], ctypes.POINTER(wintypes.LPWSTR)
            for _name, path, args in got:             # each path must reach the Harbour it starts whole
                n = ctypes.c_int()
                argv = split("harbour.exe " + args, ctypes.byref(n))
                check(argv[n.value - 1] == path, f"{path} arrives as {argv[n.value - 1]}")
            # the real thing, under a name of its own so the user's list isn't touched
            app_id = f"flesheatingbug.harbour.selftest{os.getpid()}"
            jumps = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Recent", "CustomDestinations")

            def files():
                return {f: os.path.getmtime(os.path.join(jumps, f)) for f in os.listdir(jumps)} if os.path.isdir(jumps) else {}
            old = files()
            done = []

            def work(folders):
                try:
                    done.append(win_update_jump_list(folders, app_id))
                except Exception as ex:
                    done.append(ex)

            def update(folders):
                done.clear()
                threading.Thread(target=work, args=(folders,), daemon=True).start()
                for _ in range(500):
                    if done:
                        break
                    spin(20)
                check(done == [[]], f"the taskbar list wasn't taken: {done}")
            update([fa, inner, twin, root_dir])
            new = [f for f in files() if f not in old]
            check(len(new) == 1, f"Windows kept no list: {new}")
            path = os.path.join(jumps, new[0])
            try:
                data = open(path, "rb").read()
                for text in ("Recent", "Folder A", "inner (Twin)", f'"{twin}"'):
                    check(text.encode("utf-16-le") in data, f"{text} isn't in the taskbar list")
                update([inner])
                data = open(path, "rb").read()
                check("inner".encode("utf-16-le") in data and "Twin".encode("utf-16-le") not in data, "the list wasn't replaced")
            finally:
                os.remove(path)

        def check_network_delete():
            if not IS_WIN:
                # stands in for an SMB folder opened from Network: KDE mounts those at such a path
                from PySide6.QtCore import QObject as _QO
                dlg = root.findChild(_QO, "confirmDialog")
                host = np(os.path.join(tmp, "kio-fuse-test", "smb", "nas"))
                share = host + "/media"
                os.makedirs(share + "/sub")
                for n in ("plain.txt", "sub/inner.txt"):
                    open(os.path.join(share, n), "w").write("x")
                link = np(os.path.join(tmp, "nas link"))
                os.symlink(share, link)
                try:
                    check(has_trash(np(os.path.join(tmp, "notes.txt"))), "a local file treated as having no Trash")
                    check(not has_trash(share + "/plain.txt"), "network folder treated as having a Trash")
                    check(not has_trash(link + "/plain.txt"), "network folder behind a link treated as having a Trash")
                    check(has_trash(link), "a local link to a network folder treated as having no Trash")
                    check(is_share_root(share) and is_share_root("smb://nas/media") and not is_share_root(share + "/sub"),
                          "whole shares not told from the folders in them")
                    backend._trash_or_ask([share + "/plain.txt"])
                    spin(300)
                    check(dlg.property("opened"), "no question for a network folder")
                    QMetaObject.invokeMethod(dlg, "close")
                    spin(300)
                    delete_with_keys(share, ["plain.txt", "sub"])
                    check(os.path.isdir(share), "the share itself was deleted")
                finally:
                    backend.navigate(tmp)
                    os.remove(link)
                    shutil.rmtree(os.path.join(tmp, "kio-fuse-test"), ignore_errors=True)
                return
            check(is_share_root("//server/share") and is_share_root("//server") and not is_share_root("//server/share/a"),
                  "whole shares not told from the folders in them")
            check(backend.trashName == "Recycle Bin", "not called Recycle Bin on Windows")
            check(has_trash(np(os.environ.get("SystemDrive", "C:") + "/Windows")), "system drive should have a Recycle Bin")
            check(not has_trash("//server/share/file.txt"), "network share treated as having a Recycle Bin")
            if not os.environ.get("CI"):
                return
            share = np(os.path.join(tmp, "shared"))
            os.makedirs(os.path.join(share, "sub"))
            r = subprocess.run(["net", "share", f"HarbourSelftest={share.replace('/', chr(92))}", "/grant:everyone,full"],
                               capture_output=True, text=True)
            if r.returncode != 0:
                SELFTEST_LOG.append("note: couldn't create a network share, network delete not tested: " + r.stdout + r.stderr)
                return
            try:
                unc = "//localhost/HarbourSelftest"
                for n in ("plain.txt", "readonly.txt", "sub/inner.txt"):
                    open(os.path.join(share, n), "w").write("x")
                os.chmod(os.path.join(share, "readonly.txt"), stat.S_IREAD)
                os.chmod(os.path.join(share, "sub", "inner.txt"), stat.S_IREAD)
                asked = []
                backend.deleteForGood.connect(lambda ps: asked.append(list(ps)))
                backend.navigate(unc)
                spin(300)
                targets = [unc + "/plain.txt", unc + "/readonly.txt", unc + "/sub"]
                backend._trash_or_ask(targets)
                spin(300)
                check(asked and len(asked[-1]) == 3, f"no permanent-delete question for a network share: {asked}")
                from PySide6.QtCore import QObject as _QO
                QMetaObject.invokeMethod(root.findChild(_QO, "confirmDialog"), "close")
                spin(300)
                backend.deletePaths(asked[-1])
                for _ in range(200):
                    spin(30)
                    if not backend.busy:
                        break
                left = os.listdir(share)
                check(not left, f"not deleted on the network share: {left}")
                for n in ("one.txt", "two.txt"):
                    open(os.path.join(share, n), "w").write("x")
                delete_with_keys(unc, ["one.txt", "two.txt"])
            finally:
                subprocess.run(["net", "share", "HarbourSelftest", "/delete", "/y"], capture_output=True)
                backend.navigate(tmp)

        def shell_recycle(path):
            """Move a folder to the Recycle Bin the way the Windows desktop does; 0 when it worked."""
            import ctypes
            from ctypes import wintypes

            class FILEOP(ctypes.Structure):
                _fields_ = [("hwnd", wintypes.HWND), ("func", wintypes.UINT), ("src", wintypes.LPCWSTR),
                            ("dst", wintypes.LPCWSTR), ("flags", ctypes.c_ushort), ("aborted", wintypes.BOOL),
                            ("names", ctypes.c_void_p), ("title", wintypes.LPCWSTR)]
            # delete, with undo (= Recycle Bin), no questions, no windows
            op = FILEOP(None, 3, path.replace("/", "\\") + "\0", None, 0x40 | 0x10 | 0x4 | 0x400, 0, None, None)
            return ctypes.WinDLL("shell32").SHFileOperationW(ctypes.byref(op)) or int(op.aborted)

        def check_delete_open_folder():
            """A folder that is open in Harbour can still be deleted by another program."""
            def wait_for(done, ms=8000):
                end = time.monotonic() + ms / 1000
                while not done() and time.monotonic() < end:
                    spin(50)
                return done()
            # the Windows way of noticing changes, checked on every system
            d = np(os.path.join(tmp, "polled"))
            os.makedirs(d)
            poll, seen = FolderPoll(), []
            poll.directoryChanged.connect(seen.append)
            poll.addPath(d)
            spin(1500)
            check(not seen, f"a change where nothing changed: {seen}")
            for what, do in (("a new file", lambda: open(os.path.join(d, "a.txt"), "w").close()),
                             ("a saved file", lambda: open(os.path.join(d, "a.txt"), "w").write("longer")),
                             ("a deleted folder", lambda: shutil.rmtree(d))):
                do()
                check(wait_for(lambda: seen), f"{what} was not noticed")
                spin(1200)
                seen.clear()
            poll.removePaths([d])
            check(not poll.directories() and not poll._timer.isActive(), "still looking after the folder was left")

            if IS_WIN:
                check(np(os.getcwd()).lower() == HOME.lower(), f"Harbour keeps {os.getcwd()} in use")
            recycle = IS_WIN and os.environ.get("CI")          # never touch a real Recycle Bin
            for case in ("open", "open one level down", "open in a window that was closed"):
                top = np(os.path.join(tmp, "doomed " + case))
                sub = top + "/sub"
                os.makedirs(sub)
                img.save(sub + "/picture.png")
                shown = sub if case != "open" else top
                extra = None
                if "closed" in case:
                    extra = open_extra_window(shown, 100, 100)
                    spin(800)
                    extra.closeWindow()
                    spin(800)
                    check(not extra.watcher.directories(), "a closed window still watches its folder")
                else:
                    backend.navigate(shown)
                    spin(800)
                if recycle:
                    got = []
                    th = threading.Thread(target=lambda: got.append(shell_recycle(top)), daemon=True)
                    th.start()
                    check(wait_for(lambda: got, 20000) and got[0] == 0, f"Windows couldn't delete a folder that is {case}: {got}")
                else:
                    shutil.rmtree(top)
                check(not os.path.exists(top), f"a folder that is {case} is still there")
                if extra is None:
                    check(wait_for(lambda: backend.location == tmp),
                          f"Harbour stayed in the deleted folder: {backend.location}")

        def check_virtual_drop():
            from PySide6.QtCore import QByteArray

            def desc(names):
                out = len(names).to_bytes(4, "little")
                for nm in names:
                    out += b"\0" * 72 + nm.encode("utf-16-le").ljust(520, b"\0")
                return out
            check(backend._descriptor_names(desc(["Hello: world.msg", "report.pdf"])) == ["Hello_ world.msg", "report.pdf"],
                  f"descriptor names: {backend._descriptor_names(desc(['Hello: world.msg', 'report.pdf']))}")
            backend.navigate(tmp)
            backend.dropVirtual(['application/x-qt-windows-mime;value="FileGroupDescriptorW"'],
                                QByteArray(desc(["dropped note.txt"])), QByteArray(b"from another app"), tmp)
            for _ in range(200):
                spin(30)
                if not backend.busy and os.path.exists(os.path.join(tmp, "dropped note.txt")):
                    break
            spin(300)
            got = os.path.join(tmp, "dropped note.txt")
            check(os.path.exists(got) and open(got, "rb").read() == b"from another app", "virtual file not saved")
            check(np(got) in backend.files.selectedPaths(), f"dropped file not selected: {backend.files.selectedPaths()}")
            if IS_WIN:      # the Outlook hand-over script, without Outlook
                os.environ["HARBOUR_OUTLOOK_TEST"] = "1"
                try:
                    outlook_helper().stop()             # a fresh helper that sees the test switch
                    for warm, names in ((False, ["Re: one email.msg".replace(":", "_")]),
                                        (True, ["Quarterly report é.msg", "invoice.pdf"])):
                        if warm:                        # the helper stays up for the next drop
                            check(outlook_helper().running(), "the Outlook helper didn't stay running")
                        t0 = time.monotonic()
                        backend._save_from_outlook(names, tempfile.mkdtemp(prefix="harbour-drop-"), tmp)
                        for _ in range(900):            # PowerShell can be slow to start on the CI
                            spin(50)
                            if all(os.path.exists(os.path.join(tmp, n)) for n in names) and not backend.busy:
                                break
                        check(all(os.path.exists(os.path.join(tmp, n)) for n in names),
                              f"Outlook script didn't deliver {names}: {os.listdir(tmp)}")
                        print(f"Outlook drop ({'helper ready' if warm else 'cold'}): {time.monotonic() - t0:.1f} s", file=sys.stderr)
                        if warm:
                            check(time.monotonic() - t0 < 5, f"a drop with the helper ready took {time.monotonic() - t0:.1f} s")
                finally:
                    outlook_helper().stop()
                    os.environ.pop("HARBOUR_OUTLOOK_TEST", None)

        def check_action_tree():
            """More Options has a submenu per app; the entries in it are the real ones."""
            def act(name, app="", group="", custom=False):
                return {"id": "x:" + group + name, "name": (group + " › " if group else "") + name, "label": name,
                        "app": app, "group": group, "custom": custom, "icon": "", "pinned": False}

            def shape(nodes):
                return [(n["name"], shape(n["items"])) if "items" in n else n["name"] for n in nodes]
            acts = [act("Copy as path", "Windows"), act("Open Git GUI here", "Git"), act("Scan"), act("Mine", custom=True),
                    act("Open Git Bash here", "git"), act("Properties", "Windows"), act("Edit with Notepad++", "Notepad++"),
                    act("Test", group="7-Zip"), act("SHA-256", group="7-Zip › CRC"), act("Open archive", "7-Zip")]
            want = ["Mine", ("7-Zip", ["Test", ("CRC", ["SHA-256"]), "Open archive"]),
                    ("Git", ["Open Git GUI here", "Open Git Bash here"]), ("Windows", ["Copy as path", "Properties"]),
                    "Scan", "Edit with Notepad++"]
            check(shape(action_tree(acts)) == want, f"More Options tree: {shape(action_tree(acts))}")
            from PySide6.QtCore import QObject as _QO
            before = root.property("ctxActions")
            root.setProperty("ctxActions", acts)
            spin(200)
            for which in ("moreOptions", "moreOptionsBg"):
                more = root.findChild(_QO, which)
                got = QMetaObject.invokeMethod(more, "shape", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"))
                got = json.loads(got)
                check(got[:len(want)] == json.loads(json.dumps(want)), f"{which} shows {got}")
            old = list(backend.state["cfg"].get("ctxPinned", []))
            try:                              # a whole submenu in the main menu, instead of in More Options
                backend.setActionPinned("menu:7-Zip", True)
                root.setProperty("ctxActions", [])        # (the same list again wouldn't count as a change)
                root.setProperty("ctxActions", acts)
                spin(200)
                for which in ("moreOptions", "moreOptionsBg"):
                    got = json.loads(QMetaObject.invokeMethod(root.findChild(_QO, which), "shape",
                                                              Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant")))
                    check(got[1][0] == "Git", f"7-Zip is still in {which}: {got}")
                for which in ("itemMenu", "bgMenu"):
                    menu = root.findChild(_QO, which)
                    subs = [m for m in menu.findChildren(_QO) if m.property("pinnedMenu") is True and m.property("title") == "7-Zip"]
                    check(len(subs) == 1, f"7-Zip isn't in {which}: {len(subs)}")
            finally:
                backend.setCfg("ctxPinned", old)
            root.setProperty("ctxActions", before)
            spin(100)

        def check_windows_menu():
            """More Options lists the real Windows right-click menu, and its entries run."""
            if not IS_WIN:
                check(photos_viewer_uri("C:/Pics/a b#1.jpg") == "ms-photos:viewer?fileName=C%3A%5CPics%5Ca%20b%231.jpg",
                      f"Photos link: {photos_viewer_uri('C:/Pics/a b#1.jpg')}")
                return
            f = np(os.path.join(tmp, "notes.txt"))
            acts = backend.contextActions([f])
            shell = [a for a in acts if a["id"].startswith("shell:")]
            print("Windows menu: " + ", ".join(a["name"] for a in shell), file=sys.stderr)
            print("Windows menu apps: " + "; ".join(f"{a['name']} [{a['verb']}] = {a['app']}" for a in shell), file=sys.stderr)
            print("Windows menu tree: " + ", ".join(n["name"] + (f" ({len(n['items'])})" if "items" in n else "")
                                                     for n in action_tree(acts)), file=sys.stderr)
            check(any(n["name"] == "Windows" and len(n.get("items", [])) > 1 for n in action_tree(acts)),
                  "Windows' own entries aren't in one submenu")
            # python.exe itself only starts other things, so a copy with another name stands in for an app
            exe = os.path.join(tmp, "someapp.exe")
            shutil.copy(sys.executable, exe)
            want = "someapp" if getattr(sys, "frozen", False) else "Python"      # Harbour.exe has no version info
            check(win_exe_app(win_command_exe(f'"{exe}" "%1"')) == want, f"app name of {exe}: {win_exe_app(exe)!r}")
            check(win_exe_app(sys.executable) == "" or want != "Python", "python.exe counts as an app")
            os.remove(exe)
            check(len(shell) >= 3, f"the Windows menu isn't under More Options: {[a['name'] for a in acts]}")
            check(not any(a["name"] in ("Cut", "Copy", "Delete", "Rename") for a in shell),
                  "Harbour's own Cut/Copy/Delete/Rename came in from the Windows menu")
            d = WinShellDrag([f, np(os.path.join(tmp, "Folder A"))], backend._win_hwnd())
            check(bool(d.cm and d.cm.value), "no Explorer data object to drag files with")
            d.close()
            check(backend.shellDrags, "file drags don't use Explorer's data object")
            print("Photos is the default for .jpg: " + str(win_default_appid(".jpg") == PHOTOS_APPID), file=sys.stderr)
            print(f"Windows menu pictures: {sum(1 for a in shell if a['icon'])}", file=sys.stderr)
            import ctypes
            dot = (ctypes.c_uint32 * 4)(0, 0xFF0000FF, 0x80000080, 0)
            ctypes.windll.gdi32.CreateBitmap.restype = ctypes.c_void_p
            bmp = ctypes.windll.gdi32.CreateBitmap(2, 2, 1, 32, dot)
            img = QImage.fromData(base64.b64decode(WinShellMenu._picture(bmp).split(",")[-1]))
            ctypes.windll.gdi32.DeleteObject(ctypes.c_void_p(bmp))
            check([img.pixelColor(x, y).alpha() for y in (0, 1) for x in (0, 1)] == [0, 255, 128, 0], "menu pictures lose their see-through parts")
            site = WinFolderSite(tmp)
            check(site.ptr() in WinFolderSite._alive, "folder site isn't kept")
            m = WinShellMenu([f], backend._win_hwnd(), np(tmp))
            check(bool(m.owner and m.owner.value), "the Windows menu doesn't take a folder")
            m.close()
            site.release()
            check(not WinFolderSite._alive, f"{len(WinFolderSite._alive)} folder sites left behind")
            # New+ (PowerToys) lists templates without their type, so entries can share a name
            m = backend._open_win_menu([f])
            twins = [(["New+", "Letter"], 11), (["New+", "Letter"], 12), (["New+", "Notes"], 13)]
            ran = []
            m.items = lambda: twins
            m.verbs, m.icons, m.invoke = {}, {}, lambda cid, folder: ran.append(cid)
            opened, backend._open_win_menu = backend._open_win_menu, lambda paths: m
            real_close, m.close = m.close, lambda: None
            try:
                backend._win_menu_cache = None
                both = [a["id"] for a in backend.contextActions([f]) if a["label"] == "Letter"]
                check(len(set(both)) == 2, f"two entries with one name: {both}")
                for i in both:
                    backend.runContextAction(i, [f])
                check(ran == [11, 12], f"two entries with one name ran {ran}")
            finally:
                backend._open_win_menu, backend._win_menu_cache, backend._win_menu_last = opened, None, None
                real_close()
            link = next((a for a in shell if a["name"] == "Create shortcut"), None)
            check(link is not None, "no Create shortcut in the Windows menu")
            if link:          # runs without any window: makes "notes.txt - Shortcut.lnk" beside it
                before = set(os.listdir(tmp))
                backend.runContextAction(link["id"], [f])
                for _ in range(100):
                    spin(50)
                    new = [n for n in set(os.listdir(tmp)) - before if n.lower().endswith(".lnk")]
                    if new:
                        break
                check(bool(new), f"Windows' Create shortcut didn't run: {sorted(set(os.listdir(tmp)) - before)}")
                for n in new:
                    os.remove(os.path.join(tmp, n))

        def check_inline_rename():
            from PySide6.QtCore import QObject as _QO
            for mode in ("list", "grid", "compact"):
                backend.setCfg("viewMode", mode)
                backend.navigate(tmp)
                spin(300)
                old = np(os.path.join(tmp, "notes.txt"))
                QMetaObject.invokeMethod(root, "startRename", Q_ARG("QVariant", old))
                spin(200)
                ed = root.findChild(_QO, "inlineRename")
                check(ed is not None and ed.property("visible"), f"no inline rename editor in {mode} view")
                ed.setProperty("text", "renamed.txt")
                QMetaObject.invokeMethod(ed, "finish", Q_ARG("QVariant", True))
                spin(300)
                check(os.path.exists(os.path.join(tmp, "renamed.txt")) and not ed.property("visible"), f"inline rename failed in {mode} view")
                os.rename(os.path.join(tmp, "renamed.txt"), old)
            backend.setCfg("viewMode", "list")
            backend.refresh()

        def check_permission():
            """Protected folders (Program Files): Windows is asked to do it, once, and No changes nothing."""
            from PySide6.QtCore import QObject as _QO
            real = needs_permission, win_file_ops
            d, free = np(os.path.join(tmp, "protected")), np(os.path.join(tmp, "free"))
            os.makedirs(d + "/sub")
            os.makedirs(free)
            for p in (d + "/a.txt", d + "/b.txt", free + "/c.txt"):
                open(p, "w").write("x")
            asked, answered, answer = [], [], [""]

            def settle(n):
                end = time.monotonic() + 30
                while time.monotonic() < end:
                    spin(20)
                    if len(answered) >= n and not backend.busy and not backend._bulk_busy:
                        break
                spin(200)
                check(len(asked) == len(answered) == n, f"Windows was asked {len(asked)} times, not {n}: {asked} {answered}")
                check(answered[-1] == answer[0], f"Windows answered {answered[-1]!r} to {asked[-1]}")

            def fake(ops, hwnd=0, recycle=False):
                asked.append(ops)
                answered.append(do(ops, hwnd, recycle))
                return answered[-1]

            def do(ops, hwnd, recycle):
                if answer[0]:
                    return answer[0]
                if IS_WIN:                       # the real thing: no prompt, as this folder isn't really protected
                    return real[1](ops, hwnd, recycle)
                for op in ops:
                    if op[0] == "new folder":
                        os.mkdir(op[1] + "/" + op[2])
                    elif op[0] == "new file":
                        open(op[1] + "/" + op[2], "x").close()
                    elif op[0] == "rename":
                        os.rename(op[1], os.path.dirname(op[1]) + "/" + op[2])
                    elif op[0] == "delete":
                        force_remove(op[1])
                    else:
                        t = op[2] + "/" + (op[3] or os.path.basename(op[1]))
                        shutil.move(op[1], t) if op[0] == "move" else shutil.copy(op[1], t)
                return ""
            globals()["needs_permission"] = lambda p, what: (np(p) if what != "remove" else np(os.path.dirname(p))) == d
            globals()["win_file_ops"] = fake
            kio = backend.state["cfg"].get("useKioTransfers", True)
            backend.setCfg("useKioTransfers", False)
            try:
                backend.navigate(d)
                backend.newFolder()
                spin(300)
                dlg = root.findChild(_QO, "renameDialog")
                check(dlg.property("opened") and not asked, "no question for the new folder's name")
                field = root.findChild(_QO, "renameField")
                field.setProperty("text", "sub")
                QMetaObject.invokeMethod(dlg, "save")
                spin(100)
                check(dlg.property("opened") and not asked, "a taken name was accepted")
                SELFTEST_LOG[:] = [m for m in SELFTEST_LOG if "already exists" not in m]      # that one was meant
                field.setProperty("text", "Made")
                QMetaObject.invokeMethod(dlg, "save")
                settle(1)
                check(os.path.isdir(d + "/Made") and not dlg.property("opened"), "the new folder wasn't made")
                check(backend.files.selectedPaths() == [d + "/Made"], f"selected {backend.files.selectedPaths()}")
                check(backend.newWithPermission(d, "empty.txt", False), "a new file was refused")
                settle(2)
                check(os.path.isfile(d + "/empty.txt") and os.path.getsize(d + "/empty.txt") == 0, "the new file wasn't made")
                backend.rename(d + "/a.txt", "a2.txt")
                settle(3)
                check(os.path.exists(d + "/a2.txt") and not os.path.exists(d + "/a.txt"), "not renamed")
                backend._start_op("copy", [free + "/c.txt", d + "/b.txt"], d)
                settle(4)
                check(os.path.exists(d + "/c.txt") and os.path.exists(d + "/b (1).txt"), f"not copied in: {os.listdir(d)}")
                backend._start_op("move", [d + "/b.txt", d + "/b (1).txt"], free)
                settle(5)
                check(sorted(os.listdir(free)) == ["b (1).txt", "b.txt", "c.txt"], f"not moved out: {os.listdir(free)}")
                backend.bulkRenameBegin([d + "/a2.txt", d + "/c.txt"])
                spin(200)
                check(backend.bulkRename({"mode": "add", "before": "new "}), "bulk rename refused")
                settle(6)
                check(os.path.exists(d + "/new a2.txt") and os.path.exists(d + "/new c.txt"), f"bulk rename: {os.listdir(d)}")
                before = sorted(os.listdir(d))
                answer[0] = "cancelled"
                backend._start_op("delete", [d + "/Made"])
                settle(7)
                backend.rename(d + "/Made", "Other")
                settle(8)
                check(sorted(os.listdir(d)) == before, "something changed after No in the prompt")
                answer[0] = ""
                backend._start_op("delete", [d + "/Made", d + "/new c.txt"])
                settle(9)
                check(sorted(os.listdir(d)) == ["empty.txt", "new a2.txt", "sub"], f"not deleted: {os.listdir(d)}")
            finally:
                globals()["needs_permission"], globals()["win_file_ops"] = real
                backend.setCfg("useKioTransfers", kio)
                backend.navigate(tmp)
            if IS_WIN:                           # the look at the folder's rights itself
                check(not needs_permission(d, "folder") and not needs_permission(d + "/sub", "remove"), "a free folder looks protected")
                me = os.environ["USERNAME"]
                w = d.replace("/", "\\")
                r = subprocess.run(["icacls", w, "/deny", me + ":(AD)"], capture_output=True, text=True)
                try:
                    if not needs_permission(d, "folder"):
                        acl = subprocess.run(["icacls", w], capture_output=True, text=True).stdout
                        made = ""
                        try:
                            os.mkdir(d + "/try")
                        except OSError as ex:
                            made = str(ex)
                        check(False, f"a protected folder looks free: {me} {r.stdout!r} {r.stderr!r} {acl!r} mkdir: {made!r}")
                finally:
                    subprocess.run(["icacls", d.replace("/", "\\"), "/remove:d", me], capture_output=True)

        def check_bulk_rename():
            """Several items at once: the names, clashes, swaps, all or nothing, and undo."""
            def names(old, **o):
                got, err = bulk_rename_names([{"name": n, "isDir": n.startswith("dir"), "modified": 0} for n in old], o)
                return err or got
            for got, want in (
                (names(["IMG_1.JPG", "img_2.jpg"], find="img_", replace="Trip "), ["Trip 1.JPG", "Trip 2.jpg"]),
                (names(["IMG_1.JPG", "img_2.jpg"], find="img_", replace="Trip ", matchCase=True), ["IMG_1.JPG", "Trip 2.jpg"]),
                (names(["a.b.txt"], find=".", replace="-"), ["a-b.txt"]),
                (names(["a.jpeg", "jpeg.png", "README"], find="jpeg", replace="jpg", scope="ext"), ["a.jpg", "jpeg.png", "README"]),
                (names(["a.jpeg", "jpeg.png"], find="jpeg", replace="jpg", scope="all"), ["a.jpg", "jpg.png"]),
                (names(["2026-12 bill.pdf"], find=r"(\d+)-(\d+) (.+)", replace="$3 $2-$1", regex=True), ["bill 12-2026.pdf"]),
                (names(["a.txt"], find="a", replace=r"\1$1"), [r"\1$1.txt"]),
                (names(["x.txt", "x.tar.gz", "dir.one"], mode="number", pattern="Doc {n}", start="9"),
                 ["Doc 09.txt", "Doc 10.tar.gz", "Doc 11"]),
                (names(["x.txt", "y.txt"], mode="number", pattern="{nnn} {name}"), ["001 x.txt", "002 y.txt"]),
                (names(["x.txt", "y.txt"], mode="number", pattern="Same"), ["Same 1.txt", "Same 2.txt"]),
                (names(["x.txt", "x.pdf"], mode="number", pattern="Same"), ["Same.txt", "Same.pdf"]),
                (names(["a.txt", ".hidden"], mode="add", before="old ", after=" {n}"), ["old a 1.txt", "old .hidden 2"]),
                (names(["my_file%20 name.TXT"], tidy=True, case="title"), ["My File Name.TXT"]),
                (names(["DON'T stop.txt", "élan vital.txt"], case="title"), ["Don't Stop.txt", "Élan Vital.txt"]),
                (names(["12 MONKEYS.mkv"], case="sentence"), ["12 Monkeys.mkv"]),
                (names([" as it is .txt"], find="zzz", replace="y"), [" as it is .txt"]),
            ):
                check(got == want, f"new names {got}, expected {want}")
            check("regular expression" in names(["a"], find="(", regex=True), "a broken regular expression isn't reported")
            check("replacement" in names(["a"], find="a", replace="$5", regex=True), "a missing group isn't reported")

            d = np(os.path.join(tmp, "bulk"))
            os.makedirs(d)
            at = lambda *n: [d + "/" + x for x in n]

            def fill(*ns):
                for n in os.listdir(d):
                    shutil.rmtree(d + "/" + n) if os.path.isdir(d + "/" + n) else os.remove(d + "/" + n)
                for n in ns:
                    open(d + "/" + n, "w").write(n)

            def look():
                return {n: open(d + "/" + n).read() for n in sorted(os.listdir(d))}

            def swap(pairs):
                return run_renames(bulk_rename_steps([(d + "/" + a, d + "/" + b) for a, b in pairs]))
            fill("a", "b", "c")
            check(swap([("a", "b"), ("b", "c"), ("c", "a")]) == "" and look() == {"a": "c", "b": "a", "c": "b"}, f"names going round: {look()}")
            fill("a", "b")
            check(swap([("a", "A")]) == "" and sorted(os.listdir(d)) == ["A", "b"], f"only the case: {os.listdir(d)}")
            fill("a", "b", "c", "taken")
            why = swap([("a", "b"), ("b", "a"), ("c", "taken")])
            check("taken" in why and look() == {n: n for n in ("a", "b", "c", "taken")}, f"all or nothing: {why!r} {look()}")
            why = swap([("a", "z"), ("gone", "y")])
            check("gone" in why and "z" not in look(), f"a file that vanished: {why!r}")
            probs = lambda new, there=(): bulk_rename_problems([{"path": p, "name": os.path.basename(p), "isDir": False}
                                                                for p in at("a.txt", "b.txt")], new, {d: ["a.txt", "b.txt", *there]})
            check(all(probs(["x.txt", "x.txt"])), "two items with one name not seen")
            check(probs(["b.txt", "a.txt"]) == ["", ""], "swapping names counts as a clash")
            check(probs(["c.txt", "b.txt"], ["c.txt"])[0] and probs(["b.txt", "b.txt"])[0], "a taken name not seen")
            check(probs([".txt", "a/b.txt"])[1] and probs(["  ", "b.txt"])[0], "a bad name not seen")

            # through the window, with a starred file inside a renamed folder
            fill("IMG_1.txt", "IMG_2.txt", "other.txt")
            os.makedirs(d + "/IMG_dir")
            star = d + "/IMG_dir/in.txt"
            open(star, "w").write("x")
            backend.state["starred"].append(star)
            backend.navigate(d)
            backend.files.selectAll()
            spin(200)
            QMetaObject.invokeMethod(root, "renameSelected")
            spin(400)
            dlg = root.findChild(QObject, "bulkRename")
            check(dlg is not None and dlg.property("opened"), "F2 on several items doesn't open the rename window")
            check(not dlg.property("ready"), "Rename can be pressed with nothing to rename")
            root.findChild(QObject, "bulkFind").setProperty("text", "img_")
            root.findChild(QObject, "bulkReplace").setProperty("text", "Trip ")
            spin(200)
            status = root.findChild(QObject, "bulkStatus").property("text")
            check(dlg.property("ready") and status == "3 of 4 will be renamed", f"rename window says {status!r}")

            def wait():
                for _ in range(200):
                    spin(20)
                    if not backend._bulk_busy:
                        break
                spin(300)
            before = sorted(os.listdir(d))
            QMetaObject.invokeMethod(dlg, "apply")
            wait()
            check(sorted(os.listdir(d)) == ["Trip 1.txt", "Trip 2.txt", "Trip dir", "other.txt"], f"after renaming: {os.listdir(d)}")
            check(not dlg.property("visible"), "the rename window stays open")
            check(sorted(map(os.path.basename, backend.files.selectedPaths())) == ["Trip 1.txt", "Trip 2.txt", "Trip dir"],
                  f"selected after renaming: {backend.files.selectedPaths()}")
            check(d + "/Trip dir/in.txt" in backend.state["starred"], "the star didn't follow the folder")
            check(backend.undoRenameCount == 3, "nothing to undo")
            backend.undoBulkRename()
            wait()
            check(sorted(os.listdir(d)) == before and star in backend.state["starred"], f"after undo: {os.listdir(d)}")
            check(backend.undoRenameCount == 0, "undo offered twice")
            backend.state["starred"].remove(star)
            backend._save_state()
            backend.navigate(tmp)
            spin()
            shutil.rmtree(d)
            backend.refresh()

        def check_conflict_prompt():
            """The name-clash question is part of its copy in the transfers window, not a dialog behind it."""
            src, dst = np(os.path.join(tmp, "clash-src")), np(os.path.join(tmp, "clash-dst"))
            put = lambda *p, text: (os.makedirs(os.path.dirname(os.path.join(*p)), exist_ok=True),
                                    open(os.path.join(*p), "w").write(text))
            read = lambda *p: open(os.path.join(*p)).read()
            for n in ("one.txt", "two.txt", "three.txt"):
                put(src, "Photos", n, text="new " + n)
                put(dst, "Photos", n, text="old " + n)
            put(src, "note.txt", text="new note")
            put(dst, "note.txt", text="old note")
            tw = next(w_ for w_ in QGuiApplication.topLevelWindows() if w_.objectName() == "transfers"
                      and w_.property("owner") == root)

            def find(item, test):
                if test(item):
                    return item
                return next((f for f in (find(c, test) for c in item.childItems()) if f), None)

            def asked(name):
                for _ in range(200):
                    spin(20)
                    if backend.conflict.get("name") == name:
                        break
                spin(200)
                panel = find(tw.contentItem(), lambda i: i.objectName() == "conflictPanel")
                check(backend.conflict.get("name") == name and panel and panel.isVisible() and panel.isEnabled() and tw.isVisible(),
                      f"no question about {name} in the transfers window: {backend.conflict}")
                check(name in tw.title(), f"the transfers window's title doesn't ask: {tw.title()!r}")
                return panel

            def press(panel, text):
                btn = find(panel, lambda i: i.property("text") == text and i.metaObject().indexOfSignal("clicked()") >= 0)
                check(btn, f"no {text} button")
                btn.clicked.emit()

            def finished():
                for _ in range(300):
                    spin(20)
                    if not backend._jobs:
                        break
                spin(400)
                check(not backend._jobs and not tw.isVisible(), "the copy didn't finish after the question")

            shot_ = os.environ.get("HARBOUR_SELFTEST_SHOT")
            backend._start_op("copy", [np(os.path.join(src, "note.txt"))], dst)
            panel = asked("note.txt")
            if shot_:
                tw.grabWindow().save(shot_ + "-clash-file.png")
            size = tw.geometry()
            tw.close()                       # closing the window mustn't hide the question for good
            spin(200)
            check(tw.isVisible(), "closing the transfers window hid the question")
            tw.showNormal()
            tw.setGeometry(size)             # the off-screen platform forgets the size when minimised
            press(panel, "Keep Both")
            finished()
            check(read(dst, "note.txt") == "old note" and len(os.listdir(dst)) == 3, f"Keep Both: {os.listdir(dst)}")

            # a folder: Merge, then one answer for all the files in it
            backend._start_op("copy", [np(os.path.join(src, "Photos"))], dst)
            panel = asked("Photos")
            if shot_:
                tw.grabWindow().save(shot_ + "-clash-folder.png")
            press(panel, "Merge")
            panel = asked("one.txt")
            find(panel, lambda i: i.objectName() == "conflictApplyAll").toggled.emit(True)
            press(panel, "Replace")
            finished()
            check(all(read(dst, "Photos", n) == "new " + n for n in ("one.txt", "two.txt", "three.txt")), "Replace for all didn't")

            put(src, "note.txt", text="newer note")
            backend._start_op("copy", [np(os.path.join(src, "note.txt"))], dst)
            press(asked("note.txt"), "Cancel")
            finished()
            check(read(dst, "note.txt") == "old note", "Cancel replaced the file")

            backend._start_op("copy", [np(os.path.join(src, "note.txt"))], dst)
            asked("note.txt")
            backend.cancelJob(list(backend._jobs)[-1])      # Stop also takes the question down
            finished()
            check(not backend.conflict, "the question stayed after Stop")
            shutil.rmtree(src)
            shutil.rmtree(dst)

        def check_parallel_jobs():
            big = np(os.path.join(tmp, "big"))
            os.makedirs(big, exist_ok=True)
            for n in ("a.bin", "b.bin"):
                with open(os.path.join(big, n), "wb") as f:
                    f.write(os.urandom(1 << 20) * 24)        # 24 MB each
            d1, d2 = np(os.path.join(tmp, "dest1")), np(os.path.join(tmp, "dest2"))
            os.makedirs(d1, exist_ok=True)
            os.makedirs(d2, exist_ok=True)
            backend._start_op("copy", [np(os.path.join(big, "a.bin"))], d1)
            j1 = list(backend._jobs)[-1]
            backend.pauseJob(j1)
            spin(500)                                  # the window is up with one copy …
            tw_ = [w_ for w_ in QGuiApplication.topLevelWindows() if w_.objectName() == "transfers"]
            h1 = tw_[0].height() if tw_ else 0
            backend._start_op("copy", [np(os.path.join(big, "b.bin"))], d2)   # … then a second one joins it
            check(len(backend._jobs) == 2 and backend.jobModel.count == 2, "the second copy didn't start alongside the first")
            j2 = list(backend._jobs)[-1]
            backend.pauseJob(j2)
            check(backend.jobModel._rows[0]["jobId"] == j2, "the newest copy isn't at the top of the transfers window")
            spin(500)
            if tw_:
                g_ = tw_[0].screen().availableGeometry()
                print(f"transfers window: {h1} -> {tw_[0].geometry()} on {g_}", file=sys.stderr)
                check(tw_[0].height() > h1 + 60, f"the window didn't grow for the second copy: {h1} -> {tw_[0].height()}")
                check(tw_[0].y() + tw_[0].height() <= g_.bottom() + 1, f"the window runs off the screen: {tw_[0].geometry()}")
                if os.environ.get("HARBOUR_SELFTEST_SHOT"):
                    tw_[0].grabWindow().save(os.environ["HARBOUR_SELFTEST_SHOT"] + "-two-copies.png")
            check(backend._jobs[j1]["paused_at"] > 0, "pause didn't take")
            tws = [w_ for w_ in QGuiApplication.topLevelWindows() if w_.objectName() == "transfers"]
            check(len(tws) == 1 and tws[0].isVisible() and "2 running actions" in tws[0].title(),
                  f"transfers window: {[(w_.title(), w_.isVisible()) for w_ in tws]}")
            before = backend._jobs[j1]["done"]
            spin(600)
            check(backend._jobs.get(j1) and backend._jobs[j1]["done"] - before <= (1 << 20), "paused copy kept going")
            backend.resumeJob(j1)
            backend.cancelJob(j2)
            for _ in range(400):
                spin(30)
                if not backend._jobs:
                    break
            spin(300)
            check(not backend._jobs and backend.jobModel.count == 0, f"jobs left over: {list(backend._jobs)}")
            check(os.path.getsize(os.path.join(d1, "a.bin")) == 24 << 20, "resumed copy incomplete")
            print("copied with " + FAST_COPY["how"], file=sys.stderr)
            if IS_WIN:
                check(bool(backend.sysProgress.tb), f"no taskbar progress: {backend.sysProgress.tb!r}")
            check(FAST_COPY["how"] == "CopyFileEx" if IS_WIN else FAST_COPY["how"] in ("reflink", "copy_file_range", "read/write"),
                  f"copied with {FAST_COPY['how']!r}")
            check(open(os.path.join(d1, "a.bin"), "rb").read() == open(os.path.join(big, "a.bin"), "rb").read(),
                  "the copy isn't identical")
            check(not os.path.exists(os.path.join(d2, "b.bin")), "stopped copy left a partial file")
            check(time_left_text(150) == "About 2 minutes and 30 seconds", time_left_text(150))
            check(time_left_text(3) == "A few seconds" and time_left_text(45) == "About 45 seconds", time_left_text(45))
            fake = {"paused_at": 0.0, "total": 100.0, "done": 0.0}
            backend._sample_speed(fake)
            fake["s_t"] -= 1.0
            fake["done"] = 40.0
            backend._sample_speed(fake)
            check(abs(fake["speed"] - 40.0) < 2 and fake["graph"] == [(0.4, fake["speed"])], f"speed sample: {fake}")
            check(kio_fuse_url("/run/user/1000/kio-fuse-AbCd/smb/nas/media/a b.txt") == "smb://nas/media/a%20b.txt",
                  kio_fuse_url("/run/user/1000/kio-fuse-AbCd/smb/nas/media/a b.txt"))

        def check_vanishing_source():
            """A folder deleted from the source while it's being copied is skipped, and the copy
            carries on with everything else (it used to stop and throw away what it had copied)."""
            src = np(os.path.join(tmp, "vanish-src"))
            dst = np(os.path.join(tmp, "vanish-dst"))
            for sub in ("one", "two", "three", "four"):
                os.makedirs(os.path.join(src, sub, "deeper"))
                for n in ("a.txt", "b.txt"):
                    with open(os.path.join(src, sub, n), "w") as f:
                        f.write(sub * 1000)
                with open(os.path.join(src, sub, "deeper", "c.txt"), "w") as f:
                    f.write(sub)
            os.makedirs(dst)
            real = copy_file_fast
            hit = {"first": None, "gone": []}

            def deleting_copy(a, b, prog):
                if hit["first"] is None:          # first file copied: delete two folders not started yet
                    hit["first"] = os.path.relpath(a, src).split(os.sep)[0]
                    for sub in ("one", "two", "three", "four"):
                        if sub != hit["first"] and not os.path.exists(os.path.join(dst, "vanish-src", sub)) \
                                and len(hit["gone"]) < 2:
                            shutil.rmtree(os.path.join(src, sub))
                            hit["gone"].append(sub)
                return real(a, b, prog)
            msgs = []
            catch = lambda m: msgs.append(m)
            backend.errorMessage.connect(catch)
            globals()["copy_file_fast"] = deleting_copy
            try:
                backend._start_op("copy", [src], dst)
                for _ in range(300):
                    spin(30)
                    if not backend._jobs:
                        break
                spin(200)
            finally:
                globals()["copy_file_fast"] = real
                backend.errorMessage.disconnect(catch)
                SELFTEST_LOG[:] = [m for m in SELFTEST_LOG if "Copied the rest, but skipped" not in m]
            out = os.path.join(dst, "vanish-src")
            check(len(hit["gone"]) == 2, f"test setup: deleted {hit['gone']}")
            left = sorted(set(("one", "two", "three", "four")) - set(hit["gone"]))
            for sub in left:
                for rel in ("a.txt", "b.txt", os.path.join("deeper", "c.txt")):
                    check(os.path.isfile(os.path.join(out, sub, rel)), f"{sub}/{rel} wasn't copied after a folder vanished")
            check(not backend._jobs, "the copy didn't finish")
            check(any("Copied the rest, but skipped" in m and all(g in m for g in hit["gone"]) for m in msgs),
                  f"skipped folders not reported: {msgs}")
            check(source_problem(FileNotFoundError(2, "gone"), os.path.join(src, "nope")).startswith("no longer"),
                  "a missing source isn't treated as skippable")
            check(source_problem(OSError(errno.ENOSPC, "full"), os.path.join(src, left[0], "a.txt")) == "",
                  "a full destination would be skipped instead of stopping the copy")
            # a move that couldn't read one file removes what it copied but leaves that file
            mv = np(os.path.join(tmp, "vanish-move"))
            os.makedirs(os.path.join(mv, "sub"))
            for rel in ("x.txt", "keep.txt", os.path.join("sub", "y.txt")):
                with open(os.path.join(mv, rel), "w") as f:
                    f.write("x")
            backend._finish_move(mv, [mv], [(os.path.join(mv, "keep.txt"), "couldn't be read"),
                                            (os.path.join(mv, "gone.txt"), "no longer there")])
            check(os.path.isfile(os.path.join(mv, "keep.txt")) and not os.path.exists(os.path.join(mv, "x.txt"))
                  and not os.path.exists(os.path.join(mv, "sub")), f"move clean-up: {list(os.walk(mv))}")
            backend._finish_move(mv, [mv], [])
            check(not os.path.exists(mv), "move clean-up left the source folder")
            shutil.rmtree(src, ignore_errors=True)
            shutil.rmtree(dst, ignore_errors=True)

        def check_compress():
            croot = np(os.path.join(tmp, "zipme"))
            os.makedirs(os.path.join(croot, "Photos", "deep"))
            open(os.path.join(croot, "Photos", "deep", "a.txt"), "w").write("hello")
            open(os.path.join(croot, "Photos", "b.bin"), "wb").write(os.urandom(300_000))
            open(os.path.join(croot, "report.pdf"), "w").write("pdf")
            backend.navigate(croot)
            spin(300)
            check(backend.compressName([os.path.join(croot, "report.pdf")], "zip") == "report.zip", "single file name")
            check(backend.compressName([os.path.join(croot, "Photos"), os.path.join(croot, "report.pdf")], "tar.gz")
                  == "zipme.tar.gz", "several items name")
            fmts = ["zip", "tar.gz", "tar.xz"] + (["7z"] if seven_zip_tool() else [])
            for fmt in fmts:
                backend.compressPaths([os.path.join(croot, "Photos"), os.path.join(croot, "report.pdf")], fmt)
                for _ in range(500):
                    spin(20)
                    if not backend._jobs:
                        break
                out = os.path.join(croot, "zipme." + fmt)
                check(os.path.isfile(out), f"no {fmt} archive")
                chk = tempfile.mkdtemp(prefix="harbour-unzip-")
                _extract_into(out, chk)
                check(open(os.path.join(chk, "Photos", "deep", "a.txt")).read() == "hello", f"{fmt}: a.txt wrong")
                check(open(os.path.join(chk, "Photos", "b.bin"), "rb").read()
                      == open(os.path.join(croot, "Photos", "b.bin"), "rb").read(), f"{fmt}: b.bin differs")
                check(os.path.isfile(os.path.join(chk, "report.pdf")), f"{fmt}: report.pdf missing")
                shutil.rmtree(chk, ignore_errors=True)
            sel = backend.files.selectedPaths()
            check([os.path.basename(x) for x in sel] == ["zipme." + fmts[-1]], f"new archive not selected: {sel}")
            # the same name again gets a number, a single folder is named after itself
            backend.compressPaths([os.path.join(croot, "Photos")], "zip")
            backend.compressPaths([os.path.join(croot, "Photos")], "zip")
            for _ in range(500):
                spin(20)
                if not backend._jobs:
                    break
            check(os.path.isfile(os.path.join(croot, "Photos.zip")) and os.path.isfile(os.path.join(croot, "Photos (1).zip")),
                  f"numbered names: {sorted(os.listdir(croot))}")
            # stopping removes the half-written archive
            open(os.path.join(croot, "huge.bin"), "wb").write(os.urandom(48 << 20))
            backend.compressPaths([os.path.join(croot, "huge.bin")], "zip")
            spin(30)
            for j in list(backend._jobs):
                backend.cancelJob(j)
            for _ in range(500):
                spin(20)
                if not backend._jobs:
                    break
            check(not os.path.exists(os.path.join(croot, "huge.zip")), "stopped compress left a partial archive")
            print("compressed: " + ", ".join(fmts), file=sys.stderr)

        def check_pdf_tools():
            from PySide6.QtCore import QObject as _QO, QEvent as _QE
            from PySide6.QtGui import QKeyEvent

            def key(k, mods):                      # QtTest isn't in the Windows build
                for t in (_QE.Type.KeyPress, _QE.Type.KeyRelease):
                    QGuiApplication.sendEvent(root, QKeyEvent(t, k, mods))
            import logging
            from pypdf import PdfReader
            logging.getLogger("pypdf").setLevel(logging.ERROR)
            pd = np(os.path.join(tmp, "pdfs"))
            os.makedirs(pd)
            write_pdf(os.path.join(pd, "a letter.pdf"), "first document")
            shutil.copy(os.path.join(tmp, "photo.png"), os.path.join(pd, "scan.png"))
            open(os.path.join(pd, "notes.md"), "w").write("# Notes\n\nSome *text* for the PDF.\n")
            # a PDF gets a first-page thumbnail
            pic = pdf_first_page(os.path.join(pd, "a letter.pdf"), 120)
            check(not pic.isNull() and pic.width() == 120 and pic.height() == 40, f"pdf thumb {pic.width()}x{pic.height()}")
            check(pic.pixelColor(2, 2).name() == "#ffffff", "pdf thumb not on white")
            # thumbnails are kept on disk, so a folder (say on a network share) is rendered once
            lp = os.path.join(pd, "a letter.pdf")
            t1 = cached_pdf_thumb(lp, "selftest", 60)
            n_cached = sum(len(fs) for _, _, fs in os.walk(THUMB_DIR))
            t2 = cached_pdf_thumb(lp, "selftest", 60)
            check(not t1.isNull() and t2.width() == t1.width() and n_cached > 0, f"thumb cache {t1.width()} {t2.width()} {n_cached}")
            # ...drawn by a helper process, so QtPdf can't hold up the window
            check(PDF_WORKERS.used > 0, f"PDF thumbnails weren't drawn by a helper (failures {PDF_WORKERS.failures})")
            check(not is_network_path(lp), "a temp folder counted as a network share")
            # a folder on a network share is read on another thread, then shown
            backend.navigate(tmp)
            spin(100)
            _NET_CACHE["at"] = time.time()
            _NET_CACHE["dirs"][pd] = True
            backend.navigate(pd)
            check(backend.listing and backend.files.count == 0, "network folder wasn't listed on a thread")
            for _ in range(30):
                spin(100)
                if not backend.listing:
                    break
            check(not backend.listing and any(x["name"] == "a letter.pdf" for x in backend.files._all),
                  f"network folder listing didn't arrive: {[x['name'] for x in backend.files._all]}")
            _NET_CACHE["dirs"].clear()
            backend.navigate(tmp)
            spin(100)
            backend.navigate(pd)
            spin(400)
            e = [x for x in backend.files._all if x["name"] == "a letter.pdf"][0]
            check(e.get("onNetwork") is False, f"onNetwork {e.get('onNetwork')}")
            check(e["isPdf"] and e["thumb"].startswith("image://pdfthumb/"), f"pdf entry: {e['thumb']}")
            # list and details views: never a blank icon for a PDF (thumbnail, theme icon or a drawn page)
            from PySide6.QtCore import QSize as _QS
            prov = IconProvider()
            for nm in ("application-pdf", "no-such-icon-at-all"):
                pm_ = prov.requestPixmap(nm, _QS(), _QS(26, 26))
                check(visible_pixmap(pm_), f"blank icon for {nm}")
            # .pub and the like: the type's default icon, also when the first file of the type is gone
            pub = QMimeDatabase().mimeTypeForName("application/vnd.ms-publisher")
            if pub.isValid():
                check(pub.genericIconName() in icon_fallbacks("application-vnd.ms-publisher"),
                      f"no general icon for .pub: {icon_fallbacks('application-vnd.ms-publisher')}")
            if IS_WIN:
                import winreg
                cls = "Software\\Classes\\"
                dll = os.path.join(os.environ["SystemRoot"], "System32", "shell32.dll")
                made = [".hbtest", "Harbour.Test\\DefaultIcon", "Harbour.Test"]
                try:
                    winreg.SetValue(winreg.HKEY_CURRENT_USER, cls + made[0], winreg.REG_SZ, "Harbour.Test")
                    winreg.SetValue(winreg.HKEY_CURRENT_USER, cls + made[1], winreg.REG_SZ, dll + ",13")
                    unknown = win_type_icon(".no-such-type", 48)
                    typed = win_type_icon(".hbtest", 48)
                    check(unknown is not None, "no default icon for an unknown file type")
                    check(typed is not None and typed.width() == 48 and typed != unknown,
                          "a file type's registered icon wasn't found")
                    ids = []
                    for nm in ("one.hbtest", "two.hbtest"):
                        fp = np(os.path.join(tmp, nm))
                        open(fp, "w").close()
                        ids.append("path:" + base64.urlsafe_b64encode(fp.encode()).decode())
                    before = prov.requestPixmap(ids[0], _QS(), _QS(48, 48)).toImage()
                    os.remove(os.path.join(tmp, "one.hbtest"))
                    for id_, px in ((ids[0], 40), (ids[1], 56), (ids[1], 48)):
                        got = prov.requestPixmap(id_, _QS(), _QS(px, px))
                        check(visible_pixmap(got) and got.toImage() != drawn_file_icon(px, px).toImage(),
                              f"drawn page instead of the type's icon at {px}")
                    check(visible_image(before), "blank icon for a file with a registered type")
                    os.remove(os.path.join(tmp, "two.hbtest"))
                finally:
                    for k in made:
                        try:
                            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, cls + k)
                        except OSError:
                            pass
            vm0 = backend.state["cfg"]["viewMode"]
            for vm in ("list", "compact"):
                backend.setCfg("viewMode", vm)
                spin(600)
                if os.environ.get("HARBOUR_SELFTEST_SHOT"):
                    root.grabWindow().save(os.environ["HARBOUR_SELFTEST_SHOT"] + f"-pdf-{vm}.png")
            # switching views while many PDF thumbnails load must not crash
            for i in range(40):
                write_pdf(os.path.join(pd, f"bill {i:02d}.pdf"), f"bill {i}")
            backend.refresh()
            spin(300)
            for r in range(4):
                for vm in ("grid", "list", "compact"):
                    backend.setCfg("viewMode", vm)
                    spin(60 if r % 2 else 400)
            for i in range(40):
                os.remove(os.path.join(pd, f"bill {i:02d}.pdf"))
            backend.setCfg("viewMode", vm0)
            backend.refresh()
            spin(200)
            three = [os.path.join(pd, n) for n in ("a letter.pdf", "scan.png", "notes.md")]
            check(backend.pdfCount(three) == 3 and backend.pdfName(three) == "a letter (merged).pdf", backend.pdfName(three))
            opened = []
            backend.openPath = opened.append           # don't start a real PDF app
            backend.mergeToPdf(three)
            for _ in range(500):
                spin(20)
                if not backend._jobs:
                    break
            out = os.path.join(pd, "a letter (merged).pdf")
            check(os.path.isfile(out) and len(PdfReader(out).pages) == 3, "merged PDF should have 3 pages")
            check("first document" in (PdfReader(out).pages[0].extract_text() or ""), "page 1 text lost")
            md_text = PdfReader(out).pages[2].extract_text() or ""
            print(f"markdown page text: {md_text[:60]!r}", file=sys.stderr)
            check("Notes" in md_text or IS_WIN, "markdown page text missing")
            sel = backend.files.selectedPaths()
            check([os.path.basename(x) for x in sel] == ["a letter (merged).pdf"], f"merged PDF not selected: {sel}")
            check([os.path.basename(x) for x in opened] == ["a letter (merged).pdf"], f"merged PDF not opened: {opened}")
            # each page is as large as its picture (A3 stays A3, 72 DPI is taken as it is)
            from PySide6.QtGui import QImage
            sizes = []
            shots = (("a3.jpg", 3508, 4961, 300, (842, 1191)), ("a3 wide.png", 3307, 2339, 200, (1191, 842)),
                     ("a3 no dpi.jpg", 4961, 3508, 0, (1191, 842)), ("a3 fine.jpg", 7016, 9921, 600, (842, 1191)),
                     ("a4.jpg", 2480, 3508, 300, (595, 842)), ("a4 fine.jpg", 4961, 7016, 600, (595, 842)),
                     ("upscaled.jpg", 2480, 1748, 72, (2480, 1748)), ("upscaled 96.png", 2480, 1748, 96, (1860, 1311)),
                     ("no dpi.jpg", 2000, 1300, 0, (2000, 1300)), ("camera.jpg", 6000, 4000, 300, (1440, 960)),
                     ("cropped a3.jpg", 4700, 3300, 300, (1128, 792)))
            a3d = os.path.join(tmp, "a3")
            os.makedirs(a3d)
            for nm, w, h, dpi, _page in shots:
                img = QImage(w, h, QImage.Format.Format_RGB32)
                img.fill(0xff336699)
                img.setDotsPerMeterX(round((dpi or 72) / 0.0254))
                img.setDotsPerMeterY(round((dpi or 72) / 0.0254))
                check(img.save(os.path.join(a3d, nm)), f"couldn't write {nm}")
                if not dpi:                            # a JPEG whose header says it has no DPI
                    with open(os.path.join(a3d, nm), "r+b") as f:
                        check(f.read(11)[6:] == b"JFIF\0", "unexpected JPEG header")
                        f.seek(13)
                        f.write(b"\0\0\1\0\1")
            a3_out = os.path.join(a3d, "out.pdf")
            merge_to_pdf([os.path.join(a3d, s[0]) for s in shots], a3_out, lambda i, n: None, lambda: False, [])
            for pg, (nm, *_dims, want) in zip(PdfReader(a3_out).pages, shots):
                sizes.append((nm, round(float(pg.mediabox.width)), round(float(pg.mediabox.height))))
                check(abs(sizes[-1][1] - want[0]) <= 1 and abs(sizes[-1][2] - want[1]) <= 1,
                      f"page size {sizes[-1]}, wanted {want}")
            check(len(sizes) == len(shots), f"merged pages {sizes}")
            # a DPI that's only in the EXIF data counts too (here 250 DPI, so A3)
            import struct
            img = QImage(4134, 2923, QImage.Format.Format_RGB32)
            img.fill(0xff336699)
            exif_jpg = os.path.join(a3d, "exif.jpg")
            check(img.save(exif_jpg), "couldn't write exif.jpg")
            tiff = (b"MM\0*" + struct.pack(">IH", 8, 3) + struct.pack(">HHII", 0x011a, 5, 1, 50)
                    + struct.pack(">HHII", 0x011b, 5, 1, 50) + struct.pack(">HHIHH", 0x0128, 3, 1, 2, 0)
                    + struct.pack(">I", 0) + struct.pack(">II", 250, 1))
            with open(exif_jpg, "rb") as f:
                raw = f.read()
            with open(exif_jpg, "wb") as f:
                f.write(raw[:2] + b"\xff\xe1" + struct.pack(">H", len(tiff) + 8) + b"Exif\0\0" + tiff + raw[2:])
            exif_out = os.path.join(a3d, "exif.pdf")
            merge_to_pdf([exif_jpg], exif_out, lambda i, n: None, lambda: False, [])
            box = PdfReader(exif_out).pages[0].mediabox
            got = (round(float(box.width)), round(float(box.height)))
            check(abs(got[0] - 1191) <= 1 and abs(got[1] - 842) <= 1, f"EXIF DPI ignored: {got}")
            # merging that PDF again keeps its page sizes
            merge_to_pdf([a3_out, os.path.join(a3d, "a4.jpg")], os.path.join(a3d, "again.pdf"),
                         lambda i, n: None, lambda: False, [])
            check(round(float(PdfReader(os.path.join(a3d, "again.pdf")).pages[0].mediabox.height)) in (1190, 1191),
                  "an A3 page in a PDF was resized")
            # a stopped merge opens nothing
            opened.clear()
            backend._on_op_done("pdf", {"errors": [], "paths": [], "admin": [], "cancelled": True})
            check(not opened, f"a stopped merge opened {opened}")
            if libreoffice_tool() and not IS_WIN:
                open(os.path.join(pd, "memo.rtf"), "w").write(r"{\rtf1\ansi Hello from a memo.\par}")
                backend.mergeToPdf([os.path.join(pd, "memo.rtf")])
                for _ in range(1500):
                    spin(20)
                    if not backend._jobs:
                        break
                check("memo" in (PdfReader(os.path.join(pd, "memo.pdf")).pages[0].extract_text() or ""),
                      "rtf via LibreOffice")
            # your own shortcut: Ctrl+Shift+Z merges the selection
            backend.setCfg("shortcuts", {"mergePdf": "Ctrl+Shift+Z"})
            spin(200)
            backend.files.selectPath(np(os.path.join(pd, "scan.png")))
            backend.files.click([i for i, x in enumerate(backend.files._items) if x["name"] == "notes.md"][0], True, False)
            spin(100)
            root.requestActivate()
            QMetaObject.invokeMethod(root, "focusFiles")
            spin(100)
            key(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
            for _ in range(500):
                spin(20)
                if not backend._jobs and any(n.startswith("notes (merged)") or n.startswith("scan (merged)")
                                             for n in os.listdir(pd)):
                    break
            check(any(n.endswith("(merged).pdf") and not n.startswith("a letter") for n in os.listdir(pd)),
                  f"Ctrl+Shift+Z didn't merge: {sorted(os.listdir(pd))}")
            del backend.openPath
            # set a shortcut in Settings by pressing it
            dlg = root.findChild(_QO, "settingsDialog")
            if dlg:
                QMetaObject.invokeMethod(dlg, "openPage", Q_ARG("QVariant", 5))
                spin(400)
                def find_item(it, name):
                    if it.objectName() == name:
                        return it
                    for ch in it.childItems():
                        r = find_item(ch, name)
                        if r is not None:
                            return r
                    return None
                cap = find_item(root.contentItem(), "shortcut-compressZip")
                check(cap is not None, "no shortcut box")
                cap.forceActiveFocus()
                spin(100)
                key(Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
                spin(200)
                check(backend.state["cfg"]["shortcuts"].get("compressZip") == "Ctrl+Alt+K",
                      f"captured {backend.state['cfg']['shortcuts']}")
                QMetaObject.invokeMethod(dlg, "close")
                spin(300)
            backend.setCfg("shortcuts", {"mergePdf": "Ctrl+Shift+Z"})

        def check_picture_shapes():
            """A thumbnail has the shape of its picture, and a phone photo stands the right way up."""
            from PySide6.QtGui import QImage
            sd = np(os.path.join(tmp, "shapes"))
            os.makedirs(sd)

            def photo(name, w, h, turned=False, noise=False):
                img = QImage(w, h, QImage.Format.Format_RGB32)
                img.fill(0x3377aa)
                if noise:                              # too big to load as it is: goes through image_thumb
                    img = QImage(os.urandom(w * h * 4), w, h, w * 4, QImage.Format.Format_RGB32).copy()
                p = os.path.join(sd, name)
                img.save(p, "JPG", 90)
                if turned:                             # EXIF orientation 6: turn a quarter to the right
                    tiff = b"MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01\0\x06\0\0\0\0\0\0"
                    exif = b"Exif\0\0" + tiff
                    raw = open(p, "rb").read()
                    open(p, "wb").write(raw[:2] + b"\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif + raw[2:])
            shapes = {"wide.jpg": 2.0, "tall.jpg": 0.5, "square.jpg": 1.0, "phone.jpg": 0.75, "phone big.jpg": 0.75}
            photo("wide.jpg", 400, 200)
            photo("tall.jpg", 200, 400)
            photo("square.jpg", 300, 300)
            photo("phone.jpg", 400, 300, turned=True)
            photo("phone big.jpg", 800, 600, turned=True, noise=True)
            check(os.path.getsize(os.path.join(sd, "phone big.jpg")) > (96 << 10), "the big photo is too small")

            def walk(it):
                yield it
                for c_ in it.childItems():
                    yield from walk(c_)
            vm0 = backend.state["cfg"]["viewMode"]
            backend.navigate(sd)
            for vm in ("grid", "list", "compact"):
                backend.setCfg("viewMode", vm)
                got = {}
                for _ in range(100):
                    spin(50)
                    got = {}
                    for it in walk(root.contentItem()):
                        if it.objectName() == "thumb" and it.isVisible():
                            url = it.property("source").toString().partition("?")[0]
                            name = (base64.urlsafe_b64decode(url.rpartition("/")[2]).decode() if "imgthumb" in url
                                    else QUrl(url).toLocalFile())
                            got[os.path.basename(name)] = (it.property("shownWidth"), it.property("shownHeight"))
                    if len(got) == len(shapes):
                        break
                check(len(got) == len(shapes), f"{vm}: thumbnails missing, only {sorted(got)}")
                for name, want in shapes.items():
                    w_, h_ = got[name]
                    check(abs(w_ - want * h_) <= 2, f"{vm}: {name} is shown {w_:.0f}x{h_:.0f}, not {want}:1")
                if os.environ.get("HARBOUR_SELFTEST_SHOT"):
                    root.grabWindow().save(os.environ["HARBOUR_SELFTEST_SHOT"] + f"-shapes-{vm}.png")
            backend.setCfg("viewMode", vm0)
            backend.navigate(tmp)

        def check_fit_column():
            from PySide6.QtCore import QObject as _QO
            long_name = "A really quite long file name that wont fit in a small window - final version 2.pdf"
            open(os.path.join(tmp, long_name), "w").write("x")
            backend.setCfg("viewMode", "list")
            backend.navigate(tmp)
            w0 = root.width()
            pane = backend.cfg.get("showDetails", True) if isinstance(backend.cfg, dict) else True
            backend.setCfg("showDetails", False)
            root.setWidth(760)
            spin(500)
            lv = root.findChild(_QO, "detailsList")
            check(lv is not None, "no details list")
            if lv is None:
                return
            QMetaObject.invokeMethod(lv, "fitColumn", Q_ARG("QVariant", "name"))
            spin(300)
            name_w, view_w = lv.property("colName"), lv.property("width")
            print(f"fit column: name {name_w}, view {view_w}, row {lv.property('rowW')}", file=sys.stderr)
            check(name_w > view_w - 200, f"Name column didn't widen in a small window: {name_w} in {view_w}")
            check(lv.property("contentWidth") > view_w, "the list doesn't scroll sideways")
            shot_ = os.environ.get("HARBOUR_SELFTEST_SHOT")
            if shot_:
                lv.setProperty("contentX", 0)
                spin(200)
                root.grabWindow().save(shot_ + "-fit-column.png")
            for k in ("colName", "colDate", "colType"):
                backend.setCfg(k, 0)
            os.remove(os.path.join(tmp, long_name))
            backend.setCfg("showDetails", pane)
            root.setWidth(w0)
            backend.refresh()
            spin(300)

        def check_address_and_colours():
            """The address bar shows (and takes) backslash paths on Windows, and a place keeps the colour picked for it."""
            from PySide6.QtCore import QObject as _QO
            folder = np(os.path.join(tmp, "Folder A"))
            backend.navigate(folder)
            spin(200)
            QMetaObject.invokeMethod(root, "editLocation")
            spin(200)
            field = root.findChild(_QO, "addressField")
            check(field is not None, "no address field")
            shown = field.property("text")
            want = folder.replace("/", "\\") if IS_WIN else folder
            check(shown == want, f"address bar shows {shown!r}, expected {want!r}")
            # clicking the bar again while typing keeps what was typed
            field.setProperty("text", shown + "/sub")
            QMetaObject.invokeMethod(root, "editLocation")
            spin(100)
            check(field.property("text") == shown + "/sub", f"typed text lost on second click: {field.property('text')!r}")
            QMetaObject.invokeMethod(root, "clearSearch")
            # places without a folder path show their own address rather than an empty bar
            backend.navigate("trash:")
            spin(200)
            QMetaObject.invokeMethod(root, "editLocation")
            spin(100)
            check(field.property("text") == "trash:", f"trash address shows {field.property('text')!r}")
            QMetaObject.invokeMethod(root, "clearSearch")
            backend.navigate(tmp)
            backend.navigate(shown_path(folder))
            check(backend.location == folder, f"typed {shown_path(folder)!r}, went to {backend.location!r}")
            if IS_WIN:
                QGuiApplication.clipboard().clear()
                backend.copyText(folder)
                check(QGuiApplication.clipboard().text() == want, f"copied {QGuiApplication.clipboard().text()!r}")
            was_pinned = backend.isPinned(folder)
            backend.pinPaths([folder])
            try:
                backend.setPlaceColor(folder, "#EF4444")
                place = next((p for p in backend.pinned if p["path"] == folder), {})
                check(place.get("color") == "#ef4444", f"place colour not set: {place}")
                with open(CONFIG_DIR / "state.json", encoding="utf-8") as f:
                    saved = json.load(f)
                check(any(p.get("path") == folder and p.get("color") == "#ef4444" for p in saved.get("places", [])),
                      "place colour wasn't saved")
                backend.setPlaceColor(folder, "not a colour")
                check(next(p for p in backend.pinned if p["path"] == folder)["color"] == "#ef4444", "bad colour accepted")
                backend.navigate(tmp)
                spin(300)
                shot_ = os.environ.get("HARBOUR_SELFTEST_SHOT")
                if shot_:
                    root.grabWindow().save(shot_ + "-place-colour.png")
                backend.setPlaceColor(folder, "")
                check(next(p for p in backend.pinned if p["path"] == folder)["color"] == "", "colour not cleared")
            finally:
                if not was_pinned:
                    backend.unpin(folder)

        def check_other_drive_trash():
            """A Trash on another drive ($topdir/.Trash-$uid) is listed, and emptying it leaves nothing behind."""
            if IS_WIN:
                return
            top = os.path.join(tmp, "otherdrive")
            tfiles = os.path.join(top, f".Trash-{UID}", "files")
            tinfo = os.path.join(top, f".Trash-{UID}", "info")
            os.makedirs(os.path.join(tfiles, "old folder", "ro"), exist_ok=True)
            os.makedirs(tinfo, exist_ok=True)
            open(os.path.join(tfiles, "old folder", "ro", "x.txt"), "w").write("x")
            os.chmod(os.path.join(tfiles, "old folder", "ro"), 0o500)          # a read-only folder inside
            open(os.path.join(tinfo, "old folder.trashinfo"), "w").write(
                "[Trash Info]\nPath=photos/old%20folder\nDeletionDate=2026-12-01T10:00:00\n")
            open(os.path.join(tinfo, "ghost.txt.trashinfo"), "w").write("[Trash Info]\nPath=ghost.txt\n")
            saved = dict(_TOP_TRASH)
            _TOP_TRASH.update({"at": time.time() + 3600, "dirs": [tfiles]})
            try:
                hits = [(p_, o_) for p_, o_, _t in trash_items() if p_.startswith(np(tfiles))]
                check(len(hits) == 1 and hits[0][1] == os.path.join(top, "photos/old folder"),
                      f"other-drive Trash item: {hits}")
                backend._start_op("delete", [h[0] for h in hits], "empty-trash")
                for _ in range(200):
                    spin(30)
                    if not backend.busy:
                        break
                spin(200)
                check(not os.listdir(tfiles), f"left in the other drive's Trash: {os.listdir(tfiles)}")
                check(not os.listdir(tinfo), f"records left in the other drive's Trash: {os.listdir(tinfo)}")
            finally:
                _TOP_TRASH.update(saved)
                _TOP_TRASH["at"] = 0.0

        backend.errorMessage.connect(lambda m: SELFTEST_LOG.append("Harbour error: " + m))
        steps = [
            ("open temp folder", lambda: backend.navigate(tmp)),
            ("details view", lambda: backend.setCfg("viewMode", "list")),
            ("icon view", lambda: backend.setCfg("viewMode", "grid")),
            ("compact list view", lambda: (backend.setCfg("viewMode", "compact"), spin(300),
                                           backend.files.selectPath(np(os.path.join(tmp, "notes.txt"))))),
            ("details view again", lambda: backend.setCfg("viewMode", "list")),
            ("select a file", lambda: backend.files.selectPath(np(os.path.join(tmp, "notes.txt")))),
            ("show details pane", lambda: backend.setCfg("showDetails", True)),
            ("search", lambda: backend.search("note")),
            ("search inside a PDF", lambda: check_pdf_search()),
            ("edit address bar", lambda: QMetaObject.invokeMethod(root, "editLocation")),
            ("clear search", lambda: QMetaObject.invokeMethod(root, "clearSearch")),
            ("into a folder", lambda: backend.navigate(os.path.join(tmp, "Folder A"))),
            ("back", backend.back),
            ("up", backend.up),
            ("home", lambda: backend.navigate(HOME)),
            ("trash", lambda: backend.navigate("trash:")),
            ("network", lambda: backend.navigate("network:")),
            ("recent", lambda: backend.navigate("recent:")),
            ("tabs", check_tabs),
            ("drag a tab out to a new window", check_tear_off),
            ("open a folder from the desktop", check_open_from_outside),
            ("copies side by side, pause and stop", check_parallel_jobs),
            ("ask about name clashes in the transfers window", check_conflict_prompt),
            ("keep copying when a source folder vanishes", check_vanishing_source),
            ("rename in place", check_inline_rename),
            ("rename several at once", check_bulk_rename),
            ("folders that need permission", check_permission),
            ("thumbnails in the picture's shape", check_picture_shapes),
            ("fit a column in a small window", check_fit_column),
            ("Windows-style address, place colours", check_address_and_colours),
            ("compress to zip / tar / 7z", check_compress),
            ("merge into a PDF, PDF thumbnails, own shortcuts", check_pdf_tools),
            ("empty a Trash on another drive", check_other_drive_trash),
            ("stay ready and Win+E", check_resident),
            ("merge shortcut on the desktop and in File Explorer", check_merge_outside),
            ("recent folders on the taskbar icon", check_recent_on_taskbar),
            ("delete on a network share", check_network_delete),
            ("delete a folder that is open", check_delete_open_folder),
            ("drop from another app (Outlook-style)", check_virtual_drop),
            ("More Options grouped by app", check_action_tree),
            ("Windows right-click menu in More Options", check_windows_menu),
            ("runnable script", lambda: check(backend.isRunnable(np(os.path.join(tmp, "script.sh" if not IS_WIN else "tool.bat"))), "not offered to run")),
            ("system accent", lambda: (backend.setCfg("accentSystem", True),
                                       check(not system_accent() or backend.theme["accent"] == system_accent(),
                                             f"accent {backend.theme['accent']} != system {system_accent()}"),
                                       backend.setCfg("accentSystem", False))),
            ("column texts", lambda: check(len(backend.files.columnTexts("name")) == len(backend.files._items),
                                           "column texts don't match the rows")),
            ("light theme", lambda: backend.setCfg("theme", "Light")),
            ("dark theme", lambda: backend.setCfg("theme", "Dark Grey")),
        ]
        for name, fn in steps:
            try:
                fn()
            except Exception:
                problems.append(f"{name}: " + traceback.format_exc().strip().splitlines()[-1])
            spin()
        # the copy/move/trash engine on this system
        src = np(os.path.join(tmp, "notes.txt"))
        dst = np(os.path.join(tmp, "Folder A"))
        # dropped the way the interface does it, so a method QML can't call shows up here
        old_drop = backend.state["cfg"].get("dropAction")
        backend.setCfg("dropAction", "copy")
        spin()
        QMetaObject.invokeMethod(root, "handleDrop", Q_ARG("QVariant", [QUrl.fromLocalFile(src).toString()]),
                                 Q_ARG("QVariant", dst))
        backend.setCfg("dropAction", old_drop if old_drop is not None else DEFAULT_CFG["dropAction"])
        for _ in range(200):
            spin(20)
            if not backend.busy:
                break
        if not os.path.exists(os.path.join(dst, "notes.txt")):
            problems.append("copy: the file dropped on a folder did not arrive")

        def wait_idle():
            for _ in range(300):
                spin(20)
                if not backend.busy:
                    break
            spin(200)
        # Move to Trash, find it in the Trash with its original location, restore it
        gone = np(os.path.join(tmp, "gone.txt"))
        backend.navigate(tmp)
        backend._start_op("trash", [gone], "")
        wait_idle()
        if os.path.exists(gone):
            problems.append("trash: the file is still there")
        else:
            backend.navigate("trash:")
            spin()
            hit = [e for e in backend.files._all if np(e.get("origPath", "")) == gone]
            if not hit:
                problems.append("trash: not listed in the Trash with its original location "
                                f"({len(backend.files._all)} items, dirs {trash_dirs()})")
            else:
                if hit[0]["name"] != "gone.txt":
                    problems.append(f"trash: shown as {hit[0]['name']!r} instead of gone.txt")
                backend._start_op("restore", [hit[0]["path"]], "")
                wait_idle()
                if not os.path.exists(gone):
                    problems.append("trash: restore did not bring the file back")
                if os.path.exists(hit[0]["path"]):
                    problems.append("trash: the restored item is still in the Trash")
        shot = os.environ.get("HARBOUR_SELFTEST_SHOT")
        if shot:     # a picture of the window, for checking the layout
            try:
                root.setWidth(1100)
                root.setHeight(700)
                backend.navigate(tmp)
                backend.setCfg("viewMode", "list")
                backend.openTab(HOME, False)
                backend.openTab(np(os.path.join(tmp, "Folder A")), False)
                spin(800)
                root.grabWindow().save(shot + "-list.png")
                for i in range(60):
                    open(os.path.join(tmp, f"invoice {i:03d} from a supplier.pdf"), "w").write("x")
                backend.setCfg("viewMode", "compact")
                backend.refresh()
                spin(800)
                root.grabWindow().save(shot + "-compact.png")
                backend.setCfg("viewMode", "grid")
                spin(400)
                QMetaObject.invokeMethod(root, "startRename", Q_ARG("QVariant", np(os.path.join(tmp, "archive.zip"))))
                spin(400)
                root.grabWindow().save(shot + "-rename.png")
                ed_ = root.findChild(QObject, "inlineRename")
                if ed_:
                    QMetaObject.invokeMethod(ed_, "finish", Q_ARG("QVariant", False))
                big = np(os.path.join(tmp, "big"))
                if os.path.isdir(big):
                    os.makedirs(os.path.join(tmp, "dest3"), exist_ok=True)
                    os.makedirs(os.path.join(tmp, "Backups"), exist_ok=True)
                    backend._start_op("copy", [np(os.path.join(big, "a.bin")), np(os.path.join(big, "b.bin"))],
                                      np(os.path.join(tmp, "dest3")))
                    backend._start_op("copy", [np(os.path.join(big, "a.bin"))], np(os.path.join(tmp, "Backups")))
                    jids = list(backend._jobs)[-2:]
                    for jid in jids:
                        backend._jobs[jid]["run"].clear()       # hold the workers, then draw a made-up run
                    spin(600)
                    import math as _m
                    for k, jid in enumerate(jids):
                        j_ = backend._jobs[jid]
                        f_ = (0.37, 0.62)[k]
                        j_.update({"total": 1.2e9 * (k + 1), "done": 1.2e9 * (k + 1) * f_, "files_total": 300 + 180 * k,
                                   "name": ("IMG_2041.CR3", "Season 2 Episode 4.mkv")[k],
                                   "graph": [(f_ * i / 60, 9.5e6 + 2.2e6 * _m.sin(i / (4 + k)) + 1.2e6 * _m.sin(i * 1.7))
                                             for i in range(1, 61)],
                                   "speed": 10.9e6 - 3e6 * k, "started": time.monotonic() - 30})
                        backend._job_changed(j_)
                    spin(900)
                    SELFTEST_LOG.append("windows: " + repr([(w_.title(), w_.isVisible()) for w_ in QGuiApplication.topLevelWindows()]))
                    for w_ in QGuiApplication.topLevelWindows():
                        if w_.isVisible() and w_.objectName() == "transfers":
                            g_ = w_.screen().availableGeometry()
                            if not (g_.right() - 60 <= w_.x() + w_.width() <= g_.right() + 1
                                    and g_.bottom() - 60 <= w_.y() + w_.height() <= g_.bottom() + 1):
                                problems.append(f"transfers window not at the bottom right: {w_.geometry()} on {g_}")
                            if hasattr(w_, "grabWindow"):
                                w_.grabWindow().save(shot + "-progress.png")
                                backend.setCfg("transferDetails", False)
                                spin(400)
                                w_.grabWindow().save(shot + "-progress-less.png")
                                backend.setCfg("transferDetails", True)
                    for jid in jids:
                        backend.cancelJob(jid)
                    spin(800)
                backend.setCfg("viewMode", "list")
                backend.closeOtherTabs(backend.currentTab)
                backend.navigate(tmp)
                backend.search("note")
                spin(800)
                QMetaObject.invokeMethod(root, "editLocation")
                spin(500)
                root.grabWindow().save(shot + "-search.png")
                QMetaObject.invokeMethod(root, "clearSearch")
                root.setWidth(760)
                spin(600)
                root.grabWindow().save(shot + "-narrow.png")
                root.setWidth(1100)
                sd_ = root.findChild(QObject, "settingsDialog")
                QMetaObject.invokeMethod(sd_, "openPage", Q_ARG("QVariant", 6))
                spin(600)
                root.grabWindow().save(shot + "-topbar-settings.png")
                QMetaObject.invokeMethod(sd_, "close")
                spin(300)
            except Exception as ex:
                problems.append(f"screenshot: {ex}")
        # right-click actions: your own, an app's (KDE service menu / Windows registry), the menus
        try:
            from PySide6.QtCore import QObject as _QO
            target = np(os.path.join(tmp, "notes.txt"))
            aid = backend.saveCustomAction({"name": "Selftest action", "command": "echo hi > ran.txt",
                                            "target": "files", "exts": "txt", "terminal": False, "pinned": True})
            acts = backend.contextActions([target])
            check(any(a["id"] == aid and a["pinned"] for a in acts), f"own action missing: {acts}")
            check(not any(a["id"] == aid for a in backend.contextActions([np(os.path.join(tmp, "Folder A"))])),
                  "own action for .txt files shown for a folder")
            backend.runContextAction(aid, [target])
            for _ in range(100):
                spin(30)
                if os.path.exists(os.path.join(tmp, "ran.txt")):
                    break
            check(os.path.exists(os.path.join(tmp, "ran.txt")), "own action did not run")
            backend.deleteCustomAction(aid)
            check(not backend.customActions, "own action not deleted")
            if os.environ.get("CI"):
                marker = target + ".apptest"
                if IS_WIN:
                    import winreg
                    key = r"Software\Classes\*\shell\HarbourSelftest"
                    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
                        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "Harbour selftest")
                    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key + r"\command") as k:
                        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, 'cmd /c echo x > "%1.apptest"')
                else:
                    smdir = os.path.join(DATA_HOME, "kio", "servicemenus")
                    os.makedirs(smdir, exist_ok=True)
                    with open(os.path.join(smdir, "harbour-selftest.desktop"), "w") as f:
                        f.write("[Desktop Entry]\nType=Service\nMimeType=text/plain;\nActions=mark\n\n"
                                "[Desktop Action mark]\nName=Harbour selftest\nExec=touch %f.apptest\n")
                acts = backend.contextActions([target])
                app_acts = [a for a in acts if a["name"].endswith("Harbour selftest")]
                check(app_acts, f"app action not found: {[a['name'] for a in acts]}")
                check(any(a["name"].endswith("Harbour selftest") for a in backend.installedActions()), "app action not in Settings list")
                backend.setActionPinned(app_acts[0]["id"], True)
                check(any(a["pinned"] for a in backend.contextActions([target]) if a["id"] == app_acts[0]["id"]), "pin didn't stick")
                backend.runContextAction(app_acts[0]["id"], [target])
                for _ in range(100):
                    spin(30)
                    if os.path.exists(marker):
                        break
                check(os.path.exists(marker), "app action did not run")
                backend.setActionPinned(app_acts[0]["id"], False)
            backend.navigate(tmp)
            spin()
            backend.files.selectPath(target)
            QMetaObject.invokeMethod(root, "openItemMenu")
            spin()
            QMetaObject.invokeMethod(root, "openBgMenu")
            spin()
            sd = root.findChild(_QO, "settingsDialog")
            check(sd is not None, "settings dialog not found")
            QMetaObject.invokeMethod(sd, "openPage", Q_ARG("QVariant", 7))
            spin()
            QMetaObject.invokeMethod(sd, "editAction", Q_ARG("QVariant", None))
            spin()
        except Exception as ex:
            problems.append(f"context menu: {ex}")
        if IS_WIN:
            # drive letters: crumbs, going up, the drive list
            try:
                backend.navigate("C:\\Windows")
                check(backend.location == "C:/Windows", f"C:\\Windows opened as {backend.location!r}")
                check(backend.breadcrumbs[0]["name"] == "Local Disk (C:)", f"crumbs {backend.breadcrumbs}")
                backend.up()
                check(backend.location == "C:/", f"up from C:/Windows went to {backend.location!r}")
                check(not backend.canUp, "can go up from C:/")
                for _ in range(100):
                    if any(d["path"] == "C:/" for d in backend.devices):
                        break
                    spin(50)
                check(any(d["path"] == "C:/" for d in backend.devices), f"C: missing from drives {backend.devices}")
            except Exception as ex:
                problems.append(f"drives: {ex}")
            # default file manager on and off again (per-user registry)
            try:
                check(win_set_default(True, exe="C:/Program Files/Harbour/Harbour.exe") == "", "couldn't set default")
                check(win_default_state(), "default not set after turning it on")
                check(win_set_default(False) == "", "couldn't reset default")
                check(not win_default_state(), "still default after resetting")
            except Exception as ex:
                problems.append(f"default file manager: {ex}")
        spin(300)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    def benign(m):
        # test machines have no icon theme (Linux) and no fonts for the off-screen backend
        return "QFontDatabase" in m or ("Failed to get image from provider" in m and not IS_WIN)
    errors = [m for m in SELFTEST_LOG if not benign(m) and any(k in m for k in (
        ".qml", ".js:", "ReferenceError", "TypeError", "Unable to assign", "is not defined", "Cannot",
        "Harbour error"))]
    for m in errors + problems:
        print("SELFTEST PROBLEM:", m)
    summary = f"SELFTEST {'FAIL' if errors or problems else 'OK'}: {len(errors)} QML messages, {len(problems)} step problems"
    print(summary)
    out = os.environ.get("HARBOUR_SELFTEST_OUT")
    if out:     # the packaged Windows app has no console, so the build reads the report from a file
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(["SELFTEST PROBLEM: " + m for m in errors + problems]
                               + [m for m in SELFTEST_LOG if m.startswith("READY_AT=")]
                               + SELFTEST_LOG[-200:] + [summary]) + "\n")
    return 1 if errors or problems else 0


SELFTEST_LOG = []


WINDOWS = {"app": None, "primary": None, "extra": [], "closed": [], "tabDrop": ""}


def make_window(start, secondary=False, pos=""):
    """One Harbour window: its own Backend (location, tabs, history) and QML engine.
    Extra windows (a tab or folder dragged out) live in this same process, so they open at once."""
    prev_sec, prev_hidden = Backend.secondary, Backend.start_hidden
    Backend.secondary = secondary
    if secondary:
        Backend.start_hidden = False
    try:
        backend = Backend(start)
    finally:
        Backend.secondary, Backend.start_hidden = prev_sec, prev_hidden
    backend.secondary = secondary
    backend.start_hidden = False if secondary else prev_hidden
    mark("folder")
    engine = QQmlApplicationEngine()
    engine.addImageProvider("icon", IconProvider())
    engine.addImageProvider("pdfthumb", ThumbProvider(pdf_thumb))
    engine.addImageProvider("imgthumb", ThumbProvider(image_thumb))
    ctx = engine.rootContext()
    ctx.setContextProperty("fm", backend)
    ctx.setContextProperty("files", backend.files)
    ctx.setContextProperty("jobs", backend.jobModel)
    engine.load(QUrl.fromLocalFile(os.path.join(APP_DIR, "qml", "Main.qml")))
    mark("interface")
    if not engine.rootObjects():
        return engine, backend, None
    win = engine.rootObjects()[0]
    backend.window = win
    backend._engine = engine
    backend._drag_watch = _DragWatch(backend)
    win.installEventFilter(backend._drag_watch)
    if pos and secondary:     # where the tab or folder was dropped (Wayland places windows itself)
        try:
            px, py = (int(float(v)) for v in str(pos).split(","))
            win.setProperty("x", px - 160)
            win.setProperty("y", py - 18)
        except ValueError:
            pass
    if IS_WIN and QGuiApplication.platformName() == "windows":
        try:
            snap = WinSnapFilter(QGuiApplication.instance(), win)
            backend._snap = snap
            QTimer.singleShot(0, snap.apply)
            backend.cfgChanged.connect(lambda: QTimer.singleShot(60, snap.apply))
            win.visibleChanged.connect(lambda _v: QTimer.singleShot(0, snap.apply))
        except Exception as ex:
            print("snap support unavailable:", ex)
    return engine, backend, win


def open_extra_window(path, x, y):
    """A new window in this process (falls back to a new process if that fails)."""
    try:
        engine, backend, win = make_window(path or None, True, f"{int(x)},{int(y)}")
        if win is None:
            raise RuntimeError("the window didn't load")
        WINDOWS["extra"].append(backend)
        win.setProperty("visible", True)
        try:
            win.raise_()
            win.requestActivate()
        except Exception:
            pass
        return backend
    except Exception as ex:
        print("harbour: new window in this process failed, starting another:", ex, file=sys.stderr)
        QProcess.startDetached(*self_command(["--new-window", "--secondary", f"--pos={int(x)},{int(y)}"]
                                            + ([path] if path else [])))
        return None


def close_extra_window(backend):
    """Take an extra window down. Its Backend is kept (inert): background threads may still signal it."""
    if backend in WINDOWS["extra"]:
        WINDOWS["extra"].remove(backend)
    WINDOWS["closed"].append(backend)
    for t in ("_dev_timer", "_accent_timer", "_reload_timer"):
        tm = getattr(backend, t, None)
        if tm is not None:
            try:
                tm.stop()
            except RuntimeError:
                pass
    backend._list_gen += 1                 # a network folder still being read mustn't start watching again
    backend._clear_watches()
    eng = getattr(backend, "_engine", None)
    win = backend.window
    backend.window = None
    if win is not None:
        win.setProperty("visible", False)
    if eng is not None:
        eng.deleteLater()
    maybe_quit()


def maybe_quit():
    """Quit once nothing is left open: no windows, nothing running, not staying ready."""
    prim = WINDOWS["primary"]
    if WINDOWS["extra"] or prim is None:
        return
    w = prim.window
    if w is not None and w.isVisible():
        return
    if prim._jobs or prim.resident or getattr(prim, "_background", False):
        return
    QTimer.singleShot(200, QGuiApplication.quit)


def main():
    if FROZEN:                                # the content-search helpers are this program too
        import multiprocessing
        multiprocessing.freeze_support()
    if "--pdf-thumbs" in sys.argv:            # a helper that draws PDF thumbnails (see _PdfWorkers)
        pdf_thumb_worker()
        return
    # the packaged Windows app has no console: give print() somewhere harmless to go
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    try:     # if Harbour ever crashes, the stack ends up in crash.log in the settings folder
        import faulthandler
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        cl = CONFIG_DIR / "crash.log"
        _crash_log = open(cl, "a" if cl.exists() and cl.stat().st_size < 200_000 else "w", encoding="utf-8")
        _crash_log.write(f"--- Harbour {APP_VERSION} started {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        _crash_log.flush()
        faulthandler.enable(_crash_log, all_threads=True)
        globals()["_CRASH_LOG"] = _crash_log
    except Exception:
        pass
    if "--set-default" in sys.argv or "--reset-default" in sys.argv:
        on = "--set-default" in sys.argv
        err = win_set_default(on) or win_set_run_at_login(on)
        try:     # remember the choice, so Harbour keeps it in place
            p = CONFIG_DIR / "state.json"
            st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
            st.setdefault("cfg", {})["winDefault"] = on
            st["cfg"]["winResident"] = on
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(st, indent=1), encoding="utf-8")
        except Exception:
            pass
        sys.exit(1 if err else 0)
    selftest = "--selftest" in sys.argv
    if selftest:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("QT_QUICK_BACKEND", "software")
        from PySide6.QtCore import qInstallMessageHandler

        def handler(mode, ctx, msg):
            SELFTEST_LOG.append(msg)
            sys.stderr.write(msg + "\n")
        qInstallMessageHandler(handler)
    QGuiApplication.setApplicationName("Harbour")
    QGuiApplication.setOrganizationName(APP_ID)
    QGuiApplication.setDesktopFileName(APP_ID)
    QQuickWindow.setDefaultAlphaBuffer(True)
    mark("imports")
    if IS_WIN:
        # text drawn by Windows (sharp, fitted to the screen's pixels), as in Explorer; Qt's own is a little blurry
        QQuickWindow.setTextRenderType(QQuickWindow.TextRenderType.NativeTextRendering)
        # the Windows shell icons come from the widgets module
        from PySide6.QtWidgets import QApplication
        app = QApplication(sys.argv)
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass
    else:
        app = QGuiApplication(sys.argv)
    # the window decides when to quit, so a running copy/move can finish after it closes
    app.setQuitOnLastWindowClosed(False)
    icon_file = os.path.join(APP_DIR, APP_ID + ".svg")
    app.setWindowIcon(QIcon(icon_file) if os.path.exists(icon_file) else QIcon.fromTheme("system-file-manager"))
    QQuickStyle.setStyle("Basic")
    apply_kde_icon_theme()

    start = None
    for a in sys.argv[1:]:
        if not a.startswith("-"):
            start = np(QUrl(a).toLocalFile() if a.startswith("file:") else os.path.abspath(os.path.expanduser(a)))
            break
    if IS_WIN:
        # Windows starts Harbour "in" a folder, often the one being opened, and nobody can delete
        # that folder while Harbour runs. Programs Harbour starts would hold it too.
        try:
            os.chdir(HOME)
        except OSError:
            pass

    background = IS_WIN and "--background" in sys.argv
    if background and ping_running():
        sys.exit(0)            # already ready in the background
    if not selftest and not background and "--new-window" not in sys.argv and hand_off_to_running(start):
        sys.exit(0)

    mark("app")
    Backend.start_hidden = background
    pos = next((a[6:] for a in sys.argv if a.startswith("--pos=")), "")
    engine, backend, win = make_window(start, "--secondary" in sys.argv, pos)
    WINDOWS["app"] = app
    WINDOWS["primary"] = backend
    if win is not None:
        if IS_WIN and not selftest and not backend.secondary:
            backend.start_win_e_hook()
        if IS_WIN and not selftest:
            outlook_helper().watch_outlook()
        if IS_WIN and not backend.secondary:
            try:
                backend._tray = TrayIcon(backend)
            except Exception as ex:
                print("tray icon unavailable:", ex)
        if background:
            backend.setBackground(True)
            if IS_WIN:
                QTimer.singleShot(3000, backend.check_windows_default)
        first = {"done": False}

        def on_frame():
            if not first["done"]:
                first["done"] = True
                mark("shown")
                backend.lastStart = save_startup_times()
                if IS_WIN:
                    backend.check_windows_default()
        win.frameSwapped.connect(on_frame)
    if selftest:
        sys.exit(run_selftest(app, engine, backend))
    if os.environ.get("HARBOUR_EXIT_AFTER"):          # used by the self-test's torn-off window check
        QTimer.singleShot(int(os.environ["HARBOUR_EXIT_AFTER"]), app.quit)
    if not engine.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
