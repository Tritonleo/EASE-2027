"""Offline consistency checks. No cloned subjects, Node, or external modules required."""
import unittest
from collections import Counter
from rebuild10 import *
from evaluate10 import labels,aggregate,score,collapse,label,RULES
from observed10 import changed
from misses10 import unannotate

def data(n):
    return rows(V10/(n+'.csv'))

def line(n,**query):
    x,=[r for r in data(n) if all(r[k]==str(v) for k,v in query.items())]
    return x

def total(records,col):
    return sum(int(r[col]) for r in records)

def strings(items):
    return [{k:str(v) for k,v in r.items()} for r in items]

class Tests(unittest.TestCase):
    def test_frame(self):
        selected=data('selected')
        self.assertEqual(selected,candidates())
        self.assertEqual(len({x['repository_id'] for x in selected}),90)
        self.assertTrue({r['repository_id'] for r in selected}.isdisjoint(r['repository_id'] for r in rows(ROOT/'selected.csv')))
        self.assertEqual([x['sha'] for x in selected],[x['sha'] for x in data('screen')])

    def test_prior_roots(self):
        old=data('baseline')
        self.assertEqual({x['id'] for x in old},{x['id'] for x in data('screen') if x['status']=='eligible'})
        self.assertEqual(Counter(x['group'] for x in old),dict(read=13,unused=2,none=25))
        for r in old:
            sites=[x for x in data('old-uses') if x['id']==r['id']]
            self.assertEqual(int(r['bare']),len(sites))
            self.assertEqual(int(r['with_reads']),sum(int(x['uses'])!=0 for x in sites))

    def test_history(self):
        self.assertEqual(Counter(x['status'] for x in data('history')),dict(ok=13,no_crossing=2))
        self.assertEqual({x['id'] for x in data('history')},{x['id'] for x in data('baseline') if int(x['bare'])})
        for x in projects(V10):
            self.assertNotIn('after_local',x)
            self.assertTrue(crossing(x['old_ts'],x['new_ts']))
            self.assertEqual(x['before_strict'],x['after_strict'])
            self.assertEqual(x['reversals'],'0')
            self.assertEqual(line('versions',id=x['id'],sha=x['upgrade'])['ts'],x['new_ts'])

    def test_identity(self):
        self.assertEqual(line('identity',id='P360')['fingerprint'],line('prior',id='P218')['fingerprint'])
        self.assertEqual(line('identity',id='P360')['representative'],'P218')
        seen={r['fingerprint'] for r in data('prior')}
        included={x['id'] for x in projects(V10)}
        self.assertEqual(len(included),12)
        for x in data('identity'):
            if x['id'] in included:
                self.assertNotIn(x['fingerprint'],seen)
                seen.add(x['fingerprint'])

    def test_forecasts(self):
        predictions=data('forecast')
        self.assertEqual(len(predictions),67)
        self.assertEqual([total(predictions,c) for c in ('all_sites','no_sites','read','direct','S')],[67,0,59,7,41])
        for x in predictions:
            self.assertEqual(x['parent'],line('history',id=x['id'])['parent'])
            self.assertEqual(int(x['S']),int(x['strict_codes']!=x['global_codes']))
            self.assertEqual(int(x['read']),int(int(x['uses'])>0))
        for r in data('counts'):
            sub=[x for x in predictions if x['id']==r['id']]
            self.assertEqual(len(sub),int(r['bare']))
            for k in ('S','direct','read'):self.assertEqual(total(sub,k),int(r[k]))

    def test_dependency_pins(self):
        self.assertEqual(package('@wireapp/api-client/src/http/'),'@wireapp/api-client')
        self.assertEqual(package('p/a/b'),'p')
        sample='p@^1:\n  version "1.1.0"\n  integrity sha512-x'
        self.assertEqual(resolve('yarn.lock',sample,'p'),('1.1.0','sha512-x'))
        self.assertIsNone(resolve('yarn.lock',sample+'\n'+sample.replace('1.1.0','1.1.1'),'p'))
        self.assertIsNone(resolve('package-lock.json','{}','p'))
        self.assertEqual(Counter(x['state'] for x in data('packages')),dict(restored=9,self=1))
        self.assertEqual(total(data('packages'),'dts'),597)

    def test_restored(self):
        a=data('restored')
        self.assertEqual(total(a,'restored'),38)
        self.assertEqual([x['id'] for x in a if x['raw']!=x['restored']],['P354']*3)
        self.assertEqual([x['id'] for x in a if x['definite']==''],['P348']*3)
        for x in a:
            self.assertEqual(int(x['restored']),int(x['strict_codes']!=x['global_codes']))

    def test_matching(self):
        a=dict(kind='bare',signature='x')
        self.assertFalse(changed(a,dict(a,path='moved')))
        self.assertTrue(changed(a,dict(a,kind='any')))
        self.assertTrue(changed(a,dict(a,signature='y')))
        self.assertTrue(changed(a,None))

    def test_windows(self):
        self.assertEqual(total(data('windows'),'followup'),203)
        self.assertEqual(total(data('windows'),'full'),12)
        self.assertEqual(total(data('windows'),'parse_errors'),0)
        self.assertTrue(all(x['effective']=='true' for x in data('settings')))
        self.assertEqual(total(data('windows'),'updates'),len(data('edits')))
        self.assertTrue(all(0<=int(x['elapsed'])<=30*86400 for x in data('edits')))

    def test_missing(self):
        self.assertEqual(label([],False),'')
        self.assertEqual(label([{'judgment':'1'}],False),'1')
        self.assertEqual(label([{'judgment':''}],True),'')
        self.assertEqual(label([],True),'0')
        self.assertEqual(score([], 'day30','S')['precision'],'')
        self.assertEqual(score([dict(S='',day30='1')],'day30','S')['unknown'],1)

    def test_endpoints(self):
        self.assertEqual(labels(V10),data('labels'))
        x=line('labels',id='P367')
        self.assertEqual((x['step'],x['elapsed'],x['upgrade'],x['day30']),('1','0','0','1'))
        self.assertEqual([total(data('labels'),field) for field in ('upgrade','day30')],[42,44])
        self.assertEqual(sum(x['method']=='lost' for x in data('edits')),2)

    def test_groups(self):
        a=data('labels')
        self.assertEqual(len(collapse(a)),36)
        first=next(x for x in a if x['id']=='P355')
        with self.assertRaises(AssertionError):collapse([first,dict(first,day30='0' if first['day30']=='1' else '1')])

    def test_summary(self):
        p,r=aggregate(data('labels'),[x['id'] for x in data('windows')])
        self.assertEqual(strings(p),data('projects'))
        self.assertEqual(strings(r),data('results'))
        for group,cells in [('sites',(38,0,6,23)),('no_P355',(4,0,6,20)),('signatures',(7,0,6,23))]:
            x=line('results',group=group,target='day30',rule='restored')
            self.assertEqual(tuple(int(x[k]) for k in ('tp','fp','fn','tn')),cells)
        for x in data('results'):
            self.assertEqual(sum(int(x[k]) for k in ('tp','fp','fn','tn','unknown')),int(x['n']))

    def test_remove_one(self):
        code='try{} catch(e: any) {}\ntry{} catch(f: any) {}'
        result=unannotate({'a':code},'a',2)
        self.assertEqual(result['a'],'try{} catch(e: any) {}\ntry{} catch(f) {}')

    def test_indirect_types(self):
        for mode in ('direct','types','source','both'):
            row=line('probe',id='P348',stage='parent',line=37,mode=mode)
            self.assertEqual(row['observed'],'2345' if mode in ('types','both') else '')
        self.assertEqual(line('probe',id='P324',stage='upgrade',line=57)['observed'],'2304')
        self.assertEqual(line('probe',id='P324',stage='next',line=57)['alternative'],'2339')

    def test_cast_interaction(self):
        self.assertEqual(len(data('casts')),16)
        for site,error in [(62,'2345'),(70,'2571|2571')]:
            for lock in ('parent','upgrade'):
                for a in (0,1):
                    for b in (0,1):
                        r=line('casts',line=site,lock=lock,annotation=a,casts=b)
                        self.assertEqual(r['codes'],'' if a or b else error)
                        self.assertEqual(r['unresolved'],'0')

if __name__=='__main__':unittest.main()
