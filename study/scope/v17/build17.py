"""Locked compilation of whole projects. Do not run lifecycle scripts."""
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from forecast17 import V17, bare, cohort, rows, tree

sys.path.insert(0, str(V17.parent / "v15"))
from build15 import CLEAN, NODE, digest, ensure, put, read, sha, summary, unpack
from declarations10 import get
from objects import fetch, missing
from alternatives12 import replace_spans, node
from run15 import dump, command, environment

TARGETS = {
    "P1159": (12, "14da114fc55a66004823cac169f533e9e9a39415", "src/utils.ts", "4.4.3"),
    "P1026": (3, "29c92e14928db8975b1c39823838edfe27febd49", "src/legacyapi/apirequests.ts", "4.5.5"),
}
LOCK = "package-lock.json"


def packages(k, files):
    deps = json.loads(files[LOCK])["dependencies"]
    need = {"typescript", *(x for x in deps if x.startswith("@types/"))}
    if k == "P1026":
        need.update(json.loads(files["package.json"])["dependencies"])
        need.update(("chai", "chai-exclude"))  # imported by the included *.test.ts files
    else:
        need.add("electron")  # declarations only, no Electron install or launch
    found = {}
    while need:
        name = need.pop()
        if name in found:
            continue
        entry = found[name] = deps[name]
        nested = entry.get("dependencies", {})
        if k == "P1026":
            need.update(set(entry.get("requires", {})) - set(nested))
        for child, item in nested.items():
            if k == "P1159" and child != "@types/node":
                continue
            assert not item.get("dependencies")
            found[name + "/node_modules/" + child] = item
            if k == "P1026":
                need.update(set(item.get("requires", {})) - set(nested))
    return found


def install(cache, root, item):
    path, entry = item
    name = path.split("/node_modules/")[-1]
    assert all(re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", p) for p in path.split("/node_modules/"))
    assert ".." not in path and not path.startswith(".")
    version, url, sri = (entry[p] for p in ("version", "resolved", "integrity"))
    assert url == f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz", url
    blob = get(url, cache / "npm" / (digest(url.encode()) + ".tgz"))
    algorithm, value = sri.split("-", 1)
    assert algorithm in ("sha1", "sha512")
    assert base64.b64encode(hashlib.new(algorithm, blob).digest()).decode() == value
    unpack(root / "node_modules" / path, blob, name, version)
    return dict(path=path, version=version, url=url, integrity=sri, sha256=sha(blob))


def extract(d, repo, ref, report):
    m = tree(d, ref)
    paths = sorted(p for p in m if p in (LOCK, "tsconfig.json", "package.json") or
                   (p.startswith("src/") and p.endswith((".ts", ".tsx", ".json"))))
    ensure(d, repo, [m[p] for p in paths])
    blobs = read(d, {m[p] for p in paths})
    files = {}
    for p in paths:
        assert "\\" not in p and ".." not in p and ":" not in p
        buf = files[p] = blobs[m[p]]
        report.append(dict(commit=ref, path=p, blob=m[p], sha256=sha(buf)))
    return files


def variants(cache, k, event, original, before):
    _, _, target, version = TARGETS[k]
    a, b = before.decode("utf-8-sig"), original.decode("utf-8-sig")
    inputs = {"a.ts": a, "b.ts": b}
    parsed = node(cache, version, inputs, mode="ranges12")
    left, = [x for x in parsed["a.ts"]["items"] if x["line"] == int(event["old_line"])]
    right, = [x for x in parsed["b.ts"]["items"] if x["line"] == int(event["new_line"])]
    assert left["kind"] == right["kind"] == "bare"
    old = a.encode("utf-16-le")[2*left["start"]:2*left["stop"]]
    offset = 2*(left["end"] - left["start"])
    alt = old[:offset] + ": any".encode("utf-16-le") + old[offset:]
    def put_back(buf):
        return replace_spans(b, [(right["start"], right["stop"], buf)]).encode()
    assert b.encode() == original and event["new_path"] == target
    return {"A": original, "S": put_back(alt), "U": put_back(old)}


def compile_arm(root, k, arm, files, compiler, version):
    cwd = root / arm
    for p, buf in files.items():
        if p != LOCK:
            put(cwd / p, buf)
    cmd = [NODE, "--no-global-search-paths", str(compiler / "node_modules/typescript/lib/tsc.js"),
           "--project", ".", "--pretty", "false", "--newLine", "lf"]
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, env=CLEAN, timeout=120)
    diagnostics = proc.stdout.decode().replace(str(root), "<root>").strip().splitlines()
    print(k, arm, version, proc.returncode, len(diagnostics), diagnostics[:5], proc.stderr.decode()[:150], flush=True)
    assert not proc.stderr
    out = cwd / "lib"
    def entries(ext):
        return [(p.relative_to(out).as_posix(), sha(p.read_bytes())) for p in out.rglob("*" + ext)]
    js, decl = entries(".js"), entries(".d.ts")
    name = TARGETS[k][2][4:-3] + ".js"
    assert js and decl and name in dict(js)
    return dict(arm=arm, ts=version, exit=proc.returncode, messages=len(diagnostics),
                diagnostics=json.dumps(diagnostics), source=sha(files[TARGETS[k][2]]),
                js_count=len(js), js=summary(js), target_js=dict(js)[name],
                declaration_count=len(decl), declarations=summary(decl))


def prepare(cache, root, k):
    pos, ref, path, version = TARGETS[k]
    event = rows(V17 / "edits.csv")[pos-1]
    assert event["sha"] == ref and event["id"] == k
    info, = [x for x in cohort() if x["id"] == k]
    v14 = cache.parent / "v14"
    d = bare(v14, k, "window")
    # A standalone runtime replay needs only the chosen commits and compiler.
    refs = [ref, event["previous"]] + ([info["parent"]] if k == "P1159" else [])
    if missing(d, refs):
        fetch(d, info["repo"], "--depth=3", ref + ":refs/study/v17")
    assert not missing(d, refs)
    report = []
    files = extract(d, info["repo"], ref, report)
    ensure(d, info["repo"], [event["old_oid"]])
    before = read(d, [event["old_oid"]])[event["old_oid"]]
    assert tree(d, event["previous"])[path] == event["old_oid"] and tree(d, ref)[path] == event["new_oid"]
    pkgs = packages(k, files)
    assert pkgs["typescript"]["version"] == version
    with ThreadPoolExecutor(max_workers=5) as pool:
        libs = list(pool.map(lambda item: install(cache, root, item), sorted(pkgs.items())))
    parser_root = root / "parser"
    alias = "ts" + version.replace(".", "")
    archive = cache / "npm" / (digest(pkgs["typescript"]["resolved"].encode()) + ".tgz")
    unpack(parser_root / "node_modules" / alias, archive.read_bytes(), "typescript", version)
    changes = variants(parser_root, k, event, files[path], before)
    builds = [compile_arm(root, k, arm, {**files, path: src}, root, version) for arm, src in changes.items()]
    if k == "P1159":
        hist = extract(d, info["repo"], info["parent"], report)
        assert hist[path] == before
        oldpkgs = packages(k, hist)
        assert set(pkgs) == set(oldpkgs)
        assert all(pkgs[n]["integrity"] == oldpkgs[n]["integrity"] for n in pkgs if n != "typescript")
        old = install(cache, root / "old", ("typescript", oldpkgs["typescript"]))
        libs.append(dict(old, path="old/typescript"))
        builds.append(compile_arm(root, k, "H", hist, root / "old", old["version"]))
    return {"sources.csv": report, "packages.csv": libs, "build.csv": builds}
