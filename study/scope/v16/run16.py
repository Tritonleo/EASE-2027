"""Measure the public Promise contract with no injected values or replacement modules."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from build16 import CLEAN, NODE, V16, build, modules, put, sha, sources
from run15 import command, dump, environment

CASES = [
    dict(case="no-entry", call="createHub", fixture="{}"),
    dict(case="no-file", call="createHub", fixture=None),
    dict(case="invalid-json", call="createHub", fixture="{"),
    dict(case="valid-record", call="resolver", fixture='{"demo-hub":{"user":"sample","token":"unused"}}'),
]
ORDER = ["A", "S", "H"]


def compile_caller(root, arm):
    cwd = root / arm
    code = (V16 / "caller.ts").read_bytes()
    put(cwd / "caller.ts", code)
    cmd = [NODE, "--no-global-search-paths", str(root / "node_modules/typescript/lib/tsc.js"),
           "--strict", "--target", "es2019", "--module", "commonjs", "--esModuleInterop",
           "--newLine", "lf", "--pretty", "false", "caller.ts"]
    p = subprocess.run(cmd, cwd=cwd, env=CLEAN, timeout=120, capture_output=True)
    print(arm, "caller", p.returncode, p.stdout.decode()[:400], p.stderr.decode()[:200], flush=True)
    assert p.returncode == 0 and not p.stderr and not p.stdout
    return sha((cwd / "caller.js").read_bytes())


def observe(root, arm, spec):
    cwd = root / arm
    path = cwd / "fixture.json"
    if spec["fixture"] is None:
        path.unlink(missing_ok=True)
    else:
        put(path, spec["fixture"].encode())
    # Only the resolver control has a configured device. It never calls createHub.
    assert (spec["call"] == "resolver") == ("demo-hub" in (spec["fixture"] or ""))
    p = subprocess.run(command(root) + ["caller.js", spec["call"]], cwd=cwd, env=CLEAN,
                       stdin=subprocess.DEVNULL, timeout=15, capture_output=True)
    def clean(data):
        # A missing-file error embeds the absolute path both in a stack and in JSON.
        text = data.decode()
        for prefix in (json.dumps(str(cwd), ensure_ascii=False)[1:-1], str(cwd), cwd.as_posix()):
            text = text.replace(prefix, "<run>")
        assert root.name not in text
        return text
    stdout, stderr = clean(p.stdout), clean(p.stderr)
    if p.returncode or stderr:
        raise RuntimeError((spec["case"], arm, p.returncode, stdout[:500], stderr[:1200]))
    result, = [json.loads(line[7:]) for line in stdout.splitlines() if line.startswith("RESULT ")]
    assert "ERR_ACCESS_DENIED" not in stdout and "permission" not in result["message"].lower()
    return dict(exit=p.returncode, stdout=stdout, stderr=stderr, **result)


def measure(root, spec):
    records, seen = [], {}
    for repeat, order in enumerate((ORDER, ORDER[::-1]), 1):
        for i, arm in enumerate(order, 1):
            record = observe(root, arm, spec)
            records.append(dict(case=spec["case"], repeat=repeat, order=i, arm=arm, **record))
            if repeat == 2:
                assert seen[arm] == record, (spec["case"], arm, "unstable")
            seen[arm] = record
    a, s, h = (seen[x] for x in ORDER)
    row = dict(case=spec["case"], call=spec["call"], A=a["branch"], S=s["branch"], H=h["branch"],
               A_payload=a["payload"], S_payload=s["payload"], H_payload=h["payload"],
               same_message=int(a["message"] == s["message"] == h["message"]),
               callback_diff=int(a["branch"] != s["branch"]), message=a["message"])
    print(row, flush=True)
    return row, records


def run(cache, record):
    out = V16 if record else cache / "replication"
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        root = Path(tmp)
        env = environment(root)
        env.update(tsc="4.4.2", historical_tsc="4.3.5", caller_tsc="4.4.2",
                   caller_source_sha256=sha((V16 / "caller.ts").read_bytes()))
        files, src = sources(cache)
        packages = modules(cache, root, files)
        builds = {arm: build(root, arm, files[arm]) for arm in ("A", "S", "U", "H")}
        for arm in ORDER:
            assert builds[arm]["tsc_exit"] == 0 and builds[arm]["diagnostics"] == "[]"
        undo = builds["U"]
        errors = json.loads(undo["diagnostics"])
        assert undo["tsc_exit"] != 0 and len(errors) == 1 and "TS2322" in errors[0]
        assert undo["js"] == builds["S"]["js"] != builds["A"]["js"]
        assert len({r["declarations"] for r in builds.values()}) == 1
        for arm, row in builds.items():
            row["caller_js"] = compile_caller(root, arm) if arm in ORDER else ""
        assert len({builds[x]["caller_js"] for x in ORDER}) == 1
        pairs, logs = [], []
        for spec in CASES:
            row, traces = measure(root, spec)
            pairs.append(row)
            logs.extend(traces)
    items = {"environment.json": [env], "sources.csv": src, "packages.csv": packages,
             "build.csv": list(builds.values()), "inputs.jsonl": CASES, "observations.jsonl": logs, "pairs.csv": pairs}
    paths = [dump(out, name, data) for name, data in items.items()]
    print(len(pairs), "inputs,", len(logs), "processes", flush=True)
    if not record:
        diff = [p.name for p in paths if p.read_text(encoding="utf8") != (V16 / p.name).read_text(encoding="utf8")]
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
