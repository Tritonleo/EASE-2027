"""Run the pinned Electron executable from a private temporary working tree."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from setup18 import V18, V17, ID, VERSIONS, CHECKSUM, ARCHIVE, distribution, put, sha, rows, dump

def proc(exe, args, cwd, sandbox, extra=None):
    from private18 import execute
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC", "PROCESSOR_ARCHITECTURE",
                "SystemDrive", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "USERNAME", "PROGRAMDATA",
                "HOMEDRIVE", "HOMEPATH", "ProgramFiles", "ProgramFiles(x86)") if k in os.environ}
    for key in ("TEMP","TMP","HOME"):
        p = sandbox / ("temp" if key in ("TEMP","TMP") else key.lower())
        p.mkdir(parents=True, exist_ok=True)
        env[key] = str(p)
    env.update(V18_GUARD=str(sandbox / "guard.json"), V18_OUTPUT=str(sandbox / "result.json"),
               V18_DATA=str(sandbox / "data"), V18_LIB=str(cwd / "lib"),
               PATH=str(exe.parent)+os.pathsep+str(Path(os.environ["SystemRoot"]) / "System32"),
               NO_COLOR="1")
    env.update(extra or {})
    (sandbox / "data").mkdir()
    (sandbox / "temp/profile").mkdir(exist_ok=True)
    p = execute(exe, [*args, "--user-data-dir="+str(sandbox / "temp/profile"),
                      "--disable-background-networking","--disable-gpu"], cwd, env, sandbox)
    if p.returncode:
        print("Electron exit", p.returncode, p.stdout.decode(errors="replace")[-1800:],
              p.stderr.decode(errors="replace")[-1300:], flush=True)
    return p


def clean(folder):
    for i in range(15):
        try:
            folder.cleanup()
            return
        except PermissionError:
            if i == 14:
                raise
            time.sleep(.25)


def original(cache, run, arm, rep):
    deps = cache / "deps"
    cwd = deps / "projects" / arm
    runner = deps / "node_modules/electron-mocha/lib/main.js"
    # Invoke the original package's CLI main with an isolated profile and JSON reporting.
    p = proc(cache / "electron/electron.exe", [V18/"main18.js"], cwd, run,
             {"V18_MODE":"original","V18_CLI":str(runner)})
    raw = p.stdout.decode("utf8",errors="replace")
    if not (run / "guard.json").exists():
        raise RuntimeError(("guard", raw[:500], p.stderr.decode(errors="replace")[:700]))
    meta = json.loads((run / "guard.json").read_bytes())
    assert meta["electron"] == VERSIONS["electron"] and meta["type"] == "browser"
    report = json.loads(raw[raw.index("{"):])
    stats = {k:report["stats"][k] for k in ("suites","tests","passes","pending","failures")}
    tests = [dict(title=t["fullTitle"], status=state, message=t.get("err",{}).get("message",""))
             for state in ("passes","pending","failures") for t in report[state]]
    assert len(tests) == stats["tests"] and p.returncode == min(255,stats["failures"])
    print("spec", rep, arm, stats, flush=True)
    return dict(meta=meta, exit=p.returncode, stats=stats, tests=tests)


def repeats(cache, fn, arms, *args):
    results, seen = [], {}
    for rep, order in enumerate((arms, arms[::-1]), 1):
        for index, arm in enumerate(order, 1):
            folder = tempfile.TemporaryDirectory(dir=cache)
            try:
                result = fn(cache, Path(folder.name), arm, rep, *args)
            finally:
                clean(folder)
            assert seen.setdefault(arm, result) == result, ("unstable", arm)
            results.append(dict(arm=arm, repeat=rep, order=index, **result))
    return results
