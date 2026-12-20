#!/usr/bin/env python3
"""Read upstream metadata only. Never change approved versions or download code."""
import json
import re
import sys
import urllib.request
from pathlib import Path

from prepare import SHA256

API = "https://api.github.com/repos/notepad-plus-plus/notepad-plus-plus/releases/latest"


def assess(release, approved):
    tag = release["tag_name"]
    if release.get("draft") or release.get("prerelease") or not re.fullmatch(r"v\d+(?:\.\d+)+", tag):
        raise ValueError("Expected a stable numbered release")
    candidate = tag[1:]
    name = f"npp.{candidate}.portable.x64.zip"
    assets = {asset["name"]: asset for asset in release["assets"]}
    digest = assets[name]["digest"]
    if not isinstance(digest, str) or not re.fullmatch("sha256:[a-f0-9]{64}", digest):
        raise ValueError("Missing or invalid asset digest")
    if name + ".sig" not in assets:
        raise ValueError("No detached signature listed")
    if candidate in SHA256 and digest != "sha256:" + SHA256[candidate]:
        raise ValueError("Published asset differs from the pinned checksum. Investigate before updating.")
    if tuple(map(int, candidate.split("."))) < tuple(map(int, approved.split("."))):
        raise ValueError("Upstream latest is older than the approved version")
    return dict(approved=approved, candidate=candidate, asset=name, digest=digest,
                review_required=candidate != approved)


if __name__ == "__main__":
    try:
        version = json.loads(Path(__file__).with_name("app.json").read_text())["version"]
        if version not in SHA256:
            raise ValueError("Recipe version has no approved digest")
        with urllib.request.urlopen(API, timeout=30) as response:
            report = assess(json.load(response), version)
        print(json.dumps(report, indent=2))
        sys.exit(10 if report["review_required"] else 0)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"Release check failed: {exc}")
