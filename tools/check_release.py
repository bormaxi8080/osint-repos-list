"""Check a project release without reading or modifying dataset contents."""
from pathlib import Path
import os
import re
import subprocess

META = {"VERSION", "CHANGELOG.md"}


def changed_paths():
    raw = subprocess.check_output([
        "git", "diff", "--name-only", "--no-renames", "-z", "HEAD^", "HEAD"
    ])
    return set(raw.decode().strip("\0").split("\0"))


def validate(paths, version, changelog, tag=None):
    touched = paths & META
    if not touched and not tag:
        return
    if any(path.startswith("data/") for path in paths):
        raise ValueError("Commit data separately without a project version, changelog entry or tag")
    if touched != META:
        raise ValueError("A release requires both VERSION and CHANGELOG.md")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid project version")
    first = re.search(r"^## \[([^\]]+)\]", changelog, re.M)
    if not first or first[1] != version or (tag and tag != "v" + version):
        raise ValueError("VERSION, first CHANGELOG.md entry and release tag must agree")


if __name__ == "__main__":
    tag = os.environ.get("GITHUB_REF_NAME") if os.environ.get("GITHUB_REF_TYPE") == "tag" else None
    validate(changed_paths(), Path("VERSION").read_text().strip(),
             Path("CHANGELOG.md").read_text(encoding="utf-8"), tag)
