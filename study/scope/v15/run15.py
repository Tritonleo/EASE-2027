"""Paired local runs. No installs, workflow scripts or real Actions credentials."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import platform
from pathlib import Path
import re
import subprocess
import tempfile

from build15 import (CLEAN, ENTRY, MAIN, NODE, PROJECTS, V15, WORKFLOW,
                     compile_arm, modules, put, sources, variants)
from cases15 import cases

BASE = ["--permission", "--no-global-search-paths", "--unhandled-rejections=strict"]


def command(root):
    return [NODE, *BASE, "--allow-fs-read=" + str(root)]


def environment(root):
    js = """const scopes=['net','fs.write','child','worker','addons','ffi'];
        console.log(JSON.stringify({node:process.version,platform:process.platform,arch:process.arch,
          permissions:Object.fromEntries(scopes.map(s=>[s,process.permission.has(s)]))}))"""
    meta = json.loads(subprocess.check_output(command(root) + ["-e", js], cwd=root, env=CLEAN, timeout=15))
    assert int(meta["node"].split(".")[0][1:]) >= 26 and not any(meta["permissions"].values())
    return {**meta, "flags": BASE, "python": platform.python_version(), "tsc": "4.7.4"}


def observe(root, spec, arm):
    cwd = root / arm
    env = {**CLEAN, **{"INPUT_" + k.upper(): v for k, v in spec["inputs"].items()}}
    entry = "dist/index.js" if arm in ("B", "P") else "lib/main.js"
    args = [entry]
    if spec["probe"]:
        assert arm in ("A", "S")
        js = ("const c=require('@actions/core'), original=c.getInput;"
              "c.getInput=()=>{c.getInput=original;throw " + spec["probe"] + "};require('./lib/main.js')")
        args = ["-e", js]
    proc = subprocess.run(command(root) + args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=20)
    stderr = proc.stderr.decode().replace(str(cwd), "<run>").replace(cwd.as_posix(), "<run>")
    stdout = proc.stdout.decode()
    if stderr and not (spec["case"] == "throw-null" and arm == "S" and
                       "TypeError: Cannot read properties of null" in stderr):
        raise RuntimeError((spec["case"], arm, stderr[:1200]))
    assert proc.returncode in (0, 1) and (proc.returncode == 0) == (spec["group"] in ("workflow", "success"))
    return dict(exit=proc.returncode, stdout=stdout, stderr=stderr)


def endpoints(result):
    lines = result["stdout"].splitlines()
    return (result["exit"], [x for x in lines if x.startswith("::set-output ")],
            [x[len("::error::"):] for x in lines if x.startswith("::error::")])


def compare(spec, runs):
    a, s = runs["A"], runs["S"]
    ac, ao, ae = endpoints(a)
    sc, so, se = endpoints(s)
    prefix = ""
    if len(ae) == len(se) == 1:
        m = re.fullmatch(r"(Error|TypeError|SyntaxError): " + re.escape(se[0]), ae[0])
        if m and not (ac != sc or ao != so or a["stderr"] != s["stderr"]):
            prefix = m[1]
    def same(x, y):
        return int(runs[x] == runs[y]) if y in runs else ""
    return dict(id=spec["id"], case=spec["case"], group=spec["group"],
                exit_diff=int(ac != sc), output_diff=int(ao != so), error_diff=int(ae != se),
                prefix_only=prefix, stderr_diff=int(a["stderr"] != s["stderr"]),
                A_eq_S=same("A", "S"), A_eq_bundle=same("A", "B"), S_eq_parent=same("S", "P"),
                A_errors=json.dumps(ae), S_errors=json.dumps(se))


def pair(base, spec):
    root = base / spec["id"]
    order = ["A", "S"] if spec["probe"] else ["A", "S", "B", "P"]
    records = []
    runs = {}
    for repeat, arms in enumerate([order, order[::-1]], 1):
        for index, arm in enumerate(arms, 1):
            result = observe(root, spec, arm)
            if repeat == 2:
                assert result == runs[arm], (spec["case"], arm, "unstable")
            runs[arm] = result
            records.append(dict(id=spec["id"], case=spec["case"], repeat=repeat, order=index, arm=arm, **result))
    row = compare(spec, runs)
    print(row["id"], row["case"], row["A_errors"], row["S_errors"], flush=True)
    return row, records


def dump(out, name, data):
    path = out / name
    if path.suffix == ".csv":
        with path.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
    else:
        with path.open("w", encoding="utf8", newline="\n") as f:
            for row in data:
                print(json.dumps(row, sort_keys=True, ensure_ascii=False), file=f)
    return path


def run(cache, record=False):
    out = V15 if record else cache / "replication"
    out.mkdir(parents=True, exist_ok=True)
    src, packages, builds, inputs, pairs, logs = [], [], [], [], [], []
    with tempfile.TemporaryDirectory(dir=cache) as directory:
        base = Path(directory)
        env = environment(base)
        print(env, flush=True)
        for k in PROJECTS:
            root = base / k
            current, parent = sources(cache, k, src)
            modules(cache, root, k, current["package-lock.json"], packages)
            for arm, buf in variants(current[MAIN], parent[MAIN]).items():
                builds.append(compile_arm(k, root, arm, buf, current))
            for key, files in (("B", current), ("P", parent)):
                for path in ENTRY:
                    put(root / key / path, files[path])
            inputs.extend(cases(k, current[WORKFLOW], current["action.yml"]))
        with ThreadPoolExecutor(max_workers=4) as pool:
            for row, records in pool.map(lambda spec: pair(base, spec), inputs):
                pairs.append(row)
                logs.extend(records)
    items = {"environment.json": [env], "sources.csv": src, "packages.csv": packages,
             "build.csv": builds, "inputs.jsonl": inputs, "observations.jsonl": logs, "pairs.csv": pairs}
    paths = [dump(out, name, data) for name, data in items.items()]
    print(len(pairs), "pairs,", len(logs), "processes", flush=True)
    if not record:
        diff = [p.name for p in paths if p.read_text(encoding="utf8") != (V15 / p.name).read_text(encoding="utf8")]
        if diff:
            raise SystemExit(f"Different files in {out}: {diff}")
        print("All seven artifacts reproduced.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--record", action="store_true", help="update tracked artifacts after completed runs")
    args = parser.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    run(args.cache.resolve(), args.record)
