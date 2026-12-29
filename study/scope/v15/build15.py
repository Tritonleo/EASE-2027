"""Rebuild two preselected V12 comparisons from pinned public Git objects."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile

V15 = Path(__file__).resolve().parent
sys.path.insert(0, str(V15.parent / "v12"))
from alternatives12 import V12, bare, ensure, read, rows, summary, tree
from objects import fetch, missing
from declarations10 import digest, verified_tarball

PROJECTS = {
    "P622": ("tspascoal/keyvault-mapper", "4ab6877346ad3f249a9418dc15929203c34255ce"),
    "P743": ("tspascoal/increment-version-action", "fdb0a401377e1083448ad280a8e8823d99a3d2b8"),
}
PACKAGES = ("@actions/core", "@actions/http-client", "tunnel", "uuid", "@types/node", "typescript")
NODE = shutil.which("node")
CLEAN = {k: os.environ[k] for k in ("SystemRoot",) if k in os.environ}
WORKFLOW = ".github/workflows/test.yml"
ENTRY = ("dist/index.js", "dist/sourcemap-register.js")
MAIN = "src/main.ts"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def sources(cache, k, manifest):
    repo, commit = PROJECTS[k]
    row, = [r for r in rows(V12 / "history.csv") if r["id"] == k]
    assert (repo, commit, "4.7.4") == (row["repo"], row["upgrade"], row["new_ts"])
    previous = cache.parent / "v12"
    d = bare(previous if (previous / "window" / (k + ".git")).is_dir() else cache, k, "window")
    if missing(d, [commit, row["parent"]]):
        fetch(d, repo, "--depth=2", commit + ":refs/study/v15")
    commits = {"current": commit, "parent": row["parent"]}
    trees = {tag: tree(d, h) for tag, h in commits.items()}
    files = ["action.yml", MAIN, *ENTRY]
    paths = {"parent": files, "current": files + ["tsconfig.json", "package-lock.json", WORKFLOW]}
    if k == "P622":
        paths["current"].append("src/caseinsentivemap.ts")
    assert {p for p in trees["current"] if p.startswith("src/")} == {
        p for p in paths["current"] if p.startswith("src/")}
    oids = {trees[tag][p] for tag in paths for p in paths[tag]}
    ensure(d, repo, oids)
    blobs = read(d, oids)
    data = {}
    for tag, h in commits.items():
        data[tag] = {}
        for p in sorted(paths[tag]):
            oid = trees[tag][p]
            buf = data[tag][p] = blobs[oid]
            manifest.append(dict(id=k, repo=repo, snapshot=tag, commit=h, path=p, blob=oid, sha256=sha(buf)))
        action = data[tag]["action.yml"]
        assert b"main: 'dist/index.js'" in action and b"using: 'node12'" in action
    assert data["parent"]["action.yml"] == data["current"]["action.yml"]
    return data["current"], data["parent"]


def unpack(dest, blob, name, version):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith((".js", ".json", ".d.ts", ".cjs")):
                continue
            parts = PurePosixPath(member.name).parts
            assert len(parts) > 1 and all(re.fullmatch(r"[\w@.+-]+", p) and p != ".." for p in parts[1:])
            target = dest.joinpath(*parts[1:])
            assert not target.exists() and target.resolve().is_relative_to(dest)
            put(target, archive.extractfile(member).read())
    meta = json.loads((dest / "package.json").read_bytes())
    assert (meta["name"], meta["version"]) == (name, version)


def modules(cache, root, k, lock, manifest):
    packages = json.loads(lock)["packages"]
    for name in PACKAGES:
        item = packages["node_modules/" + name]
        version, url, sri = (item[p] for p in ("version", "resolved", "integrity"))
        assert url == f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz"
        assert set(item.get("dependencies", {})).issubset(PACKAGES)
        previous = cache.parent / "v12"
        cached = (previous / "npm" / (digest(url.encode()) + ".tgz")).is_file()
        blob = verified_tarball(previous if cached else cache, url, sri)
        unpack(root / "node_modules" / name, blob, name, version)
        manifest.append(dict(id=k, package=name, version=version, url=url, integrity=sri))
    assert packages["node_modules/typescript"]["version"] == "4.7.4"


def variants(current, parent):
    before = b"catch (error) {\n    core.setFailed(error.message)\n  }"
    after = (b"catch (error) {\n    let message\n    if (error instanceof Error) message = error\n"
             b"    else message = String(error)\n    core.setFailed(message)\n  }")
    assert parent.count(before) == current.count(after) == 1
    undo = current.replace(after, before)
    assert undo == parent
    return {"A": current, "S": undo.replace(before, before.replace(b"(error)", b"(error: any)")), "U": undo}


def compile_arm(k, root, arm, buf, files):
    cwd = root / arm
    for p, body in files.items():
        if p == "tsconfig.json" or p.startswith("src/"):
            put(cwd / p, buf if p == MAIN else body)
    tsc = root / "node_modules/typescript/lib/tsc.js"
    args = [NODE, "--no-global-search-paths", str(tsc), "--project", ".", "--pretty", "false", "--newLine", "lf"]
    p = subprocess.run(args, cwd=cwd, capture_output=True, env=CLEAN, timeout=90)
    diagnostics = p.stdout.decode().strip().splitlines()
    print(k, arm, p.returncode, diagnostics[:3], p.stderr.decode()[:250], flush=True)
    assert not p.stderr
    if arm == "U":
        assert p.returncode != 0 and len(diagnostics) == 1 and "error TS2571:" in diagnostics[0]
    else:
        assert p.returncode == 0 and not diagnostics
    emitted = {"dist/" + f.name: sha(f.read_bytes()) for f in (cwd / "lib").glob("*.js")}
    label = {"A": "actual", "S": "selected", "U": "undo"}[arm]
    prev, = [x for x in rows(V12 / "replay-groups.csv") if x["id"] == k and x["arm"] == label]
    assert prev["sha"] == PROJECTS[k][1] and prev["unresolved"] == "0"
    assert len(diagnostics) == int(prev["messages"]) and prev["javascript"] == summary(emitted.items()), emitted
    if arm != "U":
        assert prev["diagnostics"] == summary([])
    return dict(id=k, arm=arm, source_sha256=sha(buf), tsc_exit=p.returncode, diagnostics=json.dumps(diagnostics),
                js_files=len(emitted), main_js=emitted["dist/main.js"], v12_js=summary(emitted.items()))
