"""Actual callers, one process per arm and input. Output never depends on a port or a temp path."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from build17 import CLEAN, TARGETS, V17, command, dump, environment, prepare, put, sha

READER = "P1159"
REQUEST = "P1026"
CASES = {"missing": None, "valid": '{"someData":"hey!"}', "directory": None, "invalid": "{"}


def inputs(k):
    if k == READER:
        return [dict(mode=m, case=n, content=v) for m in ("normal", "vm") for n, v in CASES.items()]
    return [dict(mode="loopback", case=n) for n in ("success", "timeout")]


def launch(root, k, spec, arm, rep):
    cwd = root / arm
    cmd = command(root)
    if k == READER:
        folder = cwd / ("data-" + spec["mode"] + "-" + spec["case"] + str(rep))
        folder.mkdir()
        path = folder / "config.json"
        if spec["case"] == "directory":
            path.mkdir()
        elif spec["content"] is not None:
            put(path, spec["content"].encode())
        cmd += ["--allow-fs-write=" + str(folder), "reader17.cjs", spec["mode"], str(path)]
    else:
        cmd += ["--allow-net", "request17.cjs", spec["case"]]
    return subprocess.Popen(cmd, cwd=cwd, env=CLEAN, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            stdin=subprocess.DEVNULL)


def finish(proc):
    try:
        stdout, stderr = proc.communicate(timeout=95)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise
    if proc.returncode:
        raise RuntimeError((proc.returncode, stdout[:300], stderr[:1100]))
    # Keep the Node warning. Drop the OS-assigned PID so repeat records compare bytewise.
    err = stderr.decode().replace(f"(node:{proc.pid})", "(node:<pid>)")
    if err and not err.startswith("(node:<pid>) ExperimentalWarning: The flag --allow-net"):
        raise RuntimeError(err[:600])
    result = json.loads(stdout)
    assert "ERR_ACCESS_DENIED" not in stdout.decode()
    return dict(exit=proc.returncode, stdout=stdout.decode(), stderr=err, observation=result)


def measure(root, k, spec, order):
    seen, logs = {}, []
    for repeat, arms in enumerate((order, order[::-1]), 1):
        print(k, spec["mode"], spec["case"], repeat, arms, flush=True)
        # Each process owns distinct files or a different OS-assigned loopback port.
        procs = {a: launch(root, k, spec, a, repeat) for a in arms}
        try:
            for pos, (a, p) in enumerate(procs.items(), 1):
                obs = finish(p)
                if repeat == 2:
                    assert seen[a] == obs, (spec, a, "unstable")
                seen[a] = obs
                logs.append(dict(mode=spec["mode"], case=spec["case"], arm=a, repeat=repeat, order=pos, **obs))
        finally:
            for p in procs.values():
                if p.poll() is None:
                    p.kill()
                    p.communicate()
    record = dict(mode=spec["mode"], case=spec["case"])
    for a, r in seen.items():
        obj = r["observation"]
        record[a] = obj["result"]["branch"]
        record[a + "_file" if k == READER else a + "_callbacks"] = (
            obj["state"] if k == READER else len(obj["callbacks"]))
    record["branch_diff"] = int(record["A"] != record["S"])
    print(record, flush=True)
    return record, logs


def run(cache, k, record=False):
    out = (V17 if record else cache / "replication") / k
    out.mkdir(exist_ok=True, parents=True)
    cases = inputs(k)
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        root = Path(folder)
        pack = prepare(cache, root, k)
        order = "ASH" if k == READER else "AS"
        for r in pack["build.csv"]:
            if r["arm"] in order:
                assert r["messages"] == r["exit"] == 0
        harness = "reader17.cjs" if k == READER else "request17.cjs"
        env = environment(root)
        env.update(tsc=TARGETS[k][3], caller=sha((V17 / harness).read_bytes()),
                   extra_flag="--allow-fs-write=<fixture-dir>" if k == READER else "--allow-net")
        env["base_permissions"] = env.pop("permissions")
        for arm in order:
            put(root / arm / harness, (V17 / harness).read_bytes())
        pairs, records = [], []
        for spec in cases:
            row, detail = measure(root, k, spec, order)
            pairs.append(row)
            records.extend(detail)
    pack.update({"environment.json": [env], "inputs.jsonl": cases,
                 "pairs.csv": pairs, "observations.jsonl": records})
    paths = [dump(out, name, data) for name, data in pack.items()]
    if not record:
        for p in paths:
            assert p.read_bytes() == (V17 / k / p.name).read_bytes(), p
        print(k, len(paths), "artifacts reproduced")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="v17 cache next to the v14 cache")
    parser.add_argument("id", choices=list(TARGETS))
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    run(args.cache.resolve(), args.id, args.record)
