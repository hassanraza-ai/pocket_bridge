"""Verify completed CI packages and assemble a read-only release inventory."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

REPO = "hassanraza-ai/pocket_bridge"
LOGIN = REPO.split("/")[0]
RELEASES = {(): "0.5.0", ("--android-linux-051",): "0.5.1", ("--android-linux-052",): "0.5.2"}
NUMBER = RELEASES[tuple(sys.argv[1:])] if __name__ == "__main__" else "0.5.0"
PATCH = NUMBER != "0.5.0"
VERSION = NUMBER + "-alpha"
CONFIG = f"approved-{NUMBER}.json" if PATCH else "approved-0.5.json"
ROOT = Path("packages")
PROJECT = "https://github.com/" + REPO
PREFIX = "PocketBridge-" + VERSION + "-"
PAIR = {
    "PocketBridge-USB-test-android.apk": PREFIX + "android.apk",
    "PocketBridge-USB-test-linux-x86_64.deb": PREFIX + "linux-x86_64.deb",
}


def api(path, raw=False):
    value = subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"])
    return value if raw else json.loads(value)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def commit(revision):
    data = api("commits/" + revision)
    check(data["sha"] == revision and all(data[field]["login"] == LOGIN for field in
                                         ("author", "committer")), "Unexpected commit identity")


def verify_run(job):
    run = api(f"actions/runs/{job['id']}")
    check(run["repository"]["full_name"] == REPO and run["event"] == "push"
          and run["head_branch"] == "main" and run["head_sha"] == job["revision"]
          and run["path"] == ".github/workflows/" + job["file"]
          and run["actor"]["login"] == run["triggering_actor"]["login"] == LOGIN
          and run["conclusion"] == "success", f"Unexpected build identity or status for {job['id']}")


def collect(artifact, files, revision, run):
    data = api(f"actions/artifacts/{artifact['id']}/zip", raw=True)
    check("sha256:" + sha(data) == artifact["digest"], "Archive digest changed")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        check(sorted(archive.namelist()) == sorted(files), "Unexpected archive contents")
        content = {name: archive.read(name) for name in files}
    if "TEST-MANIFEST.json" in content:
        record = json.loads(content["TEST-MANIFEST.json"])
        check(record["revision"] == revision and record["workflow"] == f"{PROJECT}/actions/runs/{run}",
              "Mismatched Android and Linux pair")
        for original in PAIR:
            check(record["packages"][original] == {"sha256": sha(content[original]), "bytes": len(content[original])},
                  "Package manifest mismatch")
        check(sorted(content["SHA256SUMS"].decode().splitlines()) ==
              sorted(sha(content[name]) + "  " + name for name in PAIR), "Pair checksums differ")
    for name, data in content.items():
        if name in ("TEST-MANIFEST.json", "SHA256SUMS"):
            continue
        if PATCH and name == PREFIX + "linux-arm64.AppImage":
            continue  # Only the APK, DEBs and their notices were approved.
        target = PAIR.get(name, name)
        check(data and Path(target).name == target and not (ROOT / target).exists(), "Unsafe or duplicate package")
        (ROOT / target).write_bytes(data)
        print("Verified", name, sha(data))


def assemble():
    config = json.loads((Path("distribution") / CONFIG).read_text())
    commit(os.environ["GITHUB_SHA"])
    commit(config["source"])
    ROOT.mkdir()
    for job in config["jobs"]:
        commit(job["revision"])
        verify_run(job)
        if not job["artifacts"]:
            continue
        results = api(f"actions/runs/{job['id']}/artifacts")["artifacts"]
        for artifact in job["artifacts"]:
            check(any(a["id"] == artifact["id"] and a["name"] == artifact["name"]
                      and not a["expired"] and a["digest"] == artifact["digest"] for a in results),
                  "Missing or expired verified artifact")
            collect(artifact, artifact["files"], job["revision"], job["id"])
    files = {f.name: {"sha256": sha(f.read_bytes()), "bytes": f.stat().st_size} for f in sorted(ROOT.iterdir())}
    check(sorted(files) == sorted(config["expected"]), "Incomplete package set")
    if PATCH:
        check(set(files) == {*PAIR.values(), PREFIX + "linux-arm64.deb",
                             "LINUX-NOTICES.txt", "LINUX-ARM64-NOTICES.txt"}, "Unexpected patch payload")
    record = dict(version=VERSION, revision=config["source"], packages=files,
                  builds=[dict(revision=j["revision"], url=f"{PROJECT}/actions/runs/{j['id']}") for j in config["jobs"]],
                  android="Temporary debug key. A fresh installation may be required.",
                  status="Prerelease for testing. Physical validation pending.")
    (ROOT / "TEST-MANIFEST.json").write_text(json.dumps(record, indent=2) + "\n")
    (ROOT / "SHA256SUMS").write_text("".join(
        sha(f.read_bytes()) + "  " + f.name + "\n" for f in sorted(ROOT.iterdir())))


if __name__ == "__main__":
    assemble()
