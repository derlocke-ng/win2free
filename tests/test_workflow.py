import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home with spaces"
        self.env = dict(HOME=str(self.home), PATH=str(self.root) + ":" + os.environ["PATH"])
        if "LD_LIBRARY_PATH" in os.environ:
            self.env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
        self.app = self.root / "project"
        self.bundle = self.root / "bundle"
        self.share = self.home / ".local/share"
        self.run_app = self.share / "win2free/pocket-note/current/run"
        self.desktop = self.share / "applications/win2free-pocket-note.desktop"
        self.data = self.share / "win2free-data/pocket-note"
        self.cli("init")
        self.recipe = json.loads((ROOT / "examples/pocket-note/app.json").read_text())
        self.entry = self.app / "payload/note.py"
        self.entry.write_text('#!/bin/sh\necho one > "$WIN2FREE_DATA/value"\n')
        self.entry.chmod(0o755)
        self.write()

    def write(self):
        (self.app / "app.json").write_text(json.dumps(self.recipe))

    def invoke(self, *args, fail=False):
        result = subprocess.run(args, env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, not fail, result.stderr + result.stdout)
        return result.stdout + result.stderr

    def cli(self, command, *args, **kwargs):
        return self.invoke(sys.executable, ROOT / "win2free.py", command, self.app, *args, **kwargs)

    def test_lifecycle(self):
        self.cli("build", self.bundle)
        install = self.bundle / "install.sh"
        self.invoke(install, "install")
        if shutil.which("desktop-file-validate"):
            self.invoke("desktop-file-validate", self.desktop)
        self.invoke(self.run_app)
        value = self.data / "value"
        self.assertEqual(value.read_text(), "one\n")
        self.entry.write_text('#!/bin/sh\necho two\n')
        new = self.root / "update"
        self.cli("build", new)
        self.invoke(new / "install.sh", "update")
        self.assertEqual(self.invoke(self.run_app), "two\n")
        self.assertEqual(value.read_text(), "one\n")
        (new / "payload/note.py").write_text("changed")
        self.assertIn("verification failed", self.invoke(new / "install.sh", "update", fail=True))
        self.assertEqual(self.invoke(self.run_app), "two\n")
        self.invoke(install, "update")
        self.assertEqual(self.invoke(self.run_app), "")
        self.invoke(install, "uninstall")
        self.assertFalse(self.desktop.exists())
        self.assertFalse(self.run_app.exists())
        self.assertTrue(value.exists())
        self.invoke(install, "uninstall", "--purge")
        self.assertFalse(self.data.exists())

    def test_wine_arguments(self):
        self.recipe.update(strategy="wine", entry="Editor's copy.exe")
        self.entry.rename(self.app / "payload" / self.recipe["entry"])
        self.write()
        self.cli("build", self.bundle)
        fake = self.root / "wine"
        fake.write_text('#!/bin/sh\nprintf "%s\\n" "$WINEPREFIX" "$@"\n')
        fake.chmod(0o755)
        self.invoke(self.bundle / "install.sh", "install")
        self.assertEqual(self.invoke(self.run_app, "a b").splitlines(),
                         [str(self.data / "prefix"), "./Editor's copy.exe", "a b"])

    def test_invalid_input(self):
        for entry in ("../app.json", "/bin/sh", "missing"):
            self.recipe["entry"] = entry
            self.write()
            self.assertIn("entry", self.cli("check", fail=True))
        self.entry.unlink()
        self.entry.symlink_to("/bin/sh")
        self.assertIn("unsupported", self.cli("check", fail=True))

    def test_evidence(self):
        revision = json.loads(self.cli("check"))["revision"]
        self.cli("report", fail=True)
        for key in self.recipe["tests"]:
            self.recipe["tests"][key] = f"pass: {revision} fixture"
        self.write()
        self.cli("report")
        self.recipe["flatpak"]["runtime"] = "org.gnome.Platform/51"
        self.write()
        self.cli("report", fail=True)

    @unittest.skipUnless(shutil.which("flatpak"), "Flatpak not installed")
    def test_export(self):
        repo = self.root / "repo"
        self.cli("flatpak", repo)
        self.assertIn("app/org.example.PocketNote/", self.invoke("flatpak", "repo", "--branches", repo))
