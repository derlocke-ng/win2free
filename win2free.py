#!/usr/bin/env python3
"""Turn a reviewed per-app port into a Linux desktop package."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import flatpak_export
import suite
from installer import check_chooser, desktop_options, digest

FIELDS = ("id name version description license source target requirements "
          "strategy rationale entry workload limitations").split()
CHECKS = ("startup workload persistence restart update rollback uninstall").split()


def init(root):
    root.mkdir(parents=True)
    (root / "payload").mkdir()
    recipe = dict.fromkeys(FIELDS, "")
    recipe.update(dependencies=[], flatpak=None, tests=dict.fromkeys(CHECKS, ""))
    (root / "app.json").write_text(json.dumps(recipe, indent=2) + "\n")
    shutil.copyfile(Path(__file__).with_name("AGENTS.md"), root / "AGENTS.md")


def inspect(root):
    app = json.loads((root / "app.json").read_text())
    if not isinstance(app, dict):
        raise ValueError("app.json must contain an object")
    errors = []
    for field in FIELDS:
        value = app.get(field)
        if not isinstance(value, str) or not value.strip() or not value.isprintable():
            errors.append(f"{field}: supply a nonempty single line")
    for key, pattern in [("id", r"[a-z][a-z0-9-]*"),
                         ("version", r"[0-9][a-zA-Z0-9._+-]*"),
                         ("strategy", "native|wine")]:
        if not re.fullmatch(pattern, str(app.get(key, ""))):
            errors.append(f"{key}: expected {pattern}")
    deps = app.get("dependencies")
    if not isinstance(deps, list) or not all(
        isinstance(d, str) and re.fullmatch(r"[a-zA-Z0-9][\w.+-]*", d) for d in deps
    ):
        errors.append("dependencies: expected a list of command names")
    tests = app.get("tests")
    if not isinstance(tests, dict) or not all(isinstance(tests.get(k), str) for k in CHECKS):
        errors.append("tests: preserve all test fields as strings")
    if errors:
        raise ValueError("\n".join(errors))
    payload = root / "payload"
    checksum = digest(payload)
    path = Path(app["entry"])
    if path.is_absolute() or ".." in path.parts or not (payload / path).is_file():
        raise ValueError("entry must name a file inside payload/")
    if app["strategy"] == "wine":
        if path.suffix.lower() != ".exe":
            raise ValueError("wine requires the application's .exe, not an installer")
    elif not (payload / path).stat().st_mode & 0o100:
        raise ValueError("native entry needs executable permission (chmod +x)")
    desktop = desktop_options(app)
    if desktop.get("icon"):
        icon = payload / desktop["icon"]
        with icon.open("rb") as stream:
            if stream.read(24) != bytes.fromhex("89504e470d0a1a0a0000000d494844520000010000000100"):
                raise ValueError("expected a 256x256 PNG desktop icon")
    if desktop.get("mime_types") and app["strategy"] == "wine" and "winepath" not in deps:
        raise ValueError("add winepath to dependencies for Wine file handling")
    return app, checksum


def build(root, out, app, checksum):
    if out.exists() or out.is_symlink() or out.resolve().is_relative_to(root.resolve()):
        raise ValueError("choose a new output directory outside the project")
    out.parent.mkdir(parents=True, exist_ok=True)
    deps = ["python3", *app["dependencies"]]
    if app["strategy"] == "wine":
        deps.append("wine")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "repo"
        shutil.copytree(root / "payload", stage / "payload", symlinks=True)
        if digest(stage / "payload") != checksum:
            raise ValueError("payload changed during build")
        manifest = dict(NAME=app["id"], DESCRIPTION=app["description"],
                        VERSION=app["version"], LICENSE=app["license"],
                        COMPONENTS="gui", CATEGORY="Desktop", SCOPES="user",
                        DEPENDS=" ".join(dict.fromkeys(deps)),
                        DESKTOP_ID="win2free-" + app["id"], INSTALLER="install.sh")
        (stage / "kiwi.manifest").write_text("".join(f"{k}={v}\n" for k,v in manifest.items()))
        (stage / "install.sh").write_text(
            '#!/bin/sh\nset -eu\ncd "$(dirname "$0")"\nexec python3 -I installer.py "$@"\n')
        (stage / "install.sh").chmod(0o755)
        shutil.copyfile(Path(__file__).with_name("installer.py"), stage / "installer.py")
        if desktop_options(app).get("chooser"):
            shutil.copyfile(Path(__file__).with_name("chooser.py"), stage / "chooser.py")
        (stage / "release.json").write_text(json.dumps(dict(app, sha256=checksum), indent=2)+"\n")
        (stage / "README.md").write_text(
            f"# {app['name']} {app['version']}\n\n{app['description']}\n\n"
            f"Requires {app['requirements']}. Target environment is {app['target']}.\n\n"
            f"{app['limitations']}\n\nReview the source and installer first. Run "
            "`./install.sh install` as your desktop user. Use `./install.sh update` "
            "from a new release or a previous release to roll back. Back up app data "
            "before changing versions. Remove with `./install.sh uninstall`.\n\n"
            f"Source and license — {app['source']} ({app['license']})\n")
        stage.rename(out)


def doctor(project, app, sample):
    """Report direct-install prerequisites without launching Wine or reading documents."""
    commands = list(app["dependencies"])
    if app["strategy"] == "wine":
        commands.append("wine")
    errors = [f"Missing command: {name}" for name in commands if not shutil.which(name)]
    if desktop_options(app).get("chooser"):
        try:
            check_chooser()
        except (OSError, subprocess.CalledProcessError):
            errors.append("Install GTK 3 and PyGObject for /usr/bin/python3")
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    prefix = Path(os.environ.get("KIWI_PREFIX", Path.home() / ".local"))
    ancestor = next(p for p in (prefix, *prefix.parents) if p.exists())
    free = shutil.disk_usage(ancestor).free
    size = sum(p.stat().st_size for p in (project / "payload").rglob("*") if p.is_file())
    if free < size:
        errors.append("Insufficient space to stage one new application tree")
    if sample is not None and not (sample.is_file() and os.access(sample, os.R_OK)):
        errors.append("Sample file unavailable. Mount the share and check read access.")
    print(json.dumps(dict(
        app=app["id"], target="direct", commands={c: shutil.which(c) for c in commands},
        display=bool(os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")),
        session_bus=bool(os.getenv("DBUS_SESSION_BUS_ADDRESS")),
        gvfs_mounted=(runtime / "gvfs").is_mount(),
        documents_mounted=(runtime / "doc").is_mount(),
        payload_bytes=size, available_bytes=free, errors=errors,
    ), indent=2))
    if errors:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    planner = commands.add_parser("suite", help="plan a paired client and server change")
    planner.add_argument("suite_file", type=Path)
    planner.add_argument("--new", action="store_true", help="create a private planning template")
    for action in ("init", "check", "doctor", "build", "flatpak", "report"):
        command = commands.add_parser(action)
        command.add_argument("project", type=Path)
        if action == "doctor":
            command.add_argument("--file", type=Path, help="check a local or mounted sample file")
        if action == "flatpak":
            command.add_argument("repo", type=Path)
            command.add_argument("--gpg-sign")
        if action == "build":
            command.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.action == "suite":
        sys.exit(suite.main(args))
    if args.action == "init":
        init(args.project)
        print("Read AGENTS.md, complete app.json and prepare payload/")
        return
    app, checksum = inspect(args.project)
    if args.action == "doctor":
        return doctor(args.project, app, args.file)
    if args.action == "build":
        build(args.project, args.output, app, checksum)
    if args.action == "flatpak":
        config = app.get("flatpak")
        if not isinstance(config, dict):
            raise ValueError("set flatpak.id and flatpak.runtime in app.json")
        flatpak_export.export(args.project, app, checksum, args.repo,
                              str(config.get("id")), str(config.get("runtime")), args.gpg_sign)
    evidence = hashlib.sha256(json.dumps(
        {k: v for k, v in app.items() if k != "tests"}, sort_keys=True).encode())
    evidence.update(checksum.encode())
    for module in ("installer.py", "flatpak_export.py", "win2free.py", "chooser.py"):
        evidence.update(Path(__file__).with_name(module).read_bytes())
    revision = evidence.hexdigest()
    pending = [k for k in CHECKS if not app["tests"][k].startswith("pass: " + revision + " ")
               or not app["tests"][k].split(" ", 2)[-1].strip()]
    print(json.dumps(dict(app=app["id"], strategy=app["strategy"], sha256=checksum,
                          revision=revision, pending=pending, tests=app["tests"]), indent=2))
    if args.action == "report" and pending:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
