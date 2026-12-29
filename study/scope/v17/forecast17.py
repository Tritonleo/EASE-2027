"""Only the direct parent is inspected here. Follow-up runs in a separate stage."""
from pathlib import Path
from collections import Counter
import argparse
import sys

V17 = Path(__file__).resolve().parent
sys.path.insert(0, str(V17.parent / "v12"))
from cohort12 import rows, write, projects, fp, tree, bare, checked
from predict11 import forecast11, old_input, keyed
from node11 import node11
from context12 import inspect_config, quality

LATE = V17.parent / "v14/late"
LIST = V17.parents[2] / "paper/topics/inventory.csv"
RULES = ("all_sites", "read", "target", "R", "D", "N", "strict_diagnostic", "four_codes", "count_change")


def cohort():
    inventory = {x["project"]: x for x in rows(LIST)}
    data = projects(LATE)
    assert len(data) == len(inventory) == 16
    assert [i for i, x in inventory.items() if x["prior_same_owner"]] == ["P1110", "P1176"]
    seen = set()
    for x in data:
        z = inventory[x["id"]]
        assert x["repo"] == z["repo"]
        owner = z["repo"].split("/")[0].lower()
        assert owner not in seen
        seen.add(owner)
        x.update(stratum="overlap" if z["prior_same_owner"] else "new", prior=z["prior_same_owner"])
    return data


def inspect(cache, r):
    d, m, files = old_input(cache, r)
    identity, = [x for x in rows(LATE / "identity.csv") if x["id"] == r["id"]]
    assert identity["fingerprint"] == fp(m) and identity["state"] == "no_cast"
    obj = inspect_config(cache, r["new_ts"], files)
    assert quality(obj) == "ok"
    return {(r["id"], n, str(i)): x for (n, i), x in keyed(obj).items() if x["kind"] == "bare"}


def make_sites(out, contexts):
    def key(x):
        return x["id"], x["path"], x["order"]
    env = {key(x): x for x in rows(out / "node-sites.csv")}
    project = {x["id"]: x for x in cohort()}
    data = []
    for x in rows(out / "forecast.csv"):
        k = key(x)
        z = env[k]
        site = contexts[k]
        assert site["signature"] == x["signature"] and site["line"] == int(x["line"])
        a = Counter(filter(None, z["strict"].split("|")))
        b = Counter(filter(None, z["global_codes"].split("|")))
        assert (a != b) == bool(int(z["after"]))
        data.append(dict(id=x["id"], stratum=project[x["id"]]["stratum"], path=x["path"], order=x["order"],
                         line=x["line"], signature=x["signature"], oid=x["oid"], usage=x["usage"],
                         direct_return=int(bool(site["returns"])), all_sites=1, read=x["read"], target=x["target"],
                         R=x["R"], D=x["D"], N=z["after"], strict_diagnostic=int(bool(a)),
                         four_codes=int(bool(a.keys() & {"2322", "2345", "2571", "18046"})),
                         count_change=int(a.total() != b.total())))
    assert len(data) == len(contexts) == len(env)
    write(out / "sites.csv", data)
    print("by stratum", Counter((r["stratum"], r["N"]) for r in data), flush=True)


def forecast(cache, out):
    out.mkdir(exist_ok=True, parents=True)
    write(out / "history.csv", cohort())
    keep = {x["id"] for x in cohort()}
    write(out / "identity.csv", [x for x in rows(LATE / "identity.csv") if x["id"] in keep])
    forecast11(cache, out)
    node11(cache, out)
    contexts = {}
    for result in checked(cohort(), lambda r: inspect(cache, r), 3):
        contexts.update(result)
    make_sites(out, contexts)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="V14 object/compiler cache")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    return args.cache.resolve(), V17 if args.record else args.cache.resolve().parent / "v17/replication"


if __name__ == "__main__":
    forecast(*arguments())
