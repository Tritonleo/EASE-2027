"""Post-hoc synthesis of V10–13 and a separate V14 inventory. No client repositories are read."""
import argparse
import csv
import io
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "study" / "scope"


def read(batch, name):
    with (ROOT / batch / (name + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def key(row):
    return tuple(row[k] for k in ("id", "path", "order", "line"))


def indexed(rows):
    result = {key(r): r for r in rows}
    assert len(result) == len(rows)
    return result


def sites():
    anchors = indexed(read("v13", "anchors"))
    known_changes = set()
    seen = set()
    for batch in ("v10", "v11", "v12"):
        window = {r["id"] for r in read(batch, "windows")}
        assert not seen & window
        seen.update(window)
        history = {r["id"]: r["repo"] for r in read(batch, "history") if r["id"] in window}
        assert history.keys() == window
        labels = indexed(read(batch, "labels"))
        if batch == "v10":
            d = indexed(read(batch, "restored"))
        else:
            d = indexed([r for r in read(batch, "details") if r["arm"] == "D"])
        assert labels.keys() == d.keys()
        for k, label in labels.items():
            r = d[k]
            direct = label["restored" if batch == "v10" else "D"]
            strict = r["strict_codes" if batch == "v10" else "strict"]
            before = Counter(filter(None, strict.split("|")))
            off = Counter(filter(None, r["global_codes"].split("|")))
            assert int(direct) == int(before != off) == int(r.get("selected", direct))
            anchor = anchors.get(k)
            assert (anchor is not None) == (label["day30"] == "1")
            if anchor:
                known_changes.add(k)
                assert anchor["batch"] == batch and anchor["sha"] == label["sha"]
                if batch != "v10":
                    assert int(label["first_any"]) == int(anchor["binding"] == "any")
            repo = history[label["id"]]
            yield dict(batch=batch, project=label["id"], repo=repo, path=label["path"], order=label["order"],
                       line=label["line"], signature=label["signature"],
                       upgrade=label["upgrade"], day30=label["day30"],
                       binding=anchor["binding"] if anchor else "", sha=label["sha"],
                       all_sites=1, read=int(label["read"]), variable=int(label.get("direct", label.get("target"))),
                       local=int(label.get("S", label.get("R"))), strict_diagnostic=int(bool(before)),
                       four_codes=int(bool(before.keys() & {"2322", "2345", "2571", "18046"})),
                       count_change=int(before.total() != off.total()), delta=int(direct))
    assert known_changes == anchors.keys() and len(seen) == 50


def groups(items, key_fn):
    result = defaultdict(list)
    for row in items:
        result[key_fn(row)].append(row)
    return result


def ratio(a, b):
    return f"{a / b:.4f}" if b else ""


def summary(sample, items, rule="delta", end="day30", unknown="omit"):
    rows = [x for x in items if x[end] != ""]
    missing = [x for x in items if x[end] == ""]
    if unknown != "omit":
        assert unknown in ("agree", "opposite")
        rows += [dict(x, **{end: str(x[rule] if unknown == "agree" else 1 - x[rule])}) for x in missing]
    hit = [x for x in rows if x[rule] and x[end] == "1"]
    chosen = sum(x[rule] for x in rows)
    changed = sum(x[end] == "1" for x in rows)
    return dict(sample=sample, endpoint=end, rule=rule, missing=unknown, sites=len(items),
                evaluated=len(rows), unknown_n=len(missing), missing_chosen=sum(x[rule] for x in missing),
                chosen=chosen, changed=changed, tp=len(hit), fp=chosen-len(hit), fn=changed-len(hit),
                precision=ratio(len(hit), chosen), recall=ratio(len(hit), changed),
                hit_projects=len({x["project"] for x in hit}),
                hit_first_any=sum(x["binding"] == "any" for x in hit) if end == "day30" and unknown == "omit" else "")


def evidence(items):
    by_batch = groups(items, lambda x: x["batch"])
    for sample, rows in [*by_batch.items(), ("all", items)]:
        for rule in ("all_sites", "read", "variable", "local", "strict_diagnostic", "four_codes", "count_change", "delta"):
            yield summary(sample, rows, rule)
        yield summary(sample, rows, end="upgrade")
        common = [x for x in rows if x["day30"] != "" and x["upgrade"] != ""]
        for end in ("upgrade", "day30"):
            yield summary(sample + "_paired", common, end=end)
    for name, subset in [
        ("drop_P355_P728", [x for x in items if x["project"] not in ("P355", "P728")]),
        ("drop_P355", [x for x in items if x["project"] != "P355"]),
        ("drop_P728", [x for x in items if x["project"] != "P728"]),
        ("non_ioBroker", [x for x in items if not x["repo"].split("/")[1].lower().startswith("iobroker.")]),
        ("v11_v12", by_batch["v11"] + by_batch["v12"]),
    ]:
        yield summary(name, subset)
    for scenario in ("opposite", "agree"):
        yield summary("all", items, unknown=scenario)


def weights(items):
    """Condition on a positive and a known edit. No averaging of undefined rates."""
    for sample, rows in [*groups(items, lambda x: x["batch"]).items(), ("all", items),
                         ("drop_P355_P728", [x for x in items if x["project"] not in ("P355","P728")])]:
        hits = [x for x in rows if x["delta"] and x["day30"] == "1"]
        for unit, index in [("site", None), ("project_signature", lambda x: (x["project"], x["signature"])),
                            ("project_commit", lambda x: (x["project"], x["sha"])),
                            ("project", lambda x: x["project"]), ("owner", lambda x: x["repo"].split("/")[0].lower())]:
            units = list(groups(hits, index).values()) if index else [[x] for x in hits]
            fractions = [mean(x["binding"] == "any" for x in subset) for subset in units]
            yield dict(sample=sample, unit=unit, units=len(units), hits=len(hits),
                       no_any=fractions.count(0), mixed=sum(0 < x < 1 for x in fractions),
                       all_any=fractions.count(1), mean_any=f"{mean(fractions):.4f}")


def omissions(items):
    """All single and paired exclusions of projects contributing at least one hit."""
    hits = [x for x in items if x["delta"] and x["day30"] == "1"]
    contributors = sorted({x["project"] for x in hits})
    for size in (1, 2):
        for excluded in combinations(contributors, size):
            kept = [x for x in hits if x["project"] not in excluded]
            count = sum(x["binding"] == "any" for x in kept)
            yield dict(n_excluded=size, dropped="|".join(excluded), hits=len(kept),
                       hit_first_any=count, fraction=ratio(count, len(kept)))


def inventory():
    """Only old anchors and previously published parent eligibility. No follow-up outcomes."""
    old = defaultdict(list)
    for b in ("v10", "v11", "v12"):
        chosen = {r["id"] for r in read(b, "windows")}
        for r in read(b, "history"):
            if r["id"] in chosen:
                old[r["repo"].split("/")[0].lower()].append(r["id"])
    base = {r["id"]:r for r in read("v14/late","baseline")}
    for r in read("v14/late","identity"):
        if r["state"] != "no_cast":
            continue
        x = base[r["id"]]
        yield dict(project=r["id"], repo=x["repo"], old_anchor_bare=x["bare"],
                   prior_same_owner="|".join(old[x["repo"].split("/")[0].lower()]))


def render(rows):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def main(check):
    items = list(sites())
    assert len(items) == 291 and sum(x["day30"] == "1" for x in items) == 101
    projects = groups(items, lambda x: x["project"])
    assert len(projects) == 49
    tables = {"comparisons": list(evidence(items)), "weights": list(weights(items)),
              "omissions": list(omissions(items)), "sites": items, "inventory": list(inventory()),
              "projects": [summary(k, v) for k, v in sorted(projects.items())]}
    for batch, old_rule in (("v10", "restored"), ("v11", "D"), ("v12", "D")):
        stored = [x for x in read(batch, "results") if x["group"] == "sites" and x["rule"] == old_rule]
        for end in ("upgrade", "day30"):
            ref, = [r for r in stored if r["target"] == end]
            row, = [x for x in tables["comparisons"] if x["sample"] == batch
                    and x["rule"] == "delta" and x["endpoint"] == end]
            assert all(int(ref[k]) == row[k] for k in ("tp", "fp", "fn"))
            assert int(ref["unknown"]) == row["unknown_n"]
    for name, data in tables.items():
        path = HERE / (name + ".csv")
        text = render(data)
        if check:
            if path.read_text(encoding="utf8") != text:
                raise ValueError(f"Changed table: {name}")
        else:
            path.write_text(text, encoding="utf8", newline="")
        print(name, len(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
