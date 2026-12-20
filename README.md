# Win2Free

Give an AI coding agent a Windows app and a Linux workload. The agent chooses
how to make the app work, ports or adapts it, and packages the result. Win2Free
provides the [agent instructions](AGENTS.md), a per-app recipe, validation,
desktop packaging and a test record. **The finished app runs independently.**

Start an agent in this checkout with a request like this one.

> Make version 2.4 of my editor work on Fedora Silverblue. Source and a sample
> document are in the attached folder. Follow AGENTS.md. I need to open the
> document, edit it and reopen the saved copy after an update. Choose a viable
> route, deliver a desktop app, and tell me what you actually tested.

The agent does the porting. The CLI packages a prepared application tree.
No model key, background service or global Win2Free installation is required.
See the [longer-term goals](ROADMAP.md) for CoreOS and Kiwi Network.

## Try it locally

Use Linux with Python 3.10+ and a regular user account. Pocket Note is a
small native GTK example for testing packaging. It is not a Windows port.
Pick one path below. Both create a searchable desktop entry.

### Flatpak and your own local repository

Requires Flatpak and a user Flathub remote for the GNOME runtime. The export
uses the build host's architecture. Start in the checkout.

```sh
python3 win2free.py flatpak examples/pocket-note dist/repo
flatpak --user install flathub org.gnome.Platform//50
flatpak --user remote-add --if-not-exists --no-gpg-verify win2free-local "file://$PWD/dist/repo"
flatpak --user install win2free-local org.example.PocketNote
flatpak run org.example.PocketNote
```

Use the unsigned remote **only for your own trusted local build**. Keep the
repo at that path. Re-export a changed version to the same directory and run
`flatpak --user update org.example.PocketNote`. View history with
`flatpak --user remote-info --log win2free-local org.example.PocketNote`.
Roll back with `flatpak --user update --commit=COMMIT org.example.PocketNote`
while that commit is available. Back up data before upgrades. Remove with
`flatpak --user uninstall org.example.PocketNote`. Data lives under
`~/.var/app/org.example.PocketNote/data`.

For a shared repository, use an ID you control and a **fresh** repo. Supply
`--gpg-sign FINGERPRINT` on every export to sign commits and repository
metadata. Serve the resulting directory over HTTPS. Distribute the verified
public key separately and configure clients with `flatpak remote-add
--gpg-import=PUBLIC_KEY NAME HTTPS_URL`. Verify trust and rejection of an
invalid signature before release. Hosting and signing are operator-managed.

### Direct desktop install

The example needs Python 3 with PyGObject and GTK 3 available to
`/usr/bin/python3`. On Debian these are `python3-gi` and `gir1.2-gtk-3.0`.
Use a fresh output directory for each build.

```sh
python3 win2free.py build examples/pocket-note dist/pocket-note
dist/pocket-note/install.sh install
~/.local/share/win2free/pocket-note/current/run --smoke-test
```

Open **Pocket Note** from the applications menu. Run `install.sh update`
from a new or previous build to change versions with the app closed.
`install.sh uninstall` keeps `~/.local/share/win2free-data/pocket-note`.
Add `--purge` to remove that data. The generated repository also includes a
[Kiwi manifest](https://github.com/derlocke-ng/kiwi-updater/blob/main/docs/app-authors.md)
for optional user-scope installation. Review the installer, rights and
dependencies before tagging a release as `v<VERSION>`. The embedded SHA-256
detects payload changes. Authenticate the whole repository separately.

## Make another app

```sh
python3 win2free.py init work/editor
# Follow work/editor/AGENTS.md and prepare work/editor/payload/
python3 win2free.py check work/editor
python3 win2free.py build work/editor dist/editor
# Or export with the recipe's Flatpak settings
python3 win2free.py flatpak work/editor dist/repo
python3 win2free.py report work/editor
```

Use [the example recipe](examples/pocket-note/app.json) for the field format.

| Setting | Meaning |
| --- | --- |
| `id`, `version` | Stable lowercase slug and release version starting with a digit |
| `strategy`, `entry` | `native` with an executable or `wine` with a runnable .exe, relative to payload/ |
| `dependencies` | Additional host commands checked during direct installation |
| `flatpak` | Leave null for direct installs or specify `id` and `runtime` as in the example |
| `tests` | Agent observations tied to the recipe, payload and packaging code |

Payloads must contain regular files and directories without symlinks. The
entry starts in its own directory. Keep application files read-only and use
`WIN2FREE_DATA` for persistent state. Wine gets a dedicated prefix there.
The Flatpak exporter grants Wayland, fallback X11 and IPC. It does not fetch
libraries, add Wine, or grant network, devices or home access. Verify runtime
compatibility on the target. For more complex builds use flatpak-builder or
the project's existing packaging.

`check` validates inputs without running the app. `report` exits nonzero
until all seven checks have evidence for this revision. It cannot verify
the truth of manual notes. Re-run tests when the target environment changes.

Run `python3 -m unittest discover -s tests -v` as a regular user. The suite
uses temporary homes, a stand-in Wine command and, when available, a real
Flatpak repository export. It does not certify third-party app compatibility.
