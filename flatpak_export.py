"""Export a prepared application tree without building or fetching its dependencies."""
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from installer import desktop_entry, digest


def export(root, app, checksum, repo, app_id, runtime, signing_key):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*){2,}", app_id):
        raise ValueError("use a reverse-domain Flatpak ID, e.g. org.example.PocketNote")
    if not re.fullmatch(r"[A-Za-z][\w.]+/[\w.-]+", runtime):
        raise ValueError("runtime must be NAME/BRANCH, e.g. org.gnome.Platform/50")
    if repo.resolve().is_relative_to(root.resolve()):
        raise ValueError("keep the repository outside the project")
    if not shutil.which("flatpak"):
        raise ValueError("install flatpak on the build host")
    arch = subprocess.check_output(["flatpak", "--default-arch"], text=True).strip()
    name, branch = runtime.split("/")
    entry = Path(app["entry"])
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        files = stage / "files"
        shutil.copytree(root / "payload", files / "lib" / "app", symlinks=True)
        if digest(files / "lib" / "app") != checksum:
            raise ValueError("payload changed during export")
        (stage / "metadata").write_text(
            f"[Application]\nname={app_id}\nruntime={name}/{arch}/{branch}\n")
        script = ('#!/bin/sh\nset -eu\nexport WIN2FREE_DATA="$XDG_DATA_HOME"\n'
                  'mkdir -p "$WIN2FREE_DATA"\n'
                  f'cd {shlex.quote(str(Path("/app/lib/app") / entry.parent))}\n')
        wine = app["strategy"] == "wine"
        if wine:
            script += 'export WINEPREFIX="$WIN2FREE_DATA/prefix"\n'
        script += 'exec ' + ('wine ' if wine else '') + shlex.quote('./' + entry.name) + ' "$@"\n'
        (files / "bin").mkdir()
        launcher = files / "bin" / app["id"]
        launcher.write_text(script)
        launcher.chmod(0o755)
        applications = files / "share" / "applications"
        applications.mkdir(parents=True)
        (applications / f"{app_id}.desktop").write_text(desktop_entry(app))
        subprocess.run(["flatpak", "build-finish", "--socket=wayland", "--socket=fallback-x11",
                        "--share=ipc", "--command=" + app["id"], stage], check=True)
        repo.mkdir(parents=True, exist_ok=True)
        sign = ["--gpg-sign=" + signing_key] if signing_key else []
        subprocess.run(["flatpak", "build-export", *sign, "--subject=" + app["version"],
                        repo.resolve(), stage, "stable"], check=True)
        subprocess.run(["flatpak", "build-update-repo", *sign, repo.resolve()], check=True)
