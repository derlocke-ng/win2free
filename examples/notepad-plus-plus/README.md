# Notepad++ on a Linux desktop

Run the upstream 64-bit Windows editor with Wine. The generated package
provides a menu entry, upstream icon, Open With associations, a Linux file
picker and a persistent profile. It uses host Wine so that the desktop can
hand off existing mounted files directly. Wine is not a security sandbox.

![Dragging Release notes.txt from Thunar into Notepad++](drag.png)

## Install as a regular desktop user

Start in the root of the Win2Free checkout on x86-64 Linux. Use a graphical
session with X11 or XWayland. The example was tested with Debian 13 packages.
On a Debian workstation install prerequisites through your package manager.

```sh
sudo apt install python3 python3-gi gir1.2-gtk-3.0 wine wine64 gnupg icoutils desktop-file-utils
```

For remote shares, install your desktop's GVfs backends and gvfs-fuse. For
the system picker, use xdg-desktop-portal and the backend for your desktop,
such as xdg-desktop-portal-gtk. On immutable desktops make sure the commands
are available to the actual desktop session. A Wine install inside a build
container alone is insufficient.

```sh
python3 examples/notepad-plus-plus/prepare.py work/npp
python3 win2free.py doctor work/npp
python3 win2free.py build work/npp dist/npp
dist/npp/install.sh install
```

Open **Notepad++** from the app menu. Allow time for Wine to initialize on
the first launch. To reproduce the file handoff from a terminal, run

```sh
mkdir -p work/demo
printf 'Release checklist\n' > 'work/demo/Release notes.txt'
printf 'print("Hello from Linux")\n' > work/demo/Inventory.py
entry="$HOME/.local/share/applications/win2free-notepad-plus-plus.desktop"
desktop-file-validate "$entry"
gio mime text/plain
gio launch "$entry" "$PWD/work/demo/Inventory.py"
```

1. Drag **Release notes.txt** from the file manager onto the editor pane.
   Confirm that the tab opens. Paste text from a Linux app and save.
   Run `cat 'work/demo/Release notes.txt'` to verify the original changed.
2. Copy the text back into a Linux editor. Close Notepad++ completely,
   reopen it and confirm the tabs and text survived. Select two files in the
   file manager and choose **Open With → Notepad++**. The installer registers
   support and does not explicitly change your default. Desktop preference
   order can change when a new handler registers.
3. Right-click the app icon and choose **Open files…**. If your desktop hides
   actions, run `~/.local/share/win2free/notepad-plus-plus/current/chooser`.
   GTK requests the XDG FileChooser portal where available and otherwise
   offers a GTK picker. The editor's own Ctrl+O remains a Windows dialog.
4. For a network test open the share in GNOME Files or another GVfs client
   and authenticate there. Select a disposable file under the mounted share.
   Use `python3 win2free.py doctor work/npp --file "/path/to/sample.txt"`
   with its actual local path. Check `ls "$XDG_RUNTIME_DIR/gvfs"` for mounts.
   Repeat the edit and confirm it from a second machine. Test a read-only
   file, locking, disconnection and reconnection before using production data.
   Direct smb:// URLs are not Windows filenames. The integration uses the
   existing Linux mount, with no mapped drive, stored password or local copy.
   A remote service without a local path needs another integration route.

## What the agent changed

The [upstream portable release](https://notepad-plus-plus.org/downloads/v8.9.9.1/)
is already a runnable Win32 application. A native port would require adapting
the Windows UI. The setup script verifies the ZIP hash and detached GPG
signature against a pinned publisher fingerprint before extracting files.
Compare the key independently with the [publisher key](https://notepad-plus-plus.org/gpg/nppGpgPub.asc).
An isolated keyring can report unknown trust. The script checks the exact
signer and rejects a different signature. For offline use pass
`--offline /path/to/cache` with npp.zip, npp.zip.sig and npp.asc.

The portable build's doLocalConf.xml would keep settings beside the executable.
Preparation removes that marker, retains disableNppAutoUpdate.xml and extracts
the 256px icon with icoutils. Settings now live under the prefix's Windows
AppData/Roaming/Notepad++ folder. The menu uses the observed notepad++.exe
window class. Desktop file arguments arrive via %F and winepath converts each
one separately before the launcher changes directories. Open With, the portal
picker and drag-and-drop are separate paths. Wine handles the live drop.

The payload and generated bundle are local build outputs. Review upstream
license.txt and source obligations before redistributing any of them.

## Update, roll back and remove

The tested release pins are 8.9.9 and 8.9.9.1. Close the editor and back up
the entire prefix before changing versions. Use fresh directories for each
build. The following rehearses a downgrade then restores the current version.

```sh
python3 examples/notepad-plus-plus/prepare.py work/npp-old --version 8.9.9
python3 win2free.py build work/npp-old dist/npp-old
dist/npp-old/install.sh update
# Open the editor, check the saved file, then quit
dist/npp/install.sh update
```

Use `dist/npp/install.sh uninstall` to remove the app and leave settings in
`~/.local/share/win2free-data/notepad-plus-plus/prefix`. Only add `--purge`
if you intend to delete that profile and its backups. See the [update guide](../../docs/updates.md)
for detecting future versions, company distribution and signing.

## Test record

Tested with Wine 10.0, Debian 13 x86-64, Xvfb, Openbox, Thunar and a GTK portal
backend on an isolated D-Bus session. The cloud test used locally extracted
Debian packages and a temporary filesystem namespace. A standard workstation
uses the package manager. Wine showed an Administrator suffix in its emulated
Windows session while the Linux process ran unprivileged. The 64-bit-only test
environment logged a missing 32-bit rundll32 during prefix creation. The
64-bit editor passed the checks below. No 32-bit plugins were tested.

| Check | Observation |
| --- | --- |
| Preparation | The online and cached builds produced the same payload digest. Both release signatures verified. |
| Desktop | desktop-file-validate passed. GIO listed the app for text/plain and opened a multi-file selection including Résumé & notes.txt. |
| File picker | The GTK portal backend displayed Open files and passed Inventory.py into the editor. |
| Drag and clipboard | A pointer drag from Thunar opened Release notes.txt. Pasted from GTK, saved, read back with Linux tools and copied back to GTK. |
| Mount-style paths | A local fixture named gvfs/smb-share:server=files,share=team/Team notes.txt opened and saved in place. |
| Version transitions | A new profile saved “Round trip verified” in 8.9.9. On 8.9.9.1 → 8.9.9 → 8.9.9.1 each restart restored the tab and the exact text. Uninstall removed the app and kept the prefix. |

Still unverified are a live network share, document portal FUSE forwarding,
native Wayland, GNOME/KDE dock grouping, managed enterprise policies and
proprietary plugins. The test host lacked /dev/fuse. This is a direct Wine
package. The separate Flatpak tests used a native fixture. Fresh projects start
with empty evidence so a local report never inherits the author's results.
