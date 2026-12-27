"""Run with python study/scope/test_design.py. No third party dependencies."""
from itertools import product
import unittest

import diagnose as d


class DecisionTests(unittest.TestCase):
    def test_equalities_are_not_independent_votes(self):
        # Four symbols suffice to cover every equality partition of four values.
        for o,p,u,c in product('abcd', repeat=4):
            demands = {v for v in (p,u) if v != o} or {o}
            alarm = int(demands != {c})
            row = d.conditions(o,p,u,c)
            for k in ('scf_alarm','tom_alarm','sam_alarm'):
                self.assertEqual(row[k],alarm,(k,o,p,u,c))

    def test_controlled_composition(self):
        o,p,u,c=['red A','blue A','red B','blue B']
        self.assertTrue(d.conditions(o,p,u,c)['scf_alarm'])
        for field in zip(*(s.split() for s in (o,p,u,c)),strict=True):
            self.assertFalse(d.conditions(*field)['scf_alarm'])

    def test_policy_exceptions(self):
        for policy in ('narrow','wide'):
            for opt in ('False','True'):
                self.assertFalse(d.scoped('True',opt,policy))
            self.assertFalse(d.scoped('False','None',policy))
            self.assertTrue(d.scoped('None','None',policy))
        self.assertTrue(d.scoped('True','None','wide'))
        self.assertFalse(d.scoped('True','None','narrow'))

    def test_stored_intervention(self):
        data=d.read(d.FROZEN/'click.json')
        rows,summary,early=d.tables(data)
        self.assertEqual((len(early),len(rows),len(summary)),(69,69,6))
        self.assertTrue(all(a['agrees_both'] and not a['policies_differ'] for a in early))
        self.assertNotEqual(data['wide']['sha256'], data['narrow']['sha256'])
        self.assertEqual(data['wide']['legacy'], data['narrow']['legacy'])
        self.assertEqual(data['wide']['extended'], data['narrow']['extended'])
        self.assertEqual({tuple(data[k]['legacy']['failed']) for k in d.CANDIDATES},
                         {('test_show_default_precedence[None-None-False]',)})
        for r in summary:
            name=r['candidate']
            expected={'wide':'flag/True/None','narrow':'','merged':'flag/None/None'}
            self.assertEqual(r['scf_alarm'], expected[name])
            self.assertEqual(r['wide_mismatch']=='', name=='wide')
            self.assertEqual(r['narrow_mismatch']=='', name=='narrow')
        m=d.markdown()
        self.assertEqual(len(m),24)
        for r in m:
            self.assertEqual(r['expected_match'],1)
            expected=r['granularity']=='html' and (r['task']=='M1' or r['case']=='combined')
            self.assertEqual(r['scf_alarm'],int(expected))


if __name__=='__main__':
    unittest.main()
