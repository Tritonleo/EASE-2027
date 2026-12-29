"""Pair snippets using git trees and syntax only. No forecast bit or reviewer outcome enters a packet."""
import argparse
import csv
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from collections import defaultdict

V19 = Path(__file__).resolve().parent
V17 = V19.parent / "v17"
sys.path.insert(0, str(V17))
from forecast17 import bare, tree, rows
from cohort12 import read


def token(text):
    return hashlib.sha256(text.encode()).hexdigest()


def select():
    sites = rows(V17 / "sites.csv")
    events = rows(V17 / "edits.csv")
    groups = defaultdict(list)
    def key(x):
        return x["id"], x["path"], x["line"]
    for i,x in enumerate(events,1):
        groups[key(x)].append((i,x))
    windows = {r["id"]:r for r in rows(V17 / "windows.csv")}
    history = {r["id"]:r for r in rows(V17 / "history.csv")}
    for x in sites:
        k,p,line = key(x)
        entries = groups[key(x)]
        has_first = bool(entries and int(entries[0][1]["elapsed"]) <= 30*86400)
        meta = dict(id=k,path=p,line=line)
        if not has_first:
            yield dict(**meta,primary=1,event="",before=history[k]["parent"],after=windows[k]["last30"],
                       source=p,at=line,oid=x["oid"])
        for idx,(eid,e) in enumerate(entries):
            yield dict(**meta,primary=int(has_first and idx == 0),event=eid,before=e["previous"],
                       after=e["sha"],source=e["old_path"],at=e["old_line"],oid=e["old_oid"])


def shorten(s, n):
    return s if len(s)<=n else s[:n//2] + " … " + s[-n//2:]


def sanitize(s):
    s = re.sub(r"https?://[^'\"\s\x60]+", "<url>", s)
    s = re.sub(r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "<mail>", s)
    return s


def snippet(x):
    return {p:sanitize(shorten(x[p],limit)) for p,limit in [("scope",94),("attempt",155),("handler",1050)]}


def closest(old, new, a, n):
    # Independent target locator. No use of the previously assigned match method or new line.
    for kind,i,j,p,q in SequenceMatcher(None,old,new,autojunk=False).get_opcodes():
        if i <= n < j:
            estimate = p+min(n-i,max(0,q-p-1))
            break
    else:
        raise ValueError("old line missing")
    def score(b):
        dist = abs(b["line"] - 1 - estimate)
        return (5*(a["attempt"]==b["attempt"])+3*(a["handler"]==b["handler"])
                + 3*int(bool(a["scope"]) and a["scope"]==b["scope"]) + 2/(1+dist))
    return estimate,score


def prepare(cache):
    entries = list(select())
    by_repo = defaultdict(list)
    for i,e in enumerate(entries):
        by_repo[e["id"]].append((i,e))
    targets,inputs = {},{}
    for k,items in by_repo.items():
        d = bare(cache,k,"window")
        refs = {e["after"] for _,e in items}
        maps = {ref:tree(d,ref) for ref in refs}
        ids = set()
        for i,e in items:
            prev,post = e["oid"],maps[e["after"]].get(e["source"])
            assert post, (k,i)
            ids.update([prev,post])
            ext = Path(e["source"]).suffix
            targets[i] = (prev+ext,post+ext)
        objs = read(d,ids)
        for i,e in items:
            for name in targets[i]:
                inputs[name] = objs[name.split(".")[0]].decode("utf-8-sig")
    cmd = ["node",str(V19/"extract19.cjs"),str(cache)]
    parsed = json.loads(subprocess.run(cmd,input=json.dumps(inputs).encode(),stdout=subprocess.PIPE,
                                       timeout=160,check=True).stdout)
    cases = []
    for i,e in enumerate(entries):
        before,after = targets[i]
        n = int(e["at"])-1
        a, = [x for x in parsed[before] if x["line"]==n+1]
        old, new = inputs[before].splitlines(), inputs[after].splitlines()
        estimate, score = closest(old,new,a,n)
        options = [x for x in parsed[after] if score(x)>=2.5 or abs(x["line"]-1-estimate)<=12]
        best = sorted(options,key=score,reverse=True)[:4]
        alternatives = [snippet(b) for b in sorted(best,key=lambda x:x["line"])]
        # Restrict the extra neighborhood to the local region and suppress comments.
        neighborhood = " ".join(z.strip() for z in new[max(0,estimate-2):estimate+3]
                                if not z.strip().startswith(("//","/*","*")))
        case = dict(old=snippet(a), candidates=alternatives, near=sanitize(shorten(neighborhood,190)))
        cases.append(case)
    assert len(entries)==82 and sum(e["primary"] for e in entries)==70
    return entries,cases


def bundle(cache,destination,record=False):
    entries,cases = prepare(cache)
    fingerprint = []
    for lane in ("alpha","beta"):
        folder = destination/lane
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(V19/"rubric.md",folder/"rubric.md")
        def pid(i):
            return token("review19:"+lane+":"+str(i))[:10]
        order = sorted(range(len(entries)),key=pid)
        text = "".join(json.dumps(dict(id=pid(i),**cases[i]),ensure_ascii=False)+"\n" for i in order)
        if re.search(r"\bP\d{3,4}\b|https?://|[a-f0-9]{40}|[A-Za-z]:\\",text):
            raise ValueError("inspect potential identifiers before release")
        (folder/"packet.jsonl").write_bytes(text.encode())
        for i,e in enumerate(entries):
            e[lane] = pid(i)
        fingerprint.append(dict(lane=lane,packet=token(text),rubric=token((folder/"rubric.md").read_text(encoding="utf8")),
                                count=len(order)))
    for name, data in (("key.csv",entries), ("packets.csv",fingerprint)):
        path=destination/name
        with path.open("w",encoding="utf8",newline="") as f:
            writer=csv.DictWriter(f,list(data[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
        if record:
            shutil.copyfile(path,V19/name)
        else:
            assert (V19/name).read_bytes()==path.read_bytes()
    print("packets",fingerprint)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("v14_cache",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    bundle(args.v14_cache.resolve(),args.destination.resolve(),args.record)
