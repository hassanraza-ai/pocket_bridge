"""Generate a deterministic local verification record. Never publishes packages."""
from hashlib import sha256
import json
from importlib import metadata
from pathlib import Path
import re
import sys


def create(directory, revision, run):
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", revision) or not re.fullmatch(r"[0-9]+", run):
        raise ValueError("Expected a Git revision and workflow run number")
    items = {}
    for name in ("PocketBridge-USB-test-linux-x86_64.deb", "PocketBridge-USB-test-android.apk"):
        path = directory / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError("Missing or invalid package")
        digest = sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        items[name] = {"sha256": digest.hexdigest(), "bytes": path.stat().st_size}
    project = "https://github.com/hassanraza-ai/pocket_bridge"
    record = {
        "revision": revision, "workflow": f"{project}/actions/runs/{run}",
        "packages": items,
        "linuxBuildEnvironment": {d.name: d.version for d in metadata.distributions() if d.name},
        "distribution": "Test packages. Physical acceptance pending. Check GitHub Releases for approved public versions.",
        "android": "Development package with a temporary debug signing key.",
        "rollback": f"{project}/blob/{revision}/SUPPORT.md",
    }
    (directory / "TEST-MANIFEST.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (directory / "SHA256SUMS").write_text(
        "".join(f"{data['sha256']}  {name}\n" for name, data in items.items()), encoding="ascii")


if __name__ == "__main__":
    create(Path("packages"), sys.argv[1], sys.argv[2])
