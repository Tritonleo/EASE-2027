"""Invariants for the secondary analysis and the statements in the research agenda."""
import unittest
from collections import Counter
from compare import evidence, inventory, omissions, read, sites, summary, weights


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(sites())

    def test_known_and_unknown(self):
        r = summary("all", self.rows)
        self.assertEqual((r["sites"], r["evaluated"], r["unknown_n"], r["missing_chosen"]), (291,271,20,8))
        self.assertEqual((r["tp"], r["fp"], r["fn"], r["hit_projects"]), (89,4,12,17))
        self.assertEqual(len({x["project"] for x in self.rows}),49)

    def test_changes(self):
        self.assertEqual(Counter((x["delta"], x["binding"]) for x in self.rows if x["day30"]=="1"),
                         {(1,"any"):18, (1,"bare"):71, (0,"any"):11, (0,"bare"):1})
        groups = [x for x in weights(self.rows) if x["sample"]=="all"]
        self.assertEqual([x["units"] for x in groups], [89,56,18,17,14])
        self.assertEqual([x["mean_any"] for x in groups], ["0.2022","0.3036","0.3728","0.3906","0.3490"])

    def test_paired_windows(self):
        paired = [x for x in evidence(self.rows) if x["sample"]=="all_paired"]
        self.assertEqual([(x["chosen"], x["tp"]) for x in paired],[(93,70),(93,89)])
        delayed = [x for x in self.rows if x["upgrade"]=="0" and x["day30"]=="1" and x["delta"]]
        self.assertEqual(Counter(x["project"] for x in delayed), {"P728":16,"P308":1,"P367":1,"P528":1})

    def test_selection(self):
        self.assertTrue(all(x["count_change"]==x["delta"] for x in self.rows))
        self.assertEqual([x["project"] for x in self.rows if x["four_codes"]!=x["delta"]],["P324"])
        self.assertEqual(Counter(x["project"] for x in self.rows if x["local"]!=x["delta"]),
                         {"P354":3, "P443":1, "P693":1})

    def test_deletions(self):
        checks = list(omissions(self.rows))
        self.assertEqual(Counter(x["n_excluded"] for x in checks), {1:17,2:136})
        self.assertEqual([x["dropped"] for x in checks if x["hit_first_any"]*2>x["hits"]],["P355|P728"])
        sample = next(x for x in evidence(self.rows) if x["sample"]=="drop_P355_P728")
        self.assertEqual((sample["tp"], sample["changed"], sample["hit_first_any"]), (30,41,17))

    def test_replay(self):
        groups = [x for x in read("v12","replay-groups") if x["arm"]=="selected"]
        replay = [x for x in read("v12","replay-sites") if x["arm"]=="selected"]
        self.assertEqual(len(groups),9)
        self.assertEqual(sum(x["same_messages"]=="1" for x in groups),9)
        self.assertEqual({x["id"] for x in groups if int(x["different_js"])},{"P622","P743"})
        self.assertEqual((len(replay),sum(x["same_type"]=="0" for x in replay)), (42,30))

    def test_inventory(self):
        candidates = list(inventory())
        self.assertEqual(len(candidates), 16)
        self.assertEqual(sum(int(r["old_anchor_bare"]) for r in candidates), 68)
        self.assertEqual({r["project"]:r["prior_same_owner"] for r in candidates if r["prior_same_owner"]},
                         {"P1110":"P551","P1176":"P609"})


if __name__=="__main__":
    unittest.main()
