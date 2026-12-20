#!/usr/bin/env python3
"""Verify the upstream portable build and create a local Win2Free project."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = ("https://github.com/notepad-plus-plus/notepad-plus-plus/releases/download/"
       "v{version}/npp.{version}.portable.x64.zip")
KEY = "https://notepad-plus-plus.org/gpg/nppGpgPub.asc"
SIGNER = "14BCE4362749B2B51F8C71226C429F1D8D84F46E"
SHA256 = {
    "8.9.9": "96a8216930f5316ed5961663b2cc92a62ec7d303b6c3077b92a7cfc38a8761b7",
    "8.9.9.1": "cbcefa34677e10fe6dd19802f7d6b3b9860cd6de62afeaae7680e09c51b47779",
}


def prepare(out, cache, version):
    package = URL.format(version=version)
    if out.exists():
        sys.exit(f"Choose a fresh project directory, {out} already exists")
    for tool in ("gpg", "wrestool", "icotool"):
        if not shutil.which(tool):
            sys.exit(f"Missing {tool}. Install GnuPG and icoutils.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        for filename, url in [("npp.zip", package), ("npp.zip.sig", package + ".sig"), ("npp.asc", KEY)]:
            if cache:
                shutil.copyfile(cache / filename, work / filename)
            else:
                print("Downloading", url, flush=True)
                with urllib.request.urlopen(url, timeout=90) as response:
                    with (work / filename).open("wb") as stream:
                        shutil.copyfileobj(response, stream)
        archive = work / "npp.zip"
        if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256[version]:
            sys.exit("Notepad++ ZIP checksum mismatch. No project created.")
        gpg = ["gpg", "--homedir", str(work), "--batch", "--no-options", "--no-auto-key-retrieve"]
        subprocess.run([*gpg, "--dearmor", work / "npp.asc"], check=True)
        gpg.extend(["--no-default-keyring", "--keyring", str(work / "npp.asc.gpg")])
        status = subprocess.check_output([*gpg, "--status-fd", "1", "--verify",
                                          work / "npp.zip.sig", archive], text=True)
        if f"[GNUPG:] VALIDSIG {SIGNER} " not in status or any(
                flag in status for flag in ("EXPKEYSIG", "EXPSIG", "REVKEYSIG", "BADSIG")):
            sys.exit("Unexpected or invalid Notepad++ signature")
        project = work / "project"
        payload = project / "payload"
        with zipfile.ZipFile(archive) as z:
            z.extractall(payload)
        # Portable mode writes settings beside the EXE, which gets replaced on update.
        (payload / "doLocalConf.xml").unlink()
        icon = subprocess.check_output(["wrestool", "-x", "-t14", "-n100", payload / "notepad++.exe"])
        (work / "app.ico").write_bytes(icon)
        subprocess.run(["icotool", "-x", "-i", "4", "-o", payload / "notepad-plus-plus.png",
                        work / "app.ico"], check=True)
        recipe = json.loads((HERE / "app.json").read_text())
        recipe.update(version=version, source=f"https://notepad-plus-plus.org/downloads/v{version}/")
        (project / "app.json").write_text(json.dumps(recipe, indent=2) + "\n")
        project.rename(out)
    print("Verified and prepared", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--offline", type=Path, help="directory with npp.zip, npp.zip.sig, npp.asc")
    parser.add_argument("--version", choices=SHA256, default=json.loads((HERE / "app.json").read_text())["version"])
    args = parser.parse_args()
    try:
        prepare(args.project, args.offline, args.version)
    except (OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        sys.exit(str(error))
