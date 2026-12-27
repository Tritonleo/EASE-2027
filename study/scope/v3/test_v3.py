"""Offline validation of archived tables, using only the Python 3.12 standard library."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ast
from collections import Counter
import json
import tempfile
import unittest
from distfiles import HERE,rows,write_csv,digest
from inputs import chains
from choose import select
from score import score
from counterfactual import compute
from review import mapping

class Checks(unittest.TestCase):
    def table(self,name,items):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/name
            write_csv(path,items)
            self.assertEqual(path.read_bytes(),(HERE/name).read_bytes(),name)
    def test_queues(self):
        f=rows(HERE/'frame.csv')
        self.assertEqual(len(f),200)
        self.assertEqual(len(set(r['number'] for r in f)),189)
        ids=set()
        for group in ['natural','targeted']:
            group_rows=[r for r in f if r['group']==group]
            self.assertEqual([x['rank_sha256'] for x in group_rows],
                 sorted(digest(f"v3A|{group}|astral-sh/ruff|{x['number']}".encode()) for x in group_rows))
            first=[x for x in group_rows if x['selection']!='overlap'][:20]
            self.assertTrue(all(x['updated']<'2024-07-01' and x['id'] for x in first))
            ids.update(x['id'] for x in first)
        self.assertEqual(len(ids),40)
        coded=rows(HERE/'coding.csv')
        self.assertEqual(len(coded),40)
        self.assertEqual(ids,{x['id'] for x in coded})
        self.assertEqual([x['id'] for x in coded if x['class']=='possible'],['R10'])
        a,b=[[x['id'] for x in mapping(slot).values()] for slot in 'AB']
        self.assertNotEqual(a,b)
        self.assertEqual(set(a),ids)
        self.assertEqual(set(b),ids)

    def test_start(self):
        labels=rows(HERE/'origin.csv')
        self.assertEqual(len(labels),19)
        self.assertEqual({r['undo'] for r in labels},{'1'})
        d=json.loads((HERE/'origin.json').read_bytes())
        for key,obs in d.items():
            self.assertEqual(obs['official'],obs['withdrawn'])
            if key.startswith('R10'): self.assertEqual(obs['project'],obs['gap_only'])
        self.assertEqual(sum(r['P_H_equal']=='0' for r in labels),2)
        self.assertEqual(sum(r['P_G_equal']=='0' for r in labels),3)

    def test_control(self):
        t=compute(HERE)
        self.table('counterfactual.csv',t)
        self.assertEqual(len(t),84)
        for x in t:
            self.assertEqual(x['B3']=='reject',x['policy']=='P' and x['intervened']==1)
            self.assertEqual(x['fits_P']!=x['fits_G'],bool(x['intervened']))

    def test_fields(self):
        for expr,b in [('obj.x().y()',0),('(obj\n .x()\n .y())',1),('obj.x(\n 10\n).y()',0)]:
            self.assertEqual(chains(ast.parse(expr)),[(('x','y'),b)])
        self.assertEqual(chains(ast.parse('a.b()')),[])

    def test_budget(self):
        picked=select(rows(HERE/'pool.csv'),rows(HERE/'black.csv'),rows(HERE/'edits.csv'))
        self.table('picks.csv',picked)
        self.assertEqual(len(picked),144)
        results,hits=score(HERE)
        self.table('scores.csv',results)
        self.table('changes.csv',hits)
        self.assertEqual(len(hits),47)
        self.assertEqual(len({x['key'] for x in hits}),47)
        self.assertTrue(all(r['target']==0 and r['complete']==r['n'] for r in results))
        self.assertTrue(all(r['shared_SC']==6 for r in results if r['view']=='chain'))
        self.assertEqual([sum(r['raw'] for r in results if r['arm']==a and r['view']=='all')
                          for a in ('D','S','C')],[0,1,3])

    def test_reorder(self):
        for name,bett in [('sensitivity.csv',512),('input-only-sensitivity.csv',509)]:
            table=rows(HERE/name)
            self.assertEqual(len(table),1024)
            plain=[x for x in table if x['view']=='all']
            self.assertEqual(sum(int(x['C_raw'])>int(x['S_raw']) for x in plain),bett)
            self.assertTrue(all(int(x['C_raw'])>=int(x['S_raw']) for x in plain))
            self.assertTrue(all(x['shared']=='24' and x['C_raw']==x['S_raw']=='0'
                                for x in table if x['view']=='chain'))

if __name__=='__main__': unittest.main(verbosity=2)
