"""Offline checks of the frozen denominators, manual mapping and every runtime observation."""
from collections import Counter
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from forecast17 import V17, cohort, rows, RULES
from score17 import score
from build17 import TARGETS, sha


def lines(group, name="observations.jsonl"):
    return [json.loads(x) for x in (V17 / group / name).read_text(encoding="utf8").splitlines()]


class Frozen(unittest.TestCase):
    def test_positions(self):
        sites = rows(V17 / "sites.csv")
        self.assertEqual(Counter(x["stratum"] for x in cohort()), {"new":14, "overlap":2})
        self.assertEqual(Counter(x["stratum"] for x in sites), {"new":66, "overlap":4})
        self.assertEqual(len({(x["id"], x["path"], x["order"]) for x in sites}), 70)
        self.assertEqual(len({x["signature"] for x in sites}), 54)
        self.assertEqual({x["id"] for x in sites if x["N"] == "1"},
                         {"P1026", "P1041", "P1108", "P1110", "P1113", "P1159", "P1171"})
        self.assertEqual(sum(int(x["direct_return"]) for x in sites), 0)
        for x in sites:
            self.assertEqual({x[r] for r in ("target", "R", "D", "N", "four_codes", "count_change")}, {x["N"]})
        dup = rows(V17 / "overlap.csv")
        self.assertEqual(sum(bool(r["prior_blocks"]) for r in dup), 3)
        self.assertFalse(any(r["prior_files"] or (r["prior_blocks"] and r["N"] == "1") for r in dup))

    def test_followup(self):
        windows = rows(V17 / "windows.csv")
        self.assertEqual((len(windows), sum(int(r["full30"]) for r in windows),
                          sum(int(r["full"]) for r in windows)), (16, 14, 12))
        self.assertTrue(all(r["parse_errors"] == "0" for r in windows))
        edits = rows(V17 / "edits.csv")
        events = rows(V17 / "emit.csv")
        self.assertEqual(len(events), len(edits))
        self.assertEqual(Counter(x["state"] for x in events), {"same_js":3, "changed_js":10, "unmatched":9})
        for x, y in zip(events, edits):
            for col in ("id", "sha", "step", "path", "line"):
                self.assertEqual(x[col], y[col])
            if x["A"]:
                self.assertEqual(x["A"] == x["S"], x["state"] == "same_js")

    def test_recompute_scores(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            for name in ("sites.csv", "windows.csv", "edits.csv"):
                (out / name).write_bytes((V17 / name).read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):
                score(out)
            for name in ("outcomes.csv", "baselines.csv", "overlap.csv"):
                self.assertEqual((out / name).read_bytes(), (V17 / name).read_bytes())
        records = rows(V17 / "baselines.csv")
        self.assertEqual(len(records), 9*len(RULES))
        a, = [x for x in records if x["rule"]=="N" and x["horizon"]=="day30" and x["stratum"]=="new"]
        self.assertEqual([a[k] for k in ("hit","unchanged_selected","missed","unknown_other")], ["5","2","1","1"])
        first = {r["first_event"] for r in rows(V17 / "outcomes.csv") if r["day30"] == "1"}
        self.assertIn("12", first)
        self.assertNotIn("3", first)


class Runtime(unittest.TestCase):
    def test_whole_project(self):
        for k, (i, ref, target, version) in TARGETS.items():
            event = rows(V17 / "edits.csv")[i-1]
            self.assertEqual((event["id"], event["sha"], event["new_path"]), (k, ref, target))
            src, = [x for x in rows(V17 / k / "sources.csv") if x["path"] == target and x["commit"] == ref]
            b = {x["arm"]: x for x in rows(V17 / k / "build.csv")}
            self.assertEqual((src["blob"],src["sha256"]), (event["new_oid"], b["A"]["source"]))
            for a in "AS":
                self.assertEqual((b[a]["ts"], b[a]["exit"], b[a]["diagnostics"]), (version, "0", "[]"))
            self.assertEqual(b["S"]["js"], b["U"]["js"])
            self.assertNotEqual(b["S"]["target_js"], b["A"]["target_js"])
            self.assertEqual(len({r["declarations"] for r in b.values()}), 1)
            self.assertEqual(b["A"]["declaration_count"], "5" if k == "P1159" else "121")
            if k == "P1159":
                self.assertIn("TS2571", b["U"]["diagnostics"])
                self.assertEqual(b["H"]["exit"], "0")
            else:
                self.assertEqual(b["U"]["exit"], "0")
            caller = V17 / ("reader17.cjs" if k == "P1159" else "request17.cjs")
            meta, = lines(k, "environment.json")
            self.assertEqual(meta["caller"], sha(caller.read_bytes()))

    def test_order_and_pairs(self):
        for k, order, size in (("P1159", "ASH", 48), ("P1026", "AS", 8), ("runner", "ASH", 12)):
            raw = lines(k)
            self.assertEqual(len(raw), size)
            keys = {(r.get("mode"), r["case"]) for r in raw}
            self.assertEqual(len(keys)*2*len(order), size)
            for mode, name in keys:
                trace = {}
                for rep in (1, 2):
                    items = [r for r in raw if (r.get("mode"),r["case"],r["repeat"]) == (mode,name,rep)]
                    self.assertEqual("".join(r["arm"] for r in items), order if rep == 1 else order[::-1])
                    for i, x in enumerate(items,1):
                        self.assertEqual((x["exit"], x["order"]), (0, i))
                        self.assertEqual(json.loads(x["stdout"].removeprefix("RESULT ")), x["observation"])
                        self.assertEqual(x["observation"], trace.setdefault(x["arm"], x["observation"]))
                if k == "runner":
                    continue
                pair, = [x for x in rows(V17 / k / "pairs.csv") if (x["mode"], x["case"]) == (mode,name)]
                for a in order:
                    self.assertEqual(pair[a], trace[a]["result"]["branch"])
                self.assertEqual(pair["branch_diff"], str(int(pair["A"] != pair["S"])))

    def test_file_cases(self):
        for r in lines("P1159") + lines("runner"):
            obs = r["observation"]
            same = r.get("mode") == "normal"
            self.assertEqual((obs["probe"]["code"], obs["probe"]["local"]), ("ENOENT", same))
            if r["case"] == "missing":
                if not same and r["arm"] == "A":
                    self.assertEqual((obs["result"]["branch"], obs["result"]["code"], obs["content"]),
                                     ("threw", "ENOENT", None))
                else:
                    self.assertEqual((obs["result"], obs["content"]), ({"branch":"returned","value":{}}, "{}"))
            elif r["case"] == "valid":
                self.assertEqual(obs["result"], {"branch":"returned","value":{"someData":"hey!"}})
            else:
                self.assertEqual(obs["result"]["branch"], "threw")

    def test_timeout_cases(self):
        for r in lines("P1026"):
            x = r["observation"]
            self.assertEqual(x["requests"], 1)
            self.assertEqual(x["waitedForTimeout"], r["case"] == "timeout")
            if r["case"] == "success":
                self.assertEqual((x["result"]["branch"], x["result"]["value"]["result"], x["callbacks"]),
                                 ("fulfilled", 200, []))
            elif r["arm"] == "A":
                value = {"result":408, "type":"FAILED"}
                self.assertEqual(x["result"], {"branch":"fulfilled", "value":value})
                self.assertEqual(x["callbacks"], [{"error":value, "path":"/fixture"}])
            else:
                self.assertEqual((x["result"]["branch"],x["callbacks"]), ("rejected", []))
                self.assertIn("60000", x["result"]["message"])


if __name__ == "__main__":
    unittest.main()
