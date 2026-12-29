"""After unblinding, audit *all* intermediate versions for controls with identical endpoint snippets."""
import argparse
import csv
import json
import subprocess
from collections import defaultdict,Counter
from pathlib import Path
from mask19 import V19, V17, rows, read, bare
from observed10 import diffs
from objects import git


def audit(cache):
    by_project = defaultdict(list)
    for i,r in enumerate(rows(V19/"key.csv"),1):
        if r["primary"]=="1" and not r["event"]:
            by_project[r["id"]].append((i,r))
    cases, payload = {}, {}
    for k,items in by_project.items():
        d = bare(cache,k,"window")
        interval, = {(x["before"], x["after"]) for _,x in items}
        revs = [interval[0]] + git(d,"rev-list","--first-parent","--reverse",
                                          interval[0]+".."+interval[1]).decode().splitlines()
        assert revs[-1]==interval[1]
        window, = [r for r in rows(V17/"windows.csv") if r["id"]==k]
        assert len(revs)==int(window["followup30"])+2
        changes = diffs(d,revs)
        oids = {}
        for i,r in items:
            ids = [r["oid"]]
            for h in revs[1:]:
                if r["path"] in changes[h]:
                    prev,cur = changes[h][r["path"]]
                    assert prev==ids[-1]
                    ids.append(cur)
            ext = Path(r["path"]).suffix
            oids.update({v+ext:v for v in ids if v})
            cases[i] = r, [v+ext if v else "" for v in ids], len(revs)-1, window["full30"]
        blobs = read(d,set(oids.values()))
        payload.update({name:blobs[h].decode("utf-8-sig") for name,h in oids.items()})
    result = subprocess.run(["node",str(V19/"extract19.cjs"),str(cache)],
                            input=json.dumps(payload).encode(),stdout=subprocess.PIPE,timeout=180,check=True)
    units = json.loads(result.stdout)
    stats = []
    for i,(r,ids,commits,full) in sorted(cases.items()):
        original = units[ids[0]]
        target, = [x for x in original if x["line"]==int(r["at"])]
        def count(items):
            return sum((x["scope"],x["attempt"],x["handler"]) ==
                       (target["scope"],target["attempt"],target["handler"]) for x in items)
        base = count(original)
        exceptions = sum(count(units.get(name,[]))!=base for name in ids[1:])
        stats.append(dict(index=i,id=r["id"],full30=full,revisions=commits,file_changes=len(ids)-1,
                          original_occurrences=base,changed_multiplicity=exceptions))
    assert len(stats)==60
    return stats


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("cache",type=Path)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    data=audit(args.cache.resolve())
    out = V19 if args.record else args.cache.resolve().parent/"v19/replication"
    out.mkdir(exist_ok=True,parents=True)
    dest = out/"interval.csv"
    with dest.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,list(data[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(data)
    if not args.record:
        assert dest.read_bytes()==(V19/dest.name).read_bytes()
    print(len(data),"controls,",sum(x["file_changes"] for x in data),"file transitions")
    print("exceptions",[(x["index"],x["changed_multiplicity"]) for x in data if x["changed_multiplicity"]])
