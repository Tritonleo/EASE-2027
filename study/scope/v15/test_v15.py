"""Offline assertions over published inputs, logs and source/compile identities."""
import json
import unittest
from collections import Counter
from build15 import PROJECTS, V12, V15, rows
from run15 import compare, endpoints


def records(name):
    return [json.loads(line) for line in (V15 / name).read_text(encoding="utf8").splitlines()]


INPUTS = records("inputs.jsonl")
LOGS = records("observations.jsonl")
PAIRS = rows(V15 / "pairs.csv")


class Evidence(unittest.TestCase):
    def test_sources(self):
        sources = rows(V15 / "sources.csv")
        builds = rows(V15 / "build.csv")
        self.assertEqual(len(builds), 6)
        for k, (_, sha) in PROJECTS.items():
            refs = [x for x in sources if x["id"] == k and x["snapshot"] == "current"]
            self.assertEqual({r["commit"] for r in refs}, {sha})
            b = {r["arm"]: r for r in builds if r["id"] == k}
            for arm, label in (("A", "actual"), ("S", "selected"), ("U", "undo")):
                prev, = [r for r in rows(V12 / "replay-groups.csv") if r["id"] == k and r["arm"] == label]
                self.assertEqual(b[arm]["v12_js"], prev["javascript"])
                self.assertEqual(len(json.loads(b[arm]["diagnostics"])), int(prev["messages"]))
            for arm in "AS":
                self.assertEqual((b[arm]["tsc_exit"], b[arm]["diagnostics"]), ("0", "[]"))
            self.assertIn("TS2571", b["U"]["diagnostics"])
            self.assertEqual(b["S"]["main_js"], b["U"]["main_js"])
            self.assertNotEqual(b["A"]["main_js"], b["S"]["main_js"])
            for arm, snapshot in (("A", "current"), ("U", "parent")):
                src, = [r for r in sources if r["id"] == k and r["snapshot"] == snapshot and r["path"] == "src/main.ts"]
                self.assertEqual(b[arm]["source_sha256"], src["sha256"])

    def test_pairs_from_raw_bytes(self):
        self.assertEqual((len(INPUTS), len(PAIRS), len(LOGS)), (24, 24, 152))
        self.assertEqual(len({(r["id"], r["case"]) for r in INPUTS}), 24)
        for spec, row in zip(INPUTS, PAIRS):
            runs = {}
            order = "AS" if spec["probe"] else "ASBP"
            for rep in (1, 2):
                raw = [x for x in LOGS if x["id"] == spec["id"] and x["case"] == spec["case"] and x["repeat"] == rep]
                self.assertEqual("".join(x["arm"] for x in raw), order if rep == 1 else order[::-1])
                self.assertEqual([r["order"] for r in raw], list(range(1, len(order) + 1)))
                for r in raw:
                    result = {k: r[k] for k in ("exit", "stdout", "stderr")}
                    self.assertEqual(result, runs.setdefault(r["arm"], result))
            self.assertEqual(row, {k: str(v) for k, v in compare(spec, runs).items()})
            if not spec["probe"]:
                self.assertEqual(runs["A"], runs["B"])
                self.assertEqual(runs["S"], runs["P"])
                if spec["group"] == "catch":
                    self.assertEqual(runs["A"]["stdout"].replace("::error::" + row["prefix_only"] + ": ", "::error::"),
                                     runs["S"]["stdout"])
                else:
                    self.assertEqual(runs["A"], runs["S"])

    def test_primary_endpoints(self):
        rows_ = [r for r in PAIRS if r["group"] != "injected"]
        self.assertEqual(Counter(r["group"] for r in rows_), {"workflow": 2, "success": 2, "bypass": 3, "catch": 7})
        self.assertTrue(all(r["exit_diff"] == r["output_diff"] == r["stderr_diff"] == "0" for r in rows_))
        self.assertEqual(Counter(r["prefix_only"] for r in rows_ if r["error_diff"] == "1"),
                         {"Error": 4, "TypeError": 1, "SyntaxError": 2})
        outputs = {x["case"]: endpoints(x)[1] for x in LOGS if x["exit"] == 0}
        self.assertEqual(outputs, {"workflow-keys": ["::set-output name=keys::preffix-dev-var1,preffix-dev-var2"],
                                   "workflow-patch": ["::set-output name=version::1.2.4"],
                                   "map": ["::set-output name=shown::synthetic"],
                                   "suffix": ["::set-output name=version::2.2.3-rc1"]})

    def test_probes_isolated(self):
        probes = [r for r in PAIRS if r["group"] == "injected"]
        self.assertEqual(len(probes), 10)
        for r in probes:
            self.assertEqual((r["A_eq_bundle"], r["S_eq_parent"]), ("", ""))
            self.assertEqual(r["stderr_diff"], str(int(r["case"] == "throw-null")))
            if r["case"] == "throw-string":
                self.assertEqual((json.loads(r["A_errors"]), json.loads(r["S_errors"])), (["probe"], [""]))
        self.assertTrue(all(not x["stderr"] or (x["case"] == "throw-null" and x["arm"] == "S")
                            for x in LOGS))


if __name__ == "__main__":
    unittest.main()
