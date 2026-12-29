"""Read-only verification, without importing any Windows desktop API."""
import json
import unittest
from run18 import summarize
from setup18 import V18, V17, ID, VERSIONS, CHECKSUM, rows, sha


def load(name):
    return [json.loads(x) for x in (V18 / name).read_text(encoding="utf8").splitlines()]


class Native(unittest.TestCase):
    def test_pins(self):
        env, = load("environment.json")
        self.assertEqual((env["sha256"],env["tools"]), (CHECKSUM, VERSIONS))
        refs = rows(V17 / ID / "sources.csv")
        row, = [r for r in refs if r["path"] == "package-lock.json" and r["commit"].startswith("14da114f")]
        self.assertEqual(env["lock"], row["sha256"])
        for p,value in env["harness"].items():
            self.assertEqual(sha((V18 / p).read_bytes()), value)

    def test_upstream_specs(self):
        runs = load("specs.jsonl")
        self.assertEqual([r["arm"] for r in runs], list("ASSA"))
        for r in runs:
            self.assertEqual(r["exit"], 0)
            self.assertEqual(r["meta"], dict(electron="13.2.3",node="14.16.0",type="browser",isolated=True))
            self.assertEqual(r["stats"], dict(suites=16,tests=37,passes=37,pending=0,failures=0))
            self.assertEqual(len(r["tests"]), 37)
            self.assertEqual(r["tests"],runs[0]["tests"])
            self.assertTrue(all(t["status"]=="passes" for t in r["tests"]))
            self.assertEqual(sum(t["title"].startswith("utils.read ") for t in r["tests"]), 3)

    def test_outcomes(self):
        data = load("native.jsonl")
        self.assertEqual(len(data),12)
        for mode in ("main","renderer"):
            subset = [x for x in data if x["mode"] == mode]
            self.assertEqual([x["arm"] for x in subset],list("ASHHSA"))
            for i,x in enumerate(subset):
                self.assertEqual((x["repeat"],x["order"]), (1+i//3,1+i%3))
                self.assertEqual(x["electron"], VERSIONS["electron"])
                self.assertEqual(x["type"], "browser" if mode=="main" else "renderer")
                self.assertEqual(x["isolated"],mode=="renderer")
                self.assertEqual(x["probe"],{"code":"ENOENT","local":True})
                self.assertEqual(x["exit"],0)
                self.assertEqual(len(x["observations"]),8)
                for r in x["observations"]:
                    result = r["result"]
                    if r["input"] in ("missing","valid"):
                        self.assertEqual((result["branch"], r["state"]), ("returned","file"))
                        value = {} if r["input"] == "missing" else {"someData":"hey!"}
                        self.assertEqual(json.loads(r["content"]), value)
                        self.assertEqual(result["value"], value if r["entry"]=="read"
                                         else {"pathMatches":True,"sample":value.get("someData")})
                    else:
                        self.assertEqual(result["branch"], "threw")
                        self.assertEqual((result["error"], result["code"], r["state"], r["content"]),
                            ("SyntaxError","","file","{") if r["input"]=="invalid" else ("Error","EISDIR","directory",None))

    def test_reconstruct_pairs(self):
        expected = rows(V18 / "pairs.csv")
        data = summarize(load("native.jsonl"))
        self.assertEqual(len(data),16)
        self.assertEqual(expected, [{k:str(v) for k,v in r.items()} for r in data])
        self.assertTrue(all(r["A_eq_S"]==r["A_eq_H"]==1 for r in data))
        self.assertEqual(len({(r["mode"],r["entry"],r["case"]) for r in expected}),16)


if __name__=="__main__":
    unittest.main()
