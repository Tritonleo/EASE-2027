"""Post-outcome external validity check. Use Jest's own Node loader, with no transforms."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from build17 import NODE, V17, CLEAN, command, put, prepare, dump, sha, rows

K = "P1159"
SUPPORT = V17 / "runner"


def observe(root, runner, arm, name, repeat):
    cwd = root / (arm + name + str(repeat))
    for file in (root / arm / "lib").glob("*.js"):
        put(cwd / "lib" / file.name, file.read_bytes())
    put(cwd / "package.json", (root / arm / "package.json").read_bytes())
    assert (cwd / "lib/utils.js").is_file()
    put(cwd / "read.test.js", (SUPPORT / "read.test.js").read_bytes())
    temp = cwd / "scratch"
    temp.mkdir()
    data = cwd / "data"
    data.mkdir()
    if name == "valid":
        put(data / "config.json", b'{"someData":"hey!"}')
    entry = runner / "node_modules/jest/bin/jest.js"
    config = json.dumps(dict(transform={},testEnvironment="node",cacheDirectory=str(temp)))
    cmd = command(root) + ["--allow-fs-read=" + str(runner), "--allow-fs-write=" + str(temp),
                           "--allow-fs-write=" + str(data), str(entry), "--config", config, "--runInBand",
                           "--no-cache", "--runTestsByPath", "read.test.js"]
    env = {**CLEAN, "TEMP": str(temp), "TMP": str(temp), "TMPDIR": str(temp), "CI": "1"}
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, timeout=45, stdin=subprocess.DEVNULL)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace")[:1300])
    stdout = p.stdout.decode()
    line, = [x for x in stdout.splitlines() if x.startswith("RESULT ")]
    obs = json.loads(line[7:])
    assert obs["probe"]["code"] == "ENOENT" and "ERR_ACCESS_DENIED" not in line
    return dict(case=name, arm=arm, exit=p.returncode, stdout=stdout, observation=obs)


def run(cache, record):
    runner = cache / "runner"
    version = json.loads((runner / "node_modules/jest/package.json").read_bytes())["version"]
    assert version == "29.7.0"
    lock = json.loads((runner / "package-lock.json").read_bytes())
    assert lock == json.loads((SUPPORT / "package-lock.json").read_bytes())
    out = SUPPORT if record else cache / "replication/runner"
    out.mkdir(exist_ok=True, parents=True)
    data = []
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        root = Path(folder)
        builds = prepare(cache, root, K)["build.csv"]
        previous = rows(V17 / K / "build.csv")
        assert [r["js"] for r in builds] == [r["js"] for r in previous]
        for name in ("missing", "valid"):
            seen = {}
            for rep, order in enumerate(("ASH", "HSA"), 1):
                for i, arm in enumerate(order, 1):
                    item = observe(root, runner, arm, name, rep)
                    assert item == seen.setdefault(arm, item)
                    print(name, arm, rep, item["observation"], flush=True)
                    data.append(dict(repeat=rep, order=i, **item))
    p = dump(out, "observations.jsonl", data)
    if not record:
        assert p.read_bytes() == (SUPPORT / p.name).read_bytes()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    run(args.cache.resolve(), args.record)
