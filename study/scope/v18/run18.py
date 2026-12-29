"""Launch the actual Electron project tests and the separate entrypoint matrix."""
import argparse
import json
from pathlib import Path
from setup18 import setup, V18, VERSIONS, CHECKSUM, ARCHIVE, URL, sha, dump
from launch18 import proc, original, repeats


def native(cache, run, arm, rep, mode):
    cwd = cache / "deps/projects" / arm
    p = proc(cache / "electron/electron.exe", [V18 / "main18.js"], cwd, run, {"V18_MODE":mode})
    path = run / "result.json"
    if not path.exists() or p.returncode:
        raise RuntimeError(path.read_text(encoding="utf8")[:1200] if path.exists() else "no result")
    obj = json.loads(path.read_bytes())
    assert obj["electron"] == VERSIONS["electron"] and obj["probe"]["code"] == "ENOENT"
    assert obj["type"] == {"main":"browser", "renderer":"renderer"}[mode]
    assert len(obj["observations"]) == 8
    for x in obj["observations"]:
        assert x["result"].get("code") not in ("EACCES", "EPERM", "ERR_ACCESS_DENIED")
        if x["state"] == "file":
            filepath = run / "data" / (x["entry"] + "-" + x["input"] + ".json")
            assert filepath.read_text(encoding="utf8") == x["content"]
    print(mode, rep, arm, obj["probe"], [x["result"]["branch"] for x in obj["observations"]], flush=True)
    return dict(mode=mode, exit=p.returncode, **obj)


def summarize(data):
    groups = {}
    for proc_ in data:
        for obs in proc_["observations"]:
            key = (proc_["mode"], obs["entry"], obs["input"])
            vals = groups.setdefault(key,{})
            assert vals.setdefault(proc_["arm"],obs) == obs
    return [dict(mode=m, entry=e, case=c, A=g["A"]["result"]["branch"], S=g["S"]["result"]["branch"],
                 H=g["H"]["result"]["branch"], A_state=g["A"]["state"], S_state=g["S"]["state"],
                 A_eq_S=int(g["A"]==g["S"]), A_eq_H=int(g["A"]==g["H"])) for (m,e,c), g in groups.items()]


def run(cache, record):
    exe, deps = setup(cache)
    assert not (exe.parent / "resources/app").exists()
    out = V18 if record else cache / "replication"
    out.mkdir(exist_ok=True, parents=True)
    data = repeats(cache,original,"AS")
    paths = [dump(out,"specs.jsonl",data)]
    observations = []
    for mode in ("main","renderer"):
        observations.extend(repeats(cache,native,"ASH",mode))
    manifest = dict(archive=URL+ARCHIVE, sha256=CHECKSUM, platform="win32-x64", tools=VERSIONS,
                    lock=sha((deps / "package-lock.json").read_bytes()),
                    harness={p:sha((V18 / p).read_bytes()) for p in
                             ("main18.js","guard.cjs","preload18.js","read18.js","local.html")})
    for file, dataset in (("native.jsonl",observations),("pairs.csv",summarize(observations)),("environment.json",[manifest])):
        paths.append(dump(out,file,dataset))
    if not record:
        for f in paths:
            assert f.read_bytes() == (V18 / f.name).read_bytes(), f.name
        print("Four Electron artifacts reproduced", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache",type=Path)
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    run(args.cache.resolve(),args.record)
