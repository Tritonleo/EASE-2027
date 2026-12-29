"""Offline verification of the P308 trace, including the original and caller controls."""
import json
import unittest

from build16 import REFS, V16, rows, sha
from run16 import CASES, ORDER


def read_lines(name):
    return [json.loads(line) for line in (V16 / name).read_text(encoding="utf8").splitlines()]


class PromiseReplay(unittest.TestCase):
    def test_pinned_builds(self):
        src = rows(V16 / "sources.csv")
        self.assertEqual(len(src), 24)
        builds = {r["arm"]: r for r in rows(V16 / "build.csv")}
        self.assertEqual(set(builds), set("ASUH"))
        for r in src:
            self.assertEqual(REFS[r["snapshot"]], r["commit"])
            if r["path"] == "src/EzloHub.ts":
                self.assertEqual(builds[r["snapshot"]]["source_sha256"], r["sha256"])
        self.assertEqual({r["typescript"] for arm, r in builds.items() if arm != "H"}, {"4.4.2"})
        self.assertEqual(builds["H"]["typescript"], "4.3.5")
        for arm in ORDER:
            self.assertEqual((builds[arm]["tsc_exit"], builds[arm]["diagnostics"]), ("0", "[]"))
        self.assertIn("TS2322", builds["U"]["diagnostics"])
        self.assertEqual(builds["S"]["js"], builds["U"]["js"])
        self.assertNotEqual(builds["A"]["hub_js"], builds["S"]["hub_js"])
        self.assertEqual(len({r["declarations"] for r in builds.values()}), 1)
        self.assertEqual(len({builds[a]["caller_js"] for a in ORDER}), 1)
        self.assertTrue(builds["S"]["caller_js"])
        env, = read_lines("environment.json")
        self.assertFalse(any(env["permissions"].values()))
        self.assertEqual(env["caller_source_sha256"], sha((V16 / "caller.ts").read_bytes()))
        packages = rows(V16 / "packages.csv")
        self.assertEqual(len({p["path"] for p in packages}), 53)
        self.assertTrue(all(p["url"].startswith("https://registry.npmjs.org/") for p in packages))

    def test_reversed_repeats(self):
        self.assertEqual(read_lines("inputs.jsonl"), CASES)
        logs = read_lines("observations.jsonl")
        self.assertEqual(len(logs), 24)
        for spec in CASES:
            traces = {}
            for rep in (1, 2):
                subset = [x for x in logs if x["repeat"] == rep and x["case"] == spec["case"]]
                self.assertEqual([r["arm"] for r in subset], ORDER if rep == 1 else ORDER[::-1])
                for i, r in enumerate(subset, 1):
                    self.assertEqual((r["order"], r["exit"], r["stderr"]), (i, 0, ""))
                    value = json.loads(r["stdout"].splitlines()[-1].removeprefix("RESULT "))
                    self.assertEqual(value, {k: r[k] for k in ("branch", "payload", "message")})
                    self.assertEqual(r["stdout"], traces.setdefault(r["arm"], r["stdout"]))
                    self.assertNotIn("ERR_ACCESS_DENIED", r["stdout"])
                    self.assertNotIn("Users\\", r["stdout"])

    def test_callback_outcomes(self):
        logs = read_lines("observations.jsonl")
        pairs = rows(V16 / "pairs.csv")
        self.assertEqual([r["case"] for r in pairs], [x["case"] for x in CASES])
        for pair in pairs:
            control = pair["case"] == "valid-record"
            self.assertEqual(pair["callback_diff"], "0" if control else "1")
            self.assertEqual(pair["same_message"], "1")
            self.assertEqual(pair["call"], "resolver" if control else "createHub")
            for x in (t for t in logs if t["case"] == pair["case"]):
                arm = x["arm"]
                self.assertEqual(pair[arm], x["branch"])
                self.assertEqual(pair[arm + "_payload"], x["payload"])
                self.assertEqual(pair["message"], x["message"])
                if control:
                    self.assertEqual((x["branch"], x["payload"]), ("resolver-demo-hub", "record"))
                else:
                    self.assertEqual(x["branch"], "rejected" if arm == "A" else "fulfilled")
                    self.assertEqual(x["payload"], "Error")
                    reason = {"no-entry": "no demo-hub hub entry", "no-file": "ENOENT", "invalid-json": "SyntaxError"}
                    self.assertIn(reason[x["case"]], x["message"])


if __name__ == "__main__":
    unittest.main()
