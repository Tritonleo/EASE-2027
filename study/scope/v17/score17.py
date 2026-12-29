"""Classify observed edits only. No runtime inference from static exclusions."""
from collections import defaultdict, Counter
from forecast17 import arguments, rows, V17, RULES, write
from observed10 import DAY


def score(out):
    sites = rows(out / "sites.csv")
    windows = {r["id"]: r for r in rows(out / "windows.csv")}
    edits = rows(out / "edits.csv")
    review = rows(V17 / "review.csv")
    assert len(review) == len(edits)
    events = defaultdict(list)
    def key(x):
        return x["id"], x["path"], x["line"]
    for i, (e, r) in enumerate(zip(edits, review), 1):
        assert int(r["event"]) == i and all(e[k] == r[k] for k in ("id", "step", "line"))
        assert r["judgment"] in ("", "0", "1") and r["evidence"]
        events[key(e)].append({**e, **r})
    assert len(sites) == len({key(x) for x in sites}) and events.keys() <= {key(x) for x in sites}
    tags, performance = [], []
    for x in sites:
        w = windows[x["id"]]
        tests = events[key(x)]
        row = {p:x[p] for p in ("id", "stratum", "path", "line", "N")}
        first = next((r for r in tests if r["judgment"] == "1"), {})
        for horizon, full in (("upgrade", "1"), ("day30", w["full30"]), ("day365", w["full"])):
            candidates = [r for r in tests if (r["step"] == "0" if horizon == "upgrade"
                          else int(r["elapsed"]) <= DAY * (30 if horizon == "day30" else 365))]
            decisions = {t["judgment"] for t in candidates}
            row[horizon] = "1" if "1" in decisions else "" if "" in decisions or full == "0" else "0"
        tags.append(dict(**row, first_event=first.get("event", ""), first_change=first.get("action", ""),
                         first_commit=first.get("sha",""), first_elapsed=first.get("elapsed","")))
    for group in ("new", "overlap", "all"):
        indices = [i for i,x in enumerate(sites) if group in ("all", x["stratum"])]
        for horizon in ("upgrade","day30","day365"):
            for rule in RULES:
                c = Counter((sites[i][rule], tags[i][horizon]) for i in indices)
                t = dict(stratum=group, horizon=horizon, rule=rule, sites=len(indices),
                         hit=c["1","1"], unchanged_selected=c["1","0"], unknown_selected=c["1",""],
                         missed=c["0","1"], unchanged_other=c["0","0"], unknown_other=c["0",""])
                assert sum(list(t.values())[4:]) == len(indices)
                performance.append(t)
                if rule == "N":
                    print(t)
    write(out / "outcomes.csv", tags)
    write(out / "baselines.csv", performance)
    prior = [r for v in (10, 11, 12) for r in rows(V17.parent / f"v{v}/forecast.csv")]
    def matches(x, collection, field):
        return "|".join(sorted({r["id"] for r in collection if x[field] == r[field]}))
    identity = []
    for x in sites:
        duplicates = [r for r in sites if key(r) != key(x)]
        identity.append(dict(id=x["id"], path=x["path"], line=x["line"], N=x["N"],
                             prior_files=matches(x, prior, "oid"), prior_blocks=matches(x, prior, "signature"),
                             other_sites_same_block=matches(x, duplicates, "signature")))
    write(out / "overlap.csv", identity)


if __name__ == "__main__":
    _, out = arguments()
    score(out)
