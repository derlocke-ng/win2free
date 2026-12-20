"""Runtime copied into each generated app repository."""
import hashlib
import json
import os
import re
import shlex
import shutil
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


def desktop_entry(app, executable=None):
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
    return (f"[Desktop Entry]\nType=Application\nName={name}\n"
            f'Exec={command}\nTerminal=false\nCategories=Utility;\n'
            f'{icon}X-Win2Free={app["id"]}\n')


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
        q = shlex.quote
        script = f"#!/bin/sh\nset -eu\nexport WIN2FREE_DATA={q(str(data))}\n"
        if wine:
            script += 'export WINEPREFIX="$WIN2FREE_DATA/prefix"\n'
        script += f'cd {q(str(current / "app" / entry.parent))}\n'
        script += 'exec ' + ('wine ' if wine else '') + q('./' + entry.name) + ' "$@"\n'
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


if __name__ == "__main__":
    if sys.argv[1:] not in (["install"], ["update"], ["uninstall"], ["uninstall", "--purge"]):
        sys.exit("usage: ./install.sh install|update|uninstall [--purge]")
    try:
        install(sys.argv[1], "--purge" in sys.argv or os.getenv("KIWI_PURGE") == "1")
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
