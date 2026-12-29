"""Restore exact public sources, signed-digest-pinned distribution and historical npm test dependencies."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

V18 = Path(__file__).resolve().parent
sys.path.insert(0, str(V18.parent / "v17"))
from build17 import V17, prepare, put, rows, sha, dump, TARGETS, bare, fetch, missing, ensure, tree, read, cohort

ID = "P1159"
ARCHIVE = "electron-v13.2.3-win32-x64.zip"
CHECKSUM = "beec0fbe2cd18303105b856bdbe9ac7586b3bd7a753502a838a34d7e076847b9"
URL = "https://github.com/electron/electron/releases/download/v13.2.3/"
VERSIONS = {"electron":"13.2.3", "electron-mocha":"10.1.0", "ts-node":"10.2.1", "typescript":"4.4.3",
            "mocha":"8.4.0", "chai":"4.3.4"}


def distribution(cache):
    for name in ("SHASUMS256.txt", ARCHIVE):
        dest = cache / name
        if not dest.is_file():
            subprocess.run(["curl.exe", "-fsSL", "--proto", "=https", "--retry", "2", "--max-time", "260",
                            URL + name, "-o", str(dest)], check=True, timeout=850)
    manifest = (cache / "SHASUMS256.txt").read_text(encoding="utf8").splitlines()
    assert CHECKSUM + " *" + ARCHIVE in manifest
    assert sha((cache / ARCHIVE).read_bytes()) == CHECKSUM
    runtime = cache / "electron"
    with zipfile.ZipFile(cache / ARCHIVE) as archive:
        for m in archive.infolist():
            p = runtime / m.filename
            assert p.resolve().is_relative_to(runtime) and not p.is_symlink()
            if not m.is_dir():
                data = archive.read(m)
                if not p.is_file() or sha(p.read_bytes()) != sha(data):
                    put(p, data)
    return runtime / "electron.exe"


def deps(cache):
    ref = TARGETS[ID][1]
    r, = [r for r in cohort() if r["id"] == ID]
    d = bare(cache.parent / "v14", ID, "window")
    if missing(d, [ref]):
        fetch(d, r["repo"], "--depth=3", ref + ":refs/study/v18")
    m = tree(d, ref)
    oids = {p: m[p] for p in ("package.json","package-lock.json")}
    ensure(d, r["repo"], list(oids.values()))
    blobs = read(d, set(oids.values()))
    folder = cache / "deps"
    for p, oid in oids.items():
        put(folder / p, blobs[oid])
    lock = json.loads(blobs[oids["package-lock.json"]])
    assert all(not p or (d.get("resolved","").startswith("https://registry.npmjs.org/") and d.get("integrity"))
               for p, d in lock["packages"].items())
    if not (folder / "node_modules/.package-lock.json").is_file():
        subprocess.run([shutil.which("npm.cmd"), "ci", "--ignore-scripts", "--no-bin-links", "--no-fund",
                        "--no-audit", "--legacy-peer-deps", "--registry=https://registry.npmjs.org/"],
                       cwd=folder, check=True, timeout=600)
    for pkg, ver in VERSIONS.items():
        meta = json.loads((folder / "node_modules" / pkg / "package.json").read_bytes())
        assert meta["version"] == lock["packages"]["node_modules/" + pkg]["version"] == ver
    return folder


def setup(cache):
    cache.mkdir(exist_ok=True, parents=True)
    if sys.platform != "win32" or not __debug__:
        raise SystemExit("Use the recorded Windows x64 environment and Python without -O.")
    exe = distribution(cache)
    folder = deps(cache)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        root = Path(tmp)
        pack = prepare(cache.parent / "v17", root, ID)
        for name in ("build.csv","sources.csv","packages.csv"):
            actual = dump(root, name, pack[name]).read_bytes()
            assert actual == (V17 / ID / name).read_bytes(), name
        for arm in "ASH":
            for path in (root / arm).rglob("*"):
                if path.is_file():
                    put(folder / "projects" / arm / path.relative_to(root / arm), path.read_bytes())
    print("Electron verified, test dependencies restored, V17 builds match.",flush=True)
    return exe, folder


if __name__ == "__main__":
    setup(Path(sys.argv[1]).resolve())
