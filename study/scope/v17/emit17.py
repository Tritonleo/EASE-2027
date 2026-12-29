import json
import subprocess
from forecast17 import arguments, V17, cohort, rows, bare, write
from cohort12 import read


def screen(cache, out, show=False):
    projects = {r["id"]: r for r in cohort()}
    events = rows(out / "edits.csv")
    jobs, ids, data = [], [], []
    for i, event in enumerate(events, 1):
        k = event["id"]
        meta = {key: event[key] for key in ("id", "step", "sha", "path", "line")}
        state = ("unmatched" if not event["new_path"] else "already_typed" if event["old_kind"] != "bare"
                 else "pending")
        data.append(dict(event=i, **meta, state=state, A="", S=""))
        if state != "pending":
            continue
        keys = event["old_oid"], event["new_oid"]
        blobs = read(bare(cache, k, "window"), set(keys))
        before, after = (blobs[h].decode("utf-8-sig") for h in keys)
        jobs.append(dict(**event, ts=projects[k]["new_ts"], before=before, after=after))
        ids.append(i)
    cmd = ["node", str(V17 / "emit17.cjs"), str(cache)]
    results = json.loads(subprocess.run(cmd, input=json.dumps(jobs).encode(), stdout=subprocess.PIPE,
                                       check=True, timeout=180).stdout)
    assert len(results) == len(ids)
    for i, r in zip(ids, results):
        state = "same_js" if r["A"] == r["S"] else "changed_js"
        data[i-1].update(state=state, A=r["A"], S=r["S"])
        if show:
            print(i, data[i-1]["id"], state, " ".join(r["old"].split())[:270], "=>", " ".join(r["current"].split())[:330])
    write(out / "emit.csv", data)


if __name__ == "__main__":
    screen(*arguments(), show=True)
