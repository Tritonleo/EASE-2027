"""Replay P308's three successive snapshots plus one one-site alternative."""
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

V16 = Path(__file__).resolve().parent
sys.path.insert(0, str(V16.parent / "v15"))
from build15 import (CLEAN, NODE, bare, digest, ensure, fetch, missing, put,
                     read, rows, sha, summary, tree, unpack)
from declarations10 import get

K = "P308"
REPO = "bblacey/ezlo-hub-kit"
REFS = {"A": "404d7b9bcedbeccb43e29532d5f51fd7ecf5adf9",
        "U": "da39a48fafa2471cd4fdcab88c5d813894308f07",
        "H": "9e0e0614a385cd59b6fe16fc3aca3e12222cdfcc"}
HUB = "src/EzloHub.ts"
LOCK = "package-lock.json"


def sources(cache):
    v10 = V16.parent / "v10"
    row, = [x for x in rows(v10 / "history.csv") if x["id"] == K]
    edit, = [x for x in rows(v10 / "edits.csv") if x["id"] == K and x["line"] == "134"]
    assert (row["repo"], row["parent"], row["upgrade"]) == (REPO, REFS["H"], REFS["U"])
    assert (edit["previous"], edit["sha"]) == (REFS["U"], REFS["A"])
    previous = cache.parent / "v10"
    d = bare(previous if (previous / "window" / "P308.git").is_dir() else cache, K, "window")
    if missing(d, list(REFS.values())):
        fetch(d, REPO, "--depth=3", REFS["A"] + ":refs/study/v16")
    trees = {key: tree(d, commit) for key, commit in REFS.items()}
    assert trees["U"][HUB] == edit["old_oid"] and trees["A"][HUB] == edit["new_oid"]
    for p, q, expected in (("A", "U", {"package.json", HUB}), ("U", "H", {LOCK})):
        assert {i for i in trees[p].keys() | trees[q].keys() if trees[p].get(i) != trees[q].get(i)} == expected
    paths = sorted(p for p in trees["A"] if p.startswith("src/") or p in (LOCK, "package.json", "tsconfig.json"))
    assert len(paths) == 8
    ids = {m[p] for m in trees.values() for p in paths}
    ensure(d, REPO, ids)
    blobs = read(d, ids)
    files, report = {}, []
    for tag, m in trees.items():
        files[tag] = {p: blobs[m[p]] for p in paths}
        for p, buf in files[tag].items():
            report.append(dict(snapshot=tag, commit=REFS[tag], path=p, blob=m[p], sha256=sha(buf)))
        assert json.loads(files[tag]["package.json"])["main"] == "lib/cjs/index.js"
    before = files["U"][HUB]
    assert files["A"][HUB] == before.replace(b"return err;", b"throw err;", 1)
    clause = b"catch(err) {\n      console.log('Failed to instantiate ezlo hub due to error: ', err);\n      return err;"
    assert before.count(clause) == 1
    files["S"] = {**files["A"], HUB: before.replace(clause, clause.replace(b"(err)", b"(err: any)"))}
    return files, report


def dependency_set(files):
    lock = json.loads(files["A"][LOCK])["dependencies"]
    old = json.loads(files["H"][LOCK])["dependencies"]
    assert {p for p in lock.keys() | old.keys() if lock.get(p) != old.get(p)} == {"typescript"}
    assert lock["typescript"]["version"] == "4.4.2" and old["typescript"]["version"] == "4.3.5"
    pending = set(json.loads(files["A"]["package.json"])["dependencies"])
    pending.update(p for p in lock if p.startswith("@types/"))
    result = {"typescript": lock["typescript"], "historical/typescript": old["typescript"]}
    while pending:
        name = pending.pop()
        if name in result:
            continue
        item = result[name] = lock[name]
        nested = item.get("dependencies", {})
        pending.update(set(item.get("requires", {})) - set(nested))
        for child, sub in nested.items():
            assert not sub.get("dependencies")
            result[name + "/node_modules/" + child] = sub
            pending.update(set(sub.get("requires", {})) - set(nested))
    return result


def install(cache, root, item):
    path, entry = item
    name = path.split("/node_modules/")[-1].removeprefix("historical/")
    assert re.fullmatch(r"(?:@types/)?[\w.-]+", name) and ".." not in path
    version, url, sri = (entry[p] for p in ("version", "resolved", "integrity"))
    assert url == f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz"
    blob = get(url, cache / "npm" / (digest(url.encode()) + ".tgz"))
    algorithm, value = sri.split("-", 1)
    assert algorithm in ("sha1", "sha512")
    assert base64.b64encode(hashlib.new(algorithm, blob).digest()).decode() == value
    unpack(root / "node_modules" / path, blob, name, version)
    return dict(path=path, version=version, url=url, integrity=sri, sha256=sha(blob))


def modules(cache, root, files):
    items = sorted(dependency_set(files).items())
    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(lambda item: install(cache, root, item), items))


def build(root, arm, files):
    cwd = root / arm
    for p, buf in files.items():
        if p != LOCK:
            put(cwd / p, buf)
    historic = arm == "H"
    folder = "historical/typescript" if historic else "typescript"
    cmd = [NODE, "--no-global-search-paths", str(root / "node_modules" / folder / "lib/tsc.js"),
           "--project", ".", "--pretty", "false", "--newLine", "lf"]
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, env=CLEAN, timeout=120)
    diagnostics = proc.stdout.decode().strip().splitlines()
    print(arm, proc.returncode, diagnostics[:5], proc.stderr.decode()[:300], flush=True)
    assert not proc.stderr
    out = cwd / "lib/cjs"
    def signature(suffix):
        entries = [(p.relative_to(out).as_posix(), sha(p.read_bytes())) for p in out.rglob("*" + suffix)]
        assert len(entries) == 5
        return summary(entries)
    return dict(arm=arm, typescript="4.3.5" if historic else "4.4.2", source_sha256=sha(files[HUB]),
                tsc_exit=proc.returncode, diagnostics=json.dumps(diagnostics),
                js=signature(".js"), hub_js=sha((out / "EzloHub.js").read_bytes()), declarations=signature(".d.ts"))
