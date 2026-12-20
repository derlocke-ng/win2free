"""Runtime copied into each generated app repository."""
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def digest(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected a payload directory")
    result = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f"unsupported payload item: {path}")
        if path.is_dir():
            continue
        file_hash = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                file_hash.update(block)
        result.update(os.fsencode(path.relative_to(root)) + b"\0")
        result.update(bytes([bool(path.stat().st_mode & 0o100)]))
        result.update(file_hash.digest())
    return result.hexdigest()


def desktop_options(app):
    options = app.get("desktop", {})
    if not isinstance(options, dict) or options.keys() - {"icon", "wm_class", "mime_types", "chooser"}:
        raise ValueError("desktop accepts icon, wm_class, chooser and mime_types")
    for field in ("icon", "wm_class"):
        if field in options and (not isinstance(options[field], str) or
                                 not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*", options[field])):
            raise ValueError(f"invalid desktop.{field}")
    if "icon" in options and not options["icon"].endswith(".png"):
        raise ValueError("use a 256x256 PNG in the payload root")
    types = options.get("mime_types", [])
    if not isinstance(types, list) or not all(
        isinstance(m, str) and re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+_-]+", m) for m in types
    ):
        raise ValueError("invalid desktop.mime_types")
    if type(options.get("chooser", False)) is not bool or (options.get("chooser") and not types):
        raise ValueError("desktop.chooser must be boolean and requires mime_types when enabled")
    return options


def launcher(app, directory, data=None):
    entry = Path(app["entry"])
    script = "#!/bin/sh\nset -eu\n"
    if data:
        script += f"export WIN2FREE_DATA={shlex.quote(str(data))}\n"
    else:
        script += 'export WIN2FREE_DATA="$XDG_DATA_HOME"\nmkdir -p "$WIN2FREE_DATA"\n'
    wine = app["strategy"] == "wine"
    if wine:
        script += 'export WINEPREFIX="$WIN2FREE_DATA/prefix"\n'
        if desktop_options(app).get("mime_types"):
            # Rotate each argument once, before changing directory. No shell evaluation.
            script += """for file do
    shift
    case "$file" in
        /*) ;;
        *://*) echo 'Open this share in the Linux file manager first.' >&2; exit 1 ;;
        *) file="$PWD/$file" ;;
    esac
    if ! test -f "$file" || ! test -r "$file"; then
        echo 'File unavailable. Check that the share is mounted and readable.' >&2
        exit 1
    fi
    path=$(winepath -w "$file")
    test -n "$path" || exit 1
    set -- "$@" "$path"
done
"""
    script += f'cd {shlex.quote(str(directory / entry.parent))}\n'
    return script + 'exec ' + ('wine ' if wine else '') + shlex.quote('./' + entry.name) + ' "$@"\n'


def check_chooser():
    subprocess.run(["/usr/bin/python3", "-I", "-c",
                    "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk"],
                   check=True)


def refresh(directory):
    if directory.exists() and shutil.which("update-desktop-database"):
        try:
            subprocess.run(["update-desktop-database", directory], check=True)
        except (OSError, subprocess.CalledProcessError) as error:
            print(f"Could not refresh Open With entries: {error}", file=sys.stderr)


def desktop_entry(app, executable=None, flatpak_id=None):
    # Desktop Entry string escaping is applied before Exec argument quoting.
    value = str(executable)
    if not value.isprintable():
        raise ValueError("unsupported characters in installation path")
    for char in ('\\', '"', '$', '`'):
        value = value.replace(char, '\\' + char)
    value = value.replace('\\', '\\\\').replace('%', '%%')
    name = app["name"].replace('\\', '\\\\')
    command = f'"{value}"' if executable else app["id"]
    icon = "Icon=application-x-executable\n" if executable else ""
    options = desktop_options(app)
    if "icon" in options:
        location = executable.parent / "app" / options["icon"] if executable else flatpak_id
        icon = "Icon=" + str(location).replace("\\", "\\\\") + "\n"
    if "wm_class" in options:
        icon += f'StartupWMClass={options["wm_class"]}\n'
    if options.get("mime_types"):
        command += " %F"
        icon += "MimeType=" + ";".join(options["mime_types"]) + ";\n"
    action = ""
    if executable and options.get("chooser"):
        icon += "Actions=OpenFiles;\n"
        action = ('\n[Desktop Action OpenFiles]\nName=Open files…\n'
                  f'Exec="{value.rsplit("/", 1)[0]}/chooser"\n')
    return (f"[Desktop Entry]\nType=Application\nName={name}\n"
            f'Exec={command}\nTerminal=false\nCategories=Utility;\n'
            f'{icon}X-Win2Free={app["id"]}\n{action}')


def install(action, purge=False):
    if os.environ.get("KIWI_SCOPE", "user") != "user" or os.geteuid() == 0:
        raise ValueError("run as a regular user with user scope")
    app = json.loads(Path("release.json").read_text())
    slug = app["id"]
    if not re.fullmatch("[a-z][a-z0-9-]*", slug):
        raise ValueError("invalid application id")
    prefix = Path(os.environ.get("KIWI_PREFIX", Path.home() / ".local"))
    if not prefix.is_absolute():
        raise ValueError("KIWI_PREFIX must be absolute")
    base = prefix / "share" / "win2free" / slug
    desktop = prefix / "share" / "applications" / f"win2free-{slug}.desktop"
    data = Path.home() / ".local" / "share" / "win2free-data" / slug
    if base.is_symlink() or (base.exists() and not (base / ".managed").is_file()):
        raise ValueError(f"refusing to replace unmanaged directory {base}")
    if desktop.is_symlink() or (desktop.exists() and
            f"X-Win2Free={slug}" not in desktop.read_text().splitlines()):
        raise ValueError(f"refusing to replace unmanaged entry {desktop}")
    if action == "uninstall":
        desktop.unlink(missing_ok=True)
        refresh(desktop.parent)
        if base.exists():
            shutil.rmtree(base)
        if purge and data.exists():
            shutil.rmtree(data)
        return
    if os.environ.get("KIWI_GUI") == "0":
        raise ValueError("this app requires a graphical desktop (KIWI_GUI=1)")
    wine = app["strategy"] == "wine"
    for command in app["dependencies"] + (["wine"] if wine else []):
        if not shutil.which(command):
            raise ValueError(f"missing dependency: {command}")
    entry = Path(app["entry"])
    if entry.is_absolute() or ".." in entry.parts:
        raise ValueError("invalid application path")
    payload = Path("payload")
    if digest(payload) != app["sha256"] or not (payload / entry).is_file():
        raise ValueError("payload verification failed")
    current = base / "current"
    text = desktop_entry(app, current / "run")
    desktop.parent.mkdir(parents=True, exist_ok=True)
    base.mkdir(parents=True, exist_ok=True)
    (base / ".managed").touch()
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        stage = Path(tmp)
        release = stage / "release"
        shutil.copytree(payload, release / "app", symlinks=True)
        if digest(release / "app") != app["sha256"]:
            raise ValueError("staged payload verification failed")
        if desktop_options(app).get("chooser"):
            check_chooser()
            shutil.copyfile("chooser.py", release / "chooser")
            (release / "chooser").chmod(0o755)
        script = launcher(app, current / "app", data)
        (release / "run").write_text(script)
        (release / "run").chmod(0o755)
        (stage / "entry").write_text(text)
        previous = current.resolve() if current.is_symlink() else None
        target = base / ("release-" + stage.name)
        (stage / "link").symlink_to(target.name)
        release.rename(target)
        try:
            (stage / "link").replace(current)
            (stage / "entry").replace(desktop)
        except OSError:
            if current.resolve() == target:
                if previous:
                    (stage / "restore").symlink_to(previous)
                    (stage / "restore").replace(current)
                else:
                    current.unlink()
            shutil.rmtree(target)
            raise
        if previous and previous.parent == base and previous.name.startswith("release-"):
            shutil.rmtree(previous, ignore_errors=True)
    refresh(desktop.parent)


if __name__ == "__main__":
    if sys.argv[1:] not in (["install"], ["update"], ["uninstall"], ["uninstall", "--purge"]):
        sys.exit("usage: ./install.sh install|update|uninstall [--purge]")
    try:
        install(sys.argv[1], "--purge" in sys.argv or os.getenv("KIWI_PURGE") == "1")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
