"""Follow the frozen positions without giving the matcher any prediction labels."""
from forecast17 import arguments, cohort, rows, checked, bare, write, V17
from observed10 import track, horizon, DAY
from cohort12 import dump


def follow(cache, out):
    sites = [{p: r[p] for p in ("id", "path", "order", "line", "oid")} for r in rows(out / "sites.csv")]
    assert sites == [{p: r[p] for p in ("id", "path", "order", "line", "oid")} for r in rows(V17 / "sites.csv")]
    def visit(r):
        d = bare(cache, r["id"], "window")
        seq, full = horizon(d, r, 30)
        summary, edits, settings = track(cache, r, sites, days=365)
        summary.update(full30=full, last30=seq[-1][1], followup30=len(seq) - 1)
        for x in edits:
            assert (int(x["elapsed"]) <= DAY * 30) == (int(x["step"]) < len(seq))
        return summary, edits, settings
    data = checked(cohort(), visit, 3)
    write(out / "windows.csv", [x[0] for x in data])
    dump(out, "edits", [e for x in data for e in x[1]], ["id", "step"])
    write(out / "settings.csv", [s for x in data for s in x[2]])


if __name__ == "__main__":
    follow(*arguments())
