"""Audit frozen inputs and derived data without going online or loading Node packages."""
import itertools,unittest,tempfile
from collections import Counter
from pathlib import Path
from pool9 import ROOT,V8,selection,eligible_title,unique,rows
from events9 import match
from experiment9 import inserts
from freeze9 import decide
from factorial9 import minimal
from emit9 import summary
from selective9 import choose

def table(n):
    return rows(ROOT/(n+'.csv'))

def tally(n,key):
    return Counter(r[key] for r in table(n))

def total(items,key):
    return sum(int(r[key]) for r in items)

def loc(r):
    return r['id'],r['sha'],r['path'],r['order']

class Audit(unittest.TestCase):
    def test_sample(self):
        self.assertTrue(eligible_title('update TypeScript v4.3.2','4.3.2'))
        for t in ['typescript@4.3.21','typescript 4.3.2-beta','ts 4.3.2']:
            self.assertFalse(eligible_title(t,'4.3.2'))
        self.assertEqual(tally('queries','incomplete'),{'1':8})
        frame=table('frame')
        self.assertEqual(len(frame),total(table('queries'),'returned'))
        plain=[{k:v for k,v in r.items() if k not in ('terms','commits','id','status')} for r in frame]
        self.assertEqual([{k:str(v) for k,v in r.items()} for r in selection(plain)],frame)
        selected=table('selected')
        self.assertEqual([r for r in frame if r['id']],selected)
        ids={x['repository_id'] for x in selected}
        self.assertEqual(len(ids),60)
        self.assertTrue(ids.isdisjoint(x['repository_id'] for x in rows(V8/'frame.csv')))

    def test_old_roots(self):
        self.assertEqual(tally('screen','status')['eligible'],28)
        self.assertEqual([r['id'] for r in unique(table('screen'))],[r['id'] for r in table('baseline')])
        self.assertEqual(tally('baseline','group'),dict(read=9,unused=3,none=4))
        for r in table('baseline'):
            uses=[x for x in table('old-uses') if x['id']==r['id']]
            self.assertEqual(len(uses),int(r['bare']))
            self.assertEqual(sum(int(x['uses'])>0 for x in uses),int(r['with_reads']))

    def test_ancestry(self):
        self.assertEqual(tally('history','status'),dict(ok=14,no_crossing=1,inactive=1))
        merged=table('merges')
        self.assertEqual({x['id'] for x in merged},{'P019','P027','P079'})
        self.assertEqual({x['merge'] for x in merged},{x['base'] for x in table('recovered-history')})
        self.assertTrue(all((x['strict'],x['version'],x['status'])==('true','4.3.5','ok') for x in merged))

    def test_cluster(self):
        ids={x['representative'] for x in table('fingerprints')}
        self.assertEqual(len(ids),13)
        self.assertEqual(tally('fingerprints','representative')['P218'],5)
        self.assertEqual(len({x['fingerprint'] for x in table('fingerprints')}),13)
        for p,a,b,c in [('',10,1659,9),('recovered-',3,394,3)]:
            kept=[x for x in table(p+'history') if x['id'] in ids]
            self.assertEqual((len(kept),total(kept,'steps'),total(kept,'beyond')),(a,b,c))
            self.assertEqual({x['id'] for x in kept},{x['id'] for x in table(p+'results')})

    def test_binding_identity(self):
        a=('a.ts',0);b=('b.ts',0)
        x=dict(path=a[0],scope='f',oid='o',tryHash='t',signature='s',kind='bare')
        y=dict(x,path=b[0])
        self.assertEqual(match({a:x},{b:y}),({b:(a,'move')},set(),set()))
        self.assertEqual(match({a:x},{a:x,b:y}),({a:(a,'unchanged')},set(),{b}))
        self.assertEqual(match({a:x},{a:dict(x,oid='n',signature='updated')})[0][a],(a,'try'))
        self.assertEqual(match({a:x},{a:dict(x,oid='n',signature='u',tryHash='v')})[0][a],(a,'weak'))
        self.assertEqual(match({a:x},{b:y,('c.ts',0):dict(y,path='c.ts')})[1],{a})

    def test_local_policy(self):
        k=('old.ts',0)
        base=dict(path='moved.ts',first_key=k,end=52,inherited=True,kind='bare')
        items={0:base,1:dict(base,first_key=('new.ts',1)),2:dict(base,inherited=False),3:dict(base,kind='any')}
        self.assertEqual(inserts(items,{k}),{'moved.ts':[52]})
        self.assertEqual(inserts(items,set()),{})

    def test_admission(self):
        self.assertEqual(tally('admission','status'),{'include':19,'review':3,'strict_changed':1})
        self.assertEqual(tally('recovered-admission','status'),{'include':14,'review':28,'outside':7})
        with tempfile.TemporaryDirectory() as d:
            decide(Path(d))
            for p in ('','recovered-'):
                self.assertEqual(rows(Path(d)/(p+'frozen.csv')),table(p+'frozen'))
                self.assertTrue(all(not int(r['syntax']) and not int(r['unavailable']) for r in table(p+'coverage')))

    def test_risk_sets(self):
        for p,tot in [('',(9,7,4,3)),('recovered-',(16,11,2,1))]:
            repo=table(p+'results')
            self.assertTrue(all(r['old_types_equal']==r['old_codes_equal']=='1' for r in repo))
            self.assertEqual((total(repo,'positions'),total(repo,'read'),sum(bool(x['A_step']) for x in repo),
                              sum(bool(x['B_step']) for x in repo)),tot)
            for x in repo:
                if x['B_step']:self.assertEqual(x['B_step'],x['A_step'])
                if x['positions']=='0':self.assertEqual((x['A_code_diff'],x['B_code_diff']),('',''))

    def test_two_compilers(self):
        for p in ('','recovered-'):
            before={r['id']:r['new_ts'] for r in table(p+'history')}
            lock={(r['id'],r['step']):r['version'] for r in table(p+'locks')}
            ids={x['id'] for x in table(p+'results')}
            events=[r for r in table(p+'frozen') if r['id'] in ids]
            observed=table(p+'outcomes')
            self.assertEqual(len(events),len(set(map(loc,events))))
            for e in events:
                actual=[x for x in observed if loc(x)==loc(e)]
                expected={before[e['id']],lock[e['id'],e['step']]}
                self.assertEqual(Counter(x['ts'] for x in actual),Counter(expected))
                self.assertEqual((e['declaration'],e['source']),('1','0'))
            self.assertEqual(set(map(loc,events)),set(map(loc,observed)))
            for r in observed:
                self.assertEqual((r['G_type'],r['L_type'],r['code_diff'],r['target_diff']),('any','unknown','0','0'))
                self.assertEqual(r['G_codes'],r['L_codes'])

    def test_signatures(self):
        self.assertEqual(tally('arguments','kind'),{'unknown':6})
        self.assertEqual(tally('arguments','declared'),dict(unknown=3,other=3))
        self.assertTrue(all(x['file'] not in ('','library') for x in table('arguments')))

    def test_controls(self):
        data=table('controls')
        self.assertEqual(len({(x['ts'],x['arm'],x['example']) for x in data}),180)
        for x in data:
            active=x['arm']=='L' and x['example'] in ('direct','alias','constrained')
            self.assertEqual(bool(x['codes']),active)
            self.assertEqual(int(x['target']),int(active and x['example']=='direct'))
            if x['example']=='old_now_read':self.assertEqual(x['binding'],'any')
            if x['example']=='shadow':self.assertEqual(x['reads'],'0')

    def test_dependency(self):
        pairs={}
        for r in table('dependency'):
            pairs.setdefault((r['stage'],r['ts']),{})[r['types']]=r
        self.assertEqual(len(pairs),5)
        for pair in pairs.values():
            a,b=pair['without'],pair['with']
            self.assertEqual(a['integrity'],b['integrity'])
            self.assertGreater(int(a['ts2571'])+int(a['ts18046']),0)
            self.assertEqual((b['ts2571'],b['ts18046']),('0','0'))

    def test_delayed(self):
        variants={r['variant']:r for r in table('repair')}
        self.assertTrue(all(x['elapsed']=='463' for x in variants.values()))
        self.assertEqual([variants['omit_'+str(i)]['ts2571'] for i in range(1,4)],['1','1','2'])
        self.assertIn('2345',variants['three_local']['catch_codes'])
        self.assertEqual(variants['global']['catch_codes'],variants['all_local']['catch_codes'])

    def test_subsets(self):
        data=table('subsets')
        expected={''.join(t) for n in range(6) for t in itertools.combinations('ABCDE',n)}
        self.assertEqual(Counter(x['edits'] for x in data),Counter(expected))
        real=next(r for r in data if r['edits']=='ABCDE')
        for x in data:
            self.assertEqual(int(x['targets_clear']),int(x['ts2571']==x['ts2345']=='0'))
            self.assertEqual(int(x['matches_real']),int(x['catch_codes']==real['catch_codes']))
        for flag,winner in [('targets_clear','ABCE'),('matches_real','ABCDE')]:
            records=[{'edits':x['edits'],flag:int(x[flag])} for x in data]
            self.assertEqual(minimal(records,flag),{winner})
            self.assertEqual([x['edits'] for x in data if x['minimal_'+flag]=='1'],[winner])

    def test_outputs(self):
        js=table('javascript')
        audit={x['variant']:x for x in table('emit')}
        self.assertEqual(len({x['path'] for x in js}),151)
        for tag,row in audit.items():
            paths=sorted(x['path'] for x in js if x['base']!=x[tag])
            self.assertEqual(row['paths'],'|'.join(paths))
            self.assertEqual(row['js_sha256'],summary((x['path'],x[tag]) for x in js))
            self.assertEqual(int(row['changed']),len(paths))
        self.assertEqual(audit['four_local']['diagnostics_sha256'],audit['global']['diagnostics_sha256'])
        self.assertEqual(audit['four_local']['js_sha256'],audit['base']['js_sha256'])
        self.assertEqual(audit['four_local']['unknown'],'19')
        self.assertEqual(audit['ABCDE']['changed'],'2')

    def test_selective(self):
        keys={('demo.ts',i):dict(kind='bare' if i<2 else 'any',codes=[2339]) for i in range(3)}
        g={k:dict(x,codes=[] if k[1] else x['codes']) for k,x in keys.items()}
        self.assertEqual(choose(keys,g),[('demo.ts',1)])
        results=table('selective')
        self.assertEqual(tally('selective','environment'),dict(base=13,axios=1))
        affected={x['id']:int(x['selected']) for x in results if x['before_equal']=='0'}
        self.assertEqual(affected,dict(P250=4,P213=4,P027=1,P019=1,P079=2))
        self.assertEqual([r['selected'] for r in results if r['environment']=='axios'],['0'])
        for r in results:
            def here(x):
                return x['id']==r['id'] and x['environment']==r['environment']
            removed=list(filter(here,table('omissions')))
            arms={x['arm']:x for x in filter(here,table('selective-arms'))}
            self.assertEqual(len(removed),int(r['selected']))
            self.assertEqual(int(r['omissions_equal']),total(removed,'equals_global'))
            self.assertEqual(int(r['bare']),int(r['retained'])+len(removed))
            self.assertEqual(int(r['after_equal']),int(arms['G']['diagnostics']==arms['S']['diagnostics']))
            self.assertEqual(int(r['same_js']),int(arms['S']['javascript']==arms['D']['javascript']))
            self.assertEqual((r['after_equal'],r['same_js'],r['omissions_equal']),('1','1','0'))

if __name__=='__main__':
    unittest.main()
