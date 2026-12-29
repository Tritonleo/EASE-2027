"""Audit frozen AI ratings, recoding, agreement and censoring without the source cache."""
from collections import Counter
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from seal19 import V19, load, rating, sha, LANES
from unblind19 import run, unseal, agreement, V17
from mask19 import select, token


class BlindReview(unittest.TestCase):
    def test_packets_and_keys(self):
        manifests = load(V19/"packets.csv")
        sealed = load(V19/"seal.csv")
        keys = load(V19/"key.csv")
        self.assertEqual(len(keys),82)
        self.assertEqual(sum(int(r["primary"]) for r in keys),70)
        self.assertEqual({int(r["event"]) for r in keys if r["event"]}, set(range(1,23)))
        self.assertEqual({r["id"] for r in keys},{r["id"] for r in load(V17/"sites.csv")})
        self.assertEqual(len({(r["id"],r["path"],r["line"]) for r in keys}),70)
        for i,(original,k) in enumerate(zip(select(),keys,strict=True)):
            for field in original:
                self.assertEqual(k[field],str(original[field]))
            for side in LANES:
                self.assertEqual(k[side],token("review19:"+side+":"+str(i))[:10])
        self.assertFalse({x["alpha"] for x in keys} & {x["beta"] for x in keys})
        self.assertNotEqual(manifests[0]["packet"],manifests[1]["packet"])
        for m,p in zip(manifests,sealed,strict=True):
            self.assertEqual(m["rubric"],sha(V19/"rubric.md"))
            self.assertEqual((m["lane"],m["packet"],m["count"]),(p["lane"],p["packet"],"82"))
            path=V19/(p["lane"]+".csv")
            self.assertEqual(p["ratings"],sha(path))
            self.assertEqual([r["id"] for r in rating(path)],sorted(r[p["lane"]] for r in keys))

    def test_agreement_arithmetic(self):
        mixed = agreement([("a","a"),("a","b"),("b","a"),("b","b")])
        self.assertEqual((mixed["rate"],mixed["kappa"]),("0.500000","0.000000"))
        self.assertEqual(agreement([("a","b"),("b","a")])["kappa"],"-1.000000")
        self.assertEqual(agreement([("a","a")])["kappa"],"")
        self.assertEqual(agreement([("a","a"),("b","b")])["kappa"],"1.000000")

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            run(Path(d))
        data=unseal()
        self.assertEqual(Counter(r["consensus"] for r in data),{"yes":14,"no":64,"unknown":4})
        for name in ("change","match","kind"):
            self.assertTrue(all(r["alpha_"+name]==r["beta_"+name] for r in data))
        changes=[r["event"] for r in data if r["event"] and r["consensus"]!=r["old"]]
        self.assertEqual(changes,["15"])
        self.assertEqual(Counter(r["consensus"] for r in data if r["event"]),{"yes":14,"no":4,"unknown":4})

    def test_intermediate_control_records(self):
        reports=load(V19/"interval.csv")
        expected={r["index"] for r in load(V19/"joined.csv") if r["primary"]=="1" and not r["event"]}
        self.assertEqual({r["index"] for r in reports},expected)
        self.assertEqual(len(reports),60)
        self.assertEqual(sum(int(r["file_changes"]) for r in reports),24)
        self.assertTrue(all(r["original_occurrences"]=="1" and r["changed_multiplicity"]=="0" for r in reports))
        self.assertEqual([r["id"] for r in reports if r["full30"]=="0"],["P1103"])

    def test_censoring(self):
        primary=[r for r in unseal() if r["primary"]=="1"]
        blind=[r for r in primary if r["day30"]=="unknown"]
        self.assertEqual([(x["id"],x["consensus"],x["full30"]) for x in blind],[("P1103","no","0")])
        self.assertTrue(all(r["day30"]==r["old"] for r in primary))
        self.assertEqual(Counter(r["stratum"] for r in primary),{"new":66,"overlap":4})
        results=load(V19/"sensitivity.csv")
        for x in results:
            self.assertEqual(int(x["sites"]),sum(int(x[k]) for k in
                            ("hit","unchanged_selected","missed","unchanged_other","unknown","excluded")))
        sub={x["analysis"]:x for x in results if x["group"]=="new"}
        for kind in ("original","alpha","beta","consensus","both_clear"):
            self.assertEqual([sub[kind][k] for k in ("hit","unchanged_selected","missed","unknown")],["5","2","1","1"])
        self.assertEqual((sub["original365"]["missed"],sub["original365"]["unknown"]),("1","12"))
        self.assertEqual((sub["adjudicated365"]["missed"],sub["adjudicated365"]["unknown"]),("2","11"))


if __name__=="__main__":
    unittest.main()
