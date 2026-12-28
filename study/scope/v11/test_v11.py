"""Offline checks. The frozen sample and adjudication are inputs, not outcomes to infer."""
import unittest
from collections import Counter
from rebuild11 import *
from evaluate11 import key,labels,group_sites,summarize,RULES,label

def data(n):
    return rows(V11/(n+'.csv'))

def stringrows(items):
    return [{k:str(v) for k,v in x.items()} for x in items]

def total(items,k):
    return sum(int(x[k]) for x in items)

class Tests(unittest.TestCase):
    def test_old_frame(self):
        frame=data('frame')
        self.assertEqual((len(data('queries')),len(frame)),(8,800))
        self.assertEqual(total(data('queries'),'incomplete'),6)
        raw=[{k:v for k,v in x.items() if k not in ('status','id')} for x in frame]
        self.assertEqual(list(select(raw)),frame)
        for x in raw:
            self.assertEqual(digest(('V11|'+x['repository_id']).encode()),x['rank'])
        chosen=data('selected')
        self.assertEqual(chosen,[x for x in frame if x['id']])
        self.assertEqual(len({x['repository_id'] for x in chosen}),160)
        self.assertEqual([r['sha'] for r in chosen],[r['sha'] for r in data('screen')])
        self.assertTrue({x['repository_id'] for x in chosen}.isdisjoint(x['repository_id'] for x in rows(ROOT/'frame.csv')))

    def test_old_roots(self):
        old=data('baseline')
        self.assertEqual({x['id'] for x in old},{x['id'] for x in data('screen') if x['status']=='eligible'})
        for x in old:
            sites=[r for r in data('old-uses') if r['id']==x['id']]
            self.assertEqual(len(sites),int(x['bare']))
            self.assertEqual(sum(int(r['uses'])>0 for r in sites),int(x['with_reads']))
        self.assertEqual({r['id'] for r in old if r['group'] in ('read','unused')},{r['id'] for r in data('history')})

    def test_parent_only(self):
        represented={r['id'] for r in data('identity') if r['representative']==r['id']}
        for x in projects(V11):
            self.assertNotIn('after_local',x)
            self.assertTrue(crossing(x['old_ts'],x['new_ts']))
            self.assertEqual(x['before_strict'],x['after_strict'])
        prior_keys={r['fingerprint'] for n in ('prior','identity') for r in rows(V10/(n+'.csv'))}
        for x in data('identity'):
            if x['id']==x['representative']:
                self.assertNotIn(x['fingerprint'],prior_keys)
                prior_keys.add(x['fingerprint'])
            else:self.assertIn(x['fingerprint'],prior_keys)
        self.assertEqual(represented,{r['id'] for r in data('counts')})
        self.assertNotIn('P348',represented)

    def test_development_not_holdout(self):
        old=data('development')
        self.assertEqual({x['id'] for x in old},{'P348'})
        self.assertEqual(total(old,'D'),0)
        self.assertEqual([x['line'] for x in old if int(x['P'])],['37'])
        self.assertNotIn('P348',{r['id'] for r in data('forecast')})

    def test_controls(self):
        controls=data('controls')
        versions={x['new_ts'] for x in projects(V11)}|{'4.4.3'}
        self.assertEqual(len(controls),8*len(versions))
        for x in controls:
            self.assertEqual(int(x['tracked']),int(x['example'] in ('second','import_type')))
            self.assertEqual(int(x['R']),int(x['example'] in ('local','property')))
            if x['example']=='alias':self.assertEqual(x['with_types'],'2345')

    def test_decl_sources(self):
        for x in data('packages'):
            if x['state']=='restored':
                self.assertTrue(x['integrity'].startswith('sha512-'))
                self.assertGreater(int(x['dts']),0)
        self.assertEqual(package('@api/fault/types'),'@api/fault')
        self.assertIsNone(resolve('package-lock.json','{}','library'))
        for x in data('counts'):
            pack=[p for p in data('packages') if p['id']==x['id']]
            self.assertEqual(len(pack),len({p['package'] for p in pack}))
            self.assertEqual(total([p for p in pack if p['arm']=='P'],'dts'),int(x['new_dts']))

    def test_pairs(self):
        allrows=data('forecast')
        self.assertEqual(len(allrows),len({key(x) for x in allrows}))
        self.assertEqual(len(data('details')),3*len(allrows))
        byarm={(key(d),d['arm']):d for d in data('details')}
        for x in allrows:
            for arm in ('R','D','P'):
                row=byarm[key(x),arm]
                self.assertEqual(row['selected'],x[arm])
                self.assertEqual(int(x[arm]),int(row['strict']!=row['global_codes']))
        for r in data('counts'):
            sites=[x for x in allrows if x['id']==r['id']]
            self.assertEqual(int(r['bare']),len(sites))
            self.assertEqual(int(r['changes']),sum(x['P']!=x['D'] for x in sites))
            if not int(r['parameter_pkgs']):self.assertEqual(int(r['changes']),0)
            for arm in ('R','D','P'):self.assertEqual(total(sites,arm),int(r[arm]))

    def test_limited_scope(self):
        files={'c.ts':dict(missing=['alpha','type-only']),'f.ts':dict(missing=['beta'])}
        a=dict(imports=['alpha','ok'],calls=[dict(local=True,file='f.ts',imports=['beta','ok']),
                                                 dict(local=False,file='vendor.ts',imports=['ignored'])])
        self.assertEqual(candidates_for(dict(files=files),{('c.ts',1):(a,{})}),({'alpha'},{'beta'}))
        self.assertEqual(unresolved(dict(files=files),'c.ts',a),('alpha','beta'))

    def test_follow_up(self):
        self.assertEqual(total(data('windows'),'updates'),len(data('edits')))
        self.assertTrue(all(0<=int(x['elapsed'])<=2592000 for x in data('edits')))
        self.assertEqual(label([],False),'')
        self.assertEqual(label([{'judgment':'1'}],False),'1')
        self.assertEqual(label([{'judgment':''}],True),'')

    def test_outcomes(self):
        self.assertEqual(labels(V11),data('labels'))
        self.assertEqual(len(data('forecast')),len(data('labels')))
        for x in data('labels'):
            if x['upgrade']=='1':
                self.assertEqual(x['day30'],'1')
                self.assertEqual(x['first_step'],'0')

    def test_repeated(self):
        groups=group_sites(data('labels'))
        self.assertEqual(stringrows(groups),data('signatures'))
        self.assertEqual(sum(r['n'] for r in groups),len(data('labels')))
        x=data('labels')[0]
        sample=[dict(x,P='0',day30='0'),dict(x,P='1',day30='1')]
        self.assertEqual(group_sites(sample)[0]['day30'],'')
        self.assertIn('P',group_sites(sample)[0]['mixed'].split('|'))

    def test_summary(self):
        ids=[x['id'] for x in data('windows')]
        p=[];r=[]
        for group in ('sites','signatures'):
            items=data('labels') if group=='sites' else data('signatures')
            a,b=summarize(group,items,ids)
            p+=a;r+=b
        self.assertEqual(stringrows(p),data('projects'))
        self.assertEqual(stringrows(r),data('results'))
        for x in r:
            self.assertEqual(sum(x[k] for k in ('tp','fp','fn','tn','unknown')),x['n'])
        self.assertEqual(len(data('leave-one-out')),4*len(ids))

    def test_held_out(self):
        self.assertEqual(len(data('forecast')),98)
        self.assertEqual(total(data('counts'),'calls'),44)
        self.assertEqual(total(data('counts'),'parameter_pkgs'),0)
        self.assertEqual(total(data('counts'),'changes'),0)
        self.assertEqual([x['id'] for x in data('forecast') if x['D']!=x['R']],['P443'])
        self.assertEqual(total(data('windows'),'followup'),302)
        self.assertEqual([x['id'] for x in data('windows') if x['full']=='0'],['P523'])
        r=next(x for x in data('results') if x['group']=='sites' and x['target']=='day30' and x['rule']=='P')
        self.assertEqual(tuple(int(r[k]) for k in ('tp','fp','fn','tn','unknown')),(11,3,4,78,2))

    def test_action_distinction(self):
        f=[x for x in data('labels') if x['P']=='1' and x['day30']=='1']
        self.assertEqual(len(f),11)
        self.assertEqual(Counter(x['actions'] for x in f),dict(guard=5,any=5,as_any=1))
        self.assertEqual(total(f,'first_any'),5)
        self.assertEqual(next(x for x in f if x['actions']=='as_any')['first_any'],'0')

    def test_ambient(self):
        self.assertEqual(total(data('ambient'),'unknown_before'),21)
        self.assertEqual(total(data('ambient'),'unknown_after'),1)
        self.assertTrue(all(x['before']==x['after'] for x in data('ambient')))
        self.assertEqual(len(data('node-sites')),98)
        self.assertEqual(sum(x['state']=='restored' for x in data('node-roots')),13)
        changed=[x for x in data('node-sites') if x['before']!=x['after']]
        self.assertEqual([(x['id'],x['strict']) for x in changed],[('P558','2322')]*3)

    def test_later(self):
        self.assertEqual(total(data('long-windows'),'full'),3)
        self.assertEqual(len(data('cross-version')),4)
        self.assertEqual({x['strict'] for x in data('cross-version')},{'2571'})
        self.assertEqual(len({x['signature'] for x in data('cross-version')}),1)
        self.assertEqual([x['id'] for x in data('long-edits') if int(x['elapsed'])>30*86400],['P557'])

    def test_return_types(self):
        records=data('return-types')
        self.assertEqual(len(records),36)
        for r in records:
            if r['method']=='write':
                active=r['result_type']=='Uint8Array' or (r['result_type']=='Buffer' and r['ambient']=='1')
                self.assertEqual(int(r['selected']),int(active))
                self.assertEqual(r['strict'],'2322' if active else '')
            else:
                self.assertEqual(int(r['selected']),int(not r['path'].endswith('/custom.ts')))

if __name__=='__main__':unittest.main()
