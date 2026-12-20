"""Export a prepared application tree without building or fetching its dependencies."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from installer import desktop_entry, desktop_options, digest, launcher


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
    options = desktop_options(app)
    gvfs = app["flatpak"].get("gvfs", False)
    if type(gvfs) is not bool:
        raise ValueError("flatpak.gvfs must be true or false")
    extra = ["--filesystem=xdg-run/gvfs", "--filesystem=xdg-run/gvfsd",
             "--talk-name=org.gtk.vfs.*"] if gvfs else []
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        files = stage / "files"
        shutil.copytree(root / "payload", files / "lib" / "app", symlinks=True)
        if digest(files / "lib" / "app") != checksum:
            raise ValueError("payload changed during export")
        (stage / "metadata").write_text(
            f"[Application]\nname={app_id}\nruntime={name}/{arch}/{branch}\n")
        (files / "bin").mkdir()
        binary = files / "bin" / app["id"]
        binary.write_text(launcher(app, Path("/app/lib/app")))
        binary.chmod(0o755)
        if "icon" in options:
            icons = files / "share/icons/hicolor/256x256/apps"
            icons.mkdir(parents=True)
            shutil.copyfile(files / "lib/app" / options["icon"], icons / f"{app_id}.png")
        applications = files / "share" / "applications"
        applications.mkdir(parents=True)
        (applications / f"{app_id}.desktop").write_text(desktop_entry(app, flatpak_id=app_id))
        subprocess.run(["flatpak", "build-finish", "--socket=wayland", "--socket=fallback-x11",
                        "--share=ipc", *extra, "--command=" + app["id"], stage], check=True)
        repo.mkdir(parents=True, exist_ok=True)
        sign = ["--gpg-sign=" + signing_key] if signing_key else []
        subprocess.run(["flatpak", "build-export", *sign, "--subject=" + app["version"],
                        repo.resolve(), stage, "stable"], check=True)
        subprocess.run(["flatpak", "build-update-repo", *sign, repo.resolve()], check=True)
