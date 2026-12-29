"""Unseal the two fixed ratings and retain censoring when estimating 30-day performance."""
import argparse
from collections import Counter
import csv
from pathlib import Path

from seal19 import V19, LANES, load, rating, sha

V17 = V19.parent / "v17"
VALUES = {"1":"yes","0":"no","":"unknown"}
KINDS = {"alias":"cast","guard":"guard","timeout":"flow","argument":"other","report":"guard",
         "any":"any","scope_change":"other","unchanged":"same","ambiguous":"unknown",
         "weak_refactor":"unknown","removed":"unknown"}


def baseline():
    return {(r["id"],r["path"],r["line"]):r for r in load(V17 / "outcomes.csv")}


def unseal():
    answers = {}
    for r in load(V19 / "seal.csv"):
        path = V19 / (r["lane"]+".csv")
        assert sha(path) == r["ratings"]
        answers[r["lane"]] = {z["id"]:z for z in rating(path)}
    assert set(answers) == set(LANES)
    reference = baseline()
    events = load(V17 / "review.csv")
    durations = {r["id"]:r["full30"] for r in load(V17 / "windows.csv")}
    joined = []
    for i, row in enumerate(load(V19 / "key.csv"),1):
        k,p,l = (row[t] for t in ("id","path","line"))
        x = reference[k,p,l]
        if row["event"]:
            event = events[int(row["event"])-1]
            assert all(row[b]==event[b] for b in ("id","line","event"))
            old,kind = VALUES[event["judgment"]],KINDS[event["action"]]
        else:
            old = VALUES[x["day30"]]
            kind = "same" if old=="no" else "unknown"
        item = dict(index=i,id=k,path=p,line=l,primary=row["primary"],event=row["event"],stratum=x["stratum"],
                    N=x["N"],full30=durations[k],old=old,old_kind=kind)
        for side in LANES:
            a = answers[side][row[side]]
            for key in ("match","change","kind"):
                item[side+"_"+key] = a[key]
        item["both_clear"] = int(all(item[s+"_match"]=="clear" for s in LANES))
        item["consensus"] = item["alpha_change"] if item["alpha_change"]==item["beta_change"] else "unknown"
        item["day30"] = ""
        if row["primary"]=="1":
            item["day30"] = censored(item, item["consensus"])
            assert old == VALUES[x["day30"]]
        joined.append(item)
    assert len(joined)==82 and len({r["event"] for r in joined if r["event"]})==len(events)
    return joined


def censored(row, answer):
    return "unknown" if answer=="no" and row["full30"]=="0" else answer


def agreement(pairs):
    n = len(pairs)
    assert n
    a,b = map(Counter,zip(*pairs))
    same = sum(x==y for x,y in pairs)
    cross = sum(a[z]*b[z] for z in a)
    den = n*n-cross
    return dict(n=n,agree=same,rate=f"{same/n:.6f}",expected=f"{cross/n**2:.6f}",
                kappa=f"{(n*same-cross)/den:.6f}" if den else "")


def stats(data):
    primary = [r for r in data if r["primary"]=="1"]
    groups = dict(all_pairs=data, all_primary=primary,new_primary=[r for r in primary if r["stratum"]=="new"],
                  overlap_primary=[r for r in primary if r["stratum"]=="overlap"],
                  events=[r for r in data if r["event"]], extra=[r for r in data if r["primary"]=="0"],
                  both_definite=[r for r in data if r["alpha_change"]!="unknown" and r["beta_change"]!="unknown"])
    for name, subset in groups.items():
        for field in ("change","match","kind"):
            pairs = [(r["alpha_"+field], r["beta_"+field]) for r in subset]
            yield dict(group=name,field=field,comparison="alpha_beta",**agreement(pairs))
        for side in LANES:
            # An incomplete unchanged control has no known endpoint, even if its two snippets agree.
            eligible = [r for r in subset if r["event"] or r["old"]!="unknown"]
            for what, field in (("old","change"),("old_kind","kind")):
                pairs = [(r[what],r[side+"_"+field]) for r in eligible]
                if pairs:
                    yield dict(group=name,field=field,comparison="original_"+side,**agreement(pairs))


def scores(data):
    old = baseline()
    adj, = load(V19 / "adjudication.csv")
    e = load(V17/"edits.csv")[int(adj["event"])-1]
    assert adj["id"]==e["id"] and e["sha"]==adj["commit"]
    reviewed = data[int(next(x["index"] for x in data if x["event"]==adj["event"]))-1]
    assert (reviewed["old"],reviewed["consensus"])==(adj["original"],adj["reviewed"])
    for group in ("new","overlap","all"):
        subset = [r for r in data if r["primary"]=="1" and group in ("all",r["stratum"])]
        for arm in ("original","alpha","beta","consensus","both_clear","agreed_definite",
                    "original365","adjudicated365"):
            counts = Counter()
            for r in subset:
                if arm.endswith("365"):
                    val = VALUES[old[r["id"],r["path"],r["line"]]["day365"]]
                    if (r["id"],r["path"],r["line"])==(e["id"],e["path"],e["line"]) and arm=="adjudicated365":
                        assert val=="unknown"
                        val = adj["reviewed"]
                elif arm in LANES:
                    val = censored(r,r[arm+"_change"])
                elif arm=="original":
                    val = r["old"]
                else:
                    val = r["day30"]
                    if arm=="both_clear" and not r["both_clear"]:
                        val="excluded"
                    if arm=="agreed_definite" and val=="unknown":
                        val="excluded"
                counts[r["N"],val]+=1
            yield dict(group=group,analysis=arm,days=365 if arm.endswith("365") else 30,
                       sites=len(subset),hit=counts["1","yes"],unchanged_selected=counts["1","no"],
                       missed=counts["0","yes"],unchanged_other=counts["0","no"],
                       unknown=counts["0","unknown"]+counts["1","unknown"],
                       excluded=counts["0","excluded"]+counts["1","excluded"])


def results():
    data = unseal()
    tab = []
    for field in ("change","match","kind"):
        tally = Counter((r["alpha_"+field],r["beta_"+field]) for r in data)
        tab.extend(dict(field=field,alpha=a,beta=b,n=n) for (a,b),n in sorted(tally.items()))
    return {"joined.csv":data,"agreement.csv":list(stats(data)),"counts.csv":tab,"sensitivity.csv":list(scores(data))}


def run(out, record=False):
    out.mkdir(exist_ok=True,parents=True)
    for filename,content in results().items():
        dest = out / filename
        with dest.open("w",encoding="utf8",newline="") as f:
            w = csv.DictWriter(f,list(content[0]),lineterminator="\n")
            w.writeheader()
            w.writerows(content)
        if not record:
            assert dest.read_bytes()==(V19 / filename).read_bytes(), filename
        print(filename,len(content))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("cache",type=Path)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    run(V19 if args.record else args.cache/"replication",args.record)
