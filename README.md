<p align="center">
  <img src="docs/icon.png" width="112" alt="Harbour icon">
</p>

<h1 align="center">Harbour</h1>

<p align="center">
  A modern file manager for KDE Plasma 6 (CachyOS / Arch) and Windows 10/11, written in Python + PySide6 + QML.
</p>

<p align="center">
  <a href="https://github.com/flesheatingbug/harbour/releases/latest/download/harbour.zip"><b>⬇ Download for Linux</b></a>
  ·
  <a href="https://github.com/flesheatingbug/harbour/releases/latest/download/Harbour-Setup.exe"><b>⬇ Download for Windows</b></a>
  ·
  <a href="https://github.com/flesheatingbug/harbour/releases">All releases</a>
  ·
  <a href="https://flesheatingbug.github.io/harbour/">Website</a>
</p>

<p align="center">
  <img src="docs/screenshot-main.png" alt="Harbour main window with tabs" width="900">
</p>

<p align="center">
  <img src="docs/screenshot-tabs.png" alt="Harbour tabs, with photo thumbnails in Pictures" width="440">
  <img src="docs/screenshot-list.png" alt="Harbour details list" width="440">
</p>

<p align="center">
  <img src="docs/screenshot-transfers.png" alt="Harbour transfers window: two copies with speed graphs" width="420">
  <img src="docs/screenshot-settings.png" alt="Harbour settings: themes and accent colours" width="460">
</p>

## Windows

1. Download **[Harbour-Setup.exe](https://github.com/flesheatingbug/harbour/releases/latest/download/Harbour-Setup.exe)** and run it. It installs just for you, no admin needed.
   Windows SmartScreen may warn that the app is unrecognised (it isn't code-signed): click **More info → Run anyway**.
2. Tick **Use Harbour instead of File Explorer** in the installer to have **Win+E** and opening folders or drives start Harbour.
   You can switch this on or off any time in **Settings › Behaviour**, and uninstalling Harbour hands both back to File Explorer.
   This also turns on **Stay ready in the background**: Harbour starts hidden when you sign in and keeps waiting after you close it,
   so it opens instantly. Newer Windows 11 versions (build 26200 and later) need this for Win+E, because they no longer ask the registry.
3. Updates install themselves from **Settings › Updates**.
4. Snap layouts, Win+arrow keys and FancyZones work with Harbour's own title bar.

On Windows, Harbour uses the Recycle Bin, drive letters (with Eject for USB drives), `\\server\share` network folders
(type one in the address bar or use Connect to Server), Windows file icons, Windows Terminal and Windows' own "Open with" chooser.
In protected folders such as Program Files, Windows shows its administrator prompt when you make, rename, copy, move or delete something, as in File Explorer.

## Download & install (Linux)

```bash
sudo pacman -S pyside6
sudo pacman -S --needed kio-fuse kio-extras smbclient avahi   # for Network browsing
sudo pacman -S --needed unrar 7zip                             # for rar / 7z extraction
curl -LO https://github.com/flesheatingbug/harbour/releases/latest/download/harbour.zip
unzip harbour.zip && cd harbour && ./install.sh
```

Once installed, Harbour updates itself from Settings › Updates.

Options: `./install.sh --default` also makes Harbour your default file manager.

Run straight from the folder without installing: `python3 harbour.py [path]`

Uninstall: `./install.sh --uninstall`

## Features

- **Settings** (gear icon or Ctrl+,): 6 themes (Dark Grey default, Graphite, Midnight Blue, Nord, OLED Black, Light), 10 accent colours, icon size, single/double-click, drop behaviour, start folder, folders on top, sidebar sections
- **Drag & drop**: drag files onto folders, the address bar, sidebar places, drives, Quick access cards, Trash (trashes) or a tag (tags them); drag to/from other apps. Drops ask Move / Copy / Link (configurable)
- **Editable sidebar**: Places (Home, Desktop, Documents, Downloads, Music, Pictures, Videos, Trash), Remote, Recent Files / Recent Locations, Devices and Tags. Drag folders onto “Places” to add them; right-click to rename, reorder or remove; or edit everything in Settings › Sidebar
- **Customisable toolbar**: pick and order the buttons next to the address bar in Settings › Toolbar
- **Unmounted drives** appear under Devices; click to mount (udisks), eject button / right-click to unmount or safely remove
- **Tabs**, like a web browser: Ctrl+T or + for a new tab, middle-click a folder or place to open it in a new tab, drag tabs to reorder, middle-click or × to close, Ctrl+Shift+T to reopen, click the current tab to jump to the top. Each tab keeps its own Back/Forward history. The tab bar can be shown only when two or more tabs are open (Settings › Appearance)
- **New windows**: drag a tab out of the tab bar to open it in a window of its own, or drop it on another Harbour window's tab bar to move it there. Dragging a folder out of the window (and dropping it where nothing takes files) or right-click › Open in New Window does the same
- **Folders opened from the desktop** or another app get a new window while Harbour is open, or a new tab if you prefer (Settings › Behaviour › Open folders from the desktop in)
- **Reopens where you left off**: Harbour starts in the last folder and tabs you had open (Settings › Behaviour › Reopen the last folder and tabs)
- **Type to jump**: start typing a name to jump to the first matching file or folder (press the same letter again to cycle)
- **Ctrl + mouse wheel** makes icons bigger or smaller (keep going down to switch to the list view)
- **Select with the mouse**: like Dolphin, drag from anywhere except an item's icon or name to draw a selection box (hold Ctrl to add to the selection); Ctrl+click and Shift+click too
- **Copies side by side**: every copy, move or delete starts straight away. They share one window at the bottom right of the screen, each with a live speed graph, the file being copied, time and items remaining, and **Pause**, **Resume** and **Stop** (More / Fewer details). It stays when Harbour's window is closed
- **Fast copies**: reflinks on Btrfs/XFS (a copy on the same drive is almost instant), the kernel's own copy otherwise, and Windows' CopyFileEx (as Explorer uses) on Windows
- **Recent folders on the taskbar icon**: right-click Harbour's icon on the Windows taskbar or KDE panel to open a folder you used lately
- **Progress where the system shows it**: in KDE's progress notifications (with Stop and Pause), and on Harbour's taskbar button on Windows
- **Copy & move with care**: finish in the background, and a Replace / Merge / Keep Both / Skip prompt when names clash (with “do this for all”). Copies to SMB shares on Linux go through KDE's own network code
- **Extract archives**: right-click a zip, rar, 7z or tar file › Extract Here / Extract to “name/” / Extract Here and Delete Archive (rar needs `unrar` or `7zip`)
- **Per-folder views**: grid/list, icon size and sorting are remembered for each folder, and subfolders inherit the view of the nearest folder above them that you changed (both toggles in Settings › Behaviour)
- **Network**: finds SMB and SFTP servers on your LAN (Avahi), lists their shares and opens them through KDE's kio-fuse. "Connect to Server" takes addresses like `smb://nas/media`, `\\server\share` or `sftp://user@host/`, with an optional username/password, and can save them
- **Updates** from GitHub releases: Settings › Updates checks `flesheatingbug/harbour` (changeable), downloads and installs with a backup, then restarts

- **Home** with Quick access cards (Pictures with latest-photo preview, Music, Videos, Downloads, Documents) and your files below
- **Grid, details list and compact list views** (Ctrl+1/2/3), zoom slider, image thumbnails, blue folder icons (or your icon theme's: View options → Blue Folder Icons)
- **Rename in place**: F2 edits the name right on the item
- **Rename many at once**: select several items and press F2 to find and replace (with regular expressions if you like), give new names with numbers or dates, add text, change the case or tidy up spaces. You see every new name first, names that clash are pointed out, and Ctrl+Z puts the old names back
- **Sidebar**: Home, Recent (KDE + GTK recent files), Starred, Network mounts, Trash, Devices with free-space bars (btrfs subvolumes merged), Cloud folders (Nextcloud, Dropbox, rclone mounts…), Tags
- **Details pane**: preview, type/size, location, modified/created, image dimensions, tags, Open / Open with / Share / Properties
- **File ops**: cut/copy/paste (clipboard compatible with Dolphin), rename, new folder/file, move to Trash, restore, delete permanently, empty Trash, drag files in from other apps
- **Tags** are also written to `user.xdg.tags` so Dolphin sees them
- **Search inside files**: finds words in text files and Word, LibreOffice, Excel and PowerPoint documents (and PDFs when `pdftotext` is installed), with the matching text shown
- **More Options** in the right-click menu: actions that installed apps add (KDE service menus, Windows Explorer entries) plus your own commands, with a submenu for each app; move any entry, or an app's whole submenu, into the main menu (Settings › Context Menu)
- **One bar for address and search**, like a web browser: it shows the breadcrumbs; click it and type a path (`/`, `~`, `smb://`) to go there, or anything else to search the current folder as you type. Back returns to search results
- Sort by name/date/size/type, filter by type, show hidden, resizable Details columns (double-click a divider to fit the longest name; the list scrolls sideways if it needs to)
- Frameless window with custom title bar (toggle in View options if you prefer KWin's)

## Shortcuts

| Keys | Action |
|---|---|
| Alt+←/→, Alt+↑, Backspace | Back / Forward / Up |
| Ctrl+L | Type a location |
| Ctrl+F | Search |
| Enter, F2, Del, Shift+Del | Open, Rename, Trash, Delete |
| Ctrl+C / X / V, Ctrl+A | Clipboard, select all |
| Ctrl+Z | Undo renaming several items |
| Ctrl+H | Hidden files |
| Ctrl+D | Star |
| Ctrl+Shift+N | New folder |
| Ctrl+Shift+Z | Merge the selected files into one PDF. Each picture's page has the size and shape of the picture. On Windows this also works on the desktop and in File Explorer while Harbour is running (change the keys, or turn that off, in Settings › Shortcuts) |
| Ctrl+1 / 2 / 3, Ctrl +/-, Ctrl+wheel | Grid / list / compact, icon size |
| Ctrl+T, Ctrl+W, Ctrl+Shift+T | New tab, close tab, reopen closed tab |
| Ctrl+Tab, Ctrl+Shift+Tab, Alt+1…9 | Next / previous tab, go to tab |
| F4 | Terminal here |
| F11 | Details pane |
| Alt+Enter | Properties |
| Ctrl+, | Settings |

## Publishing an update

Bump `APP_VERSION` in `harbour.py` and push to `main`. A GitHub Action (`.github/workflows/release.yml`) then publishes release `v<version>` with `harbour.zip` attached, and every installed copy offers it in Settings › Updates.
