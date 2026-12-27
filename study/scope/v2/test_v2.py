"""Offline checks. Standard library only. Execute with Python 3.12, without -O."""
from collections import Counter,defaultdict
from itertools import product
import json
import sys
import unittest
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import tally,compare,merge,combine
from assets import HERE,rows,write_csv,digest
from repair import encode,decode
from cases import CASES
from coverage_x1 import build as probabilities,detect

class Study(unittest.TestCase):
    def test_sampling(self):
        self.assertEqual(detect(6,0,5),0)
        self.assertEqual(detect(6,2,5),1)
        self.assertAlmostEqual(detect(6,2,1),1/3)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'sampling.csv'
            write_csv(f,probabilities(HERE/'x1'))
            self.assertEqual(f.read_bytes(),(HERE/'x1'/f.name).read_bytes())

    def test_merge(self):
        for o,p,u,c in product('opuc',repeat=4):
            demands={v for v in (p,u) if v!=o} or {o}
            expected='review' if len(demands)>1 else ('pass' if c in demands else 'reject')
            self.assertEqual(expected,merge(o,p,u,c))
        self.assertEqual(combine(['reject','review','pass']),'reject')

    def test_split_needs_all_history(self):
        x=next(v for v in CASES['S1'] if v['name']=='table')
        o=dict(raw=[],fields={'reports':[]})
        u=dict(raw=[1],fields={'reports':['1:1']})
        self.assertEqual(compare(x,o,o,u,u,False)['split'],'')
        self.assertEqual(compare(x,o,o,u,u,True)['split'],'reports')
        self.assertEqual(compare(x,o,o,u,u,True)['B4'],'review')
        self.assertEqual(compare(x,o,o,u,u,False)['B4'],'reject')
        y=CASES['I3'][0]
        a=dict(raw='a',fields=dict(plain_groups=1,groups=1))
        b=dict(raw='b',fields=dict(plain_groups=1,groups=2))
        self.assertEqual(compare(y,a,a,b,b,True)['split'],'')

    def test_frame(self):
        self.assertEqual(sum(int(r['matches']) for r in rows(HERE/'counts.csv')),4447)
        self.assertEqual(len(rows(HERE/'issues.csv')),400)
        d=rows(HERE/'decisions.csv')
        self.assertEqual(len(d),120)
        assessed=[r for r in d if r['decision']!='reserve']
        self.assertEqual(len(assessed),47)
        self.assertEqual({r['decision'] for r in assessed if r['decision']!='exclude'},set(CASES))
        self.assertEqual(sum(len(xs) for xs in CASES.values()),55)
        self.assertEqual(len(rows(HERE/'lineage.csv')),21)
        self.assertEqual(Counter(r['status'] for r in rows(HERE/'lineage.csv')),
                         dict(baseline=4,ahead=16,diverged=1))
        self.assertEqual(Counter(s.split('=')[-1] for r in rows(HERE/'lineage.csv')
                                 for s in r['modules'].split('|')),{'equal':40})
        q=rows(HERE/'test-queue.csv')
        seen=defaultdict(list)
        for r in q:
            seen[r['task'],r['version']].append(r['rank_sha256'])
            self.assertEqual(digest('|'.join(r[k] for k in ('project','version','path','name')).encode()),
                             r['rank_sha256'])
            self.assertEqual(r['sampled']=='1',int(r['rank'])<=5)
        for group in seen.values(): self.assertEqual(sorted(group),group)
        picked=[r for r in q if r['sampled']=='1']
        self.assertEqual((len(q),len(picked),len({r['rank_sha256'] for r in picked})),(388,92,74))

    def test_rebuild(self):
        tables=tally()
        with tempfile.TemporaryDirectory() as tmp:
            for name,data in tables.items():
                dest=Path(tmp)/name
                write_csv(dest,data)
                self.assertEqual(dest.read_bytes(),(HERE/name).read_bytes())
        self.assertEqual(Counter(r['group'] for r in tables['steps.csv']),{'main':27,'cross_branch':12})
        self.assertEqual(Counter(r['group'] for r in tables['comparisons.csv']),{'main':142,'cross_branch':76})
        self.assertEqual(Counter(r['explanation'] for r in tables['tasks.csv']),
                         dict(single=4,separated_at_start=5,compatible_nested=1))
        for r in tables['steps.csv']:
            self.assertEqual((r['raw_changes'],r['field_changes'],r['splits']),(0,0,0))
            for key in ['B1','B2','B3','B4','held','withdraw','keep_previous']:
                self.assertEqual(r[key],'pass')
            self.assertEqual(r['follow_new'],'reject')
        self.assertTrue(all(r['check_goal']=='pass' for r in tables['comparisons.csv']))

    def test_codec(self):
        sample=[[2,10,'error',None,'invalid: "abc"\t<> & \n'],
                [3,1,'warning','None','特殊字符'],[3,2,'warning','comments','--']]
        for item in ([],sample):
            self.assertEqual(decode(encode(item)),item)
        with self.assertRaises(ValueError):
            decode(encode(sample).replace('yamllint.None','other'))

    def test_x1(self):
        base=HERE/'x1'
        ids={r['sha256'] for r in rows(base/'corpus.csv') if r['status']=='include'}
        self.assertEqual(len(ids),596)
        x=rows(base/'observations.csv')
        self.assertEqual(len(x),596*5)
        self.assertEqual(Counter(r['B3'] for r in x),{'na':596+13*4,'pass':583*4})
        self.assertEqual(sum(r['B2']=='review' for r in x),3)
        start={r['sha256'] for r in x if r['state']=='baseline' and r['faithful']=='0'}
        self.assertEqual(len(start),13)
        for r in x:
            self.assertEqual(r['sha256'] in start,r['faithful']=='0')
        self.assertEqual(len(rows(base/'losses.csv')),65)
        patches=rows(base/'patched-hashes.csv')
        self.assertEqual(len(patches),65)
        self.assertEqual({r['sha256'] for r in patches},start)
        for r in rows(base/'repair.csv'):
            self.assertEqual((r['faithful'],r['unchanged'],r['fixed']),('596','583','13'))
        fine=rows(base/'fine-extra.csv')
        self.assertEqual(len(fine),596*6)
        obs=defaultdict(dict)
        for r in x+fine:
            self.assertEqual(r['withdrawn_equal'],'1')
            obs[r['version']][r['sha256']]=r['official']
        old=None
        for row in rows(base/'fine-summary.csv'):
            new=obs[row['version']]
            self.assertEqual(set(new),ids)
            if old:
                changes={k for k in ids if new[k]!=old[k]}
                self.assertEqual(len(changes),int(row['changes']))
                self.assertEqual(changes,{t['sha256'] for t in rows(base/'fine-changes.csv')
                                         if t['version']==row['version']})
            old=new

if __name__=='__main__':
    unittest.main(verbosity=2)
