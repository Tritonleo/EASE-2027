"""Offline checks for the historical frame, experimental arms and follow-up."""
import unittest
from variants14 import *
from late14 import select
from history14 import prior14
from sensitivity14 import pin_yarn
from paired13 import difference

def data(name,folder=V14):
    return rows(folder/(name+'.csv'))

def site(x):
    return x['id'],x['path'],x['order']

class Sampling(unittest.TestCase):
    def test_search(self):
        q=data('queries');frame=data('frame')
        self.assertEqual(len(q),17)
        self.assertEqual(len(frame),1060)
        self.assertEqual(sum(int(x['incomplete']) for x in q),8)
        for x in q:
            self.assertEqual(sum(t['window']==x['window'] for t in frame),int(x['returned']))
        for r in frame:
            self.assertEqual(r['rank'],digest(('V14|'+r['repository_id']).encode()))
        self.assertEqual(list(selection(frame)),frame)

    def test_old_only(self):
        items=data('initial')+data('reserve')
        self.assertEqual(Counter(x['group'] for x in items),{'term':15,'version':195})
        self.assertEqual(len({r['repo'].lower().split('/')[0] for r in items}),len(items))
        self.assertEqual(len({r['repository_id'] for r in items}),len(items))
        self.assertTrue(all('2021-05-26'<=r['date'][:10]<='2021-08-25' and r['fork']=='0' for r in items))
        self.assertEqual([x['sha'] for x in items],[x['sha'] for x in data('screen')])
        self.assertEqual([x['id'] for x in data('screen') if x['status']=='eligible'],[x['id'] for x in data('baseline')])

    def test_sites(self):
        valid=[r for r in data('baseline') if r['state'] in ('candidate','no_cast')]
        self.assertEqual(len(valid),106)
        self.assertEqual(len({r['fingerprint'] for r in valid}),92)
        self.assertEqual(len({r['fingerprint'] for r in valid if int(r['bare'])}),32)
        self.assertEqual(sum(int(x['bare']) for x in valid),175)
        self.assertEqual(len({r['fingerprint'] for r in valid if r['state']=='candidate'}),3)
        self.assertEqual(len(set(map(site,data('casts')))),len(data('casts')))
        ids=Counter(x['id'] for x in data('casts'))
        for x in data('baseline'):
            self.assertEqual(ids[x['id']],int(x['sites']))
            self.assertEqual(x['state']=='candidate',bool(ids[x['id']]))
        self.assertEqual(set(ids),{r['id'] for r in data('history')})

    def test_extension(self):
        late=V14/'late'
        self.assertEqual(select(data('baseline')),data('baseline',late))
        self.assertEqual({r['id'] for r in data('history',late)},{r['id'] for r in data('baseline',late)})
        self.assertFalse({r['id'] for r in data('history',late)}&{r['id'] for r in data('history')})
        a=dict(state='candidate',bare=2)
        b=dict(state='no_cast',bare=1)
        self.assertEqual(select([a]*4+[b]),[])
        self.assertEqual(select([a]*3+[b,dict(b,bare=0)]),[b])

class Controls(unittest.TestCase):
    def test_lexical(self):
        lex=data('lexical')
        self.assertEqual(len(lex),65)
        for x in lex:
            if x['example'] in ('plain','nested','compound','indirect','comment'):
                self.assertEqual(x['casts'],'0')
            elif x['example']=='multiple':self.assertEqual(x['category'],'specific|any')
            else:self.assertEqual(x['casts'],'1')

    def test_arms(self):
        c=data('controls')
        self.assertEqual(len(c),28)
        for x in c:
            self.assertEqual(x['same_js'],x['same_outside'])
            self.assertEqual(x['same_js'],'1')
            self.assertEqual(x['comparable']=='1',x['example']!='second_read')
            self.assertEqual(x['binding'],'unknown' if x['arm'] in 'AD' else 'any')
            self.assertEqual(bool(int(x['casts'])),x['arm'] in 'AB')
            self.assertEqual(bool(x['codes']),x['arm']=='D' and x['example']!='unknown' or
                             x['arm']=='A' and x['example']=='second_read')

    def test_equivalence(self):
        arms=[dict(arm=k,codes='',same_js=1,same_outside=1) for k in ARMS]
        self.assertEqual(equivalent([]),'')
        self.assertEqual(equivalent(arms),1)
        for x in [dict(codes='2571'),dict(same_outside=0),dict(same_js=0)]:
            self.assertEqual(equivalent([*arms[:2],dict(arms[2],**x),arms[3]]),0)
        self.assertEqual(equivalent([dict(arms[0],codes='2571'),*arms[1:]]),0)

class Results(unittest.TestCase):
    def test_identity(self):
        seen=prior14()
        for base,n in ((V14,2),(V14/'late',17)):
            identities=data('identity',base)
            self.assertEqual(len(identities),n)
            self.assertEqual({x['id'] for x in identities},{r['id'] for r in data('history',base) if r['status']=='ok'})
            for x in identities:
                rep=seen.setdefault(x['fingerprint'],x['id'])
                self.assertEqual(x['representative'],rep)
                self.assertEqual(x['state']=='duplicate',x['id']!=rep)
        self.assertEqual(Counter(x['state'] for x in data('identity',V14/'late')),{'duplicate':1,'no_cast':16})
        for name in ('parent-casts','forecast','conditions','windows','edits'):
            self.assertFalse(data(name,V14/'late'))

    def test_forecast(self):
        sites=data('parent-casts')
        self.assertEqual({r['id'] for r in sites},{'P1012','P1102'})
        self.assertEqual(len({r['signature'] for r in sites}),2)
        for x in sites:
            self.assertEqual(x['method'],'unchanged')
            self.assertEqual(x['type_digest'],digest(b'Error'))
            self.assertEqual(x['old_cast'],'1')
        f=data('forecast')
        self.assertEqual(len(f),4)
        for x in f:
            self.assertEqual(x['comparable'],'1')
            z=[r for r in data('conditions') if site(r)==site(x) and r['env']==x['env']]
            self.assertEqual(''.join(r['arm'] for r in z),ARMS)
            self.assertEqual([r['codes'] for r in z],['','','','2571' if x['id']=='P1102' else ''])
            for k in ('js','other_hash'):self.assertEqual(len({r[k] for r in z}),1)

    def test_root(self):
        for k in ('P1012','P1102'):
            arms=[r for r in data('root-conditions') if r['id']==k]
            self.assertEqual(len(arms),4)
            self.assertEqual({r['unresolved'] for r in arms},{'0'})
            self.assertEqual({r['other'] for r in arms},{'0'})
            for field in ('js','declaration'):self.assertEqual(len({r[field] for r in arms}),1)
            self.assertEqual([r['codes'] for r in arms],['','','','2571' if k=='P1102' else ''])

    def test_yarn(self):
        lock='"p@*", "p@1.2.3":\n  version "1.2.3"\n  integrity sha512-A\np@2.0.0:\n  version "2.0.0"\n  integrity sha512-B\n'
        self.assertEqual(pin_yarn(lock,'p','1.2.3'),('1.2.3','sha512-A'))
        for spec in ('1.2.4','*','^1.2.3'):self.assertIsNone(pin_yarn(lock,'p',spec))
        self.assertIsNone(pin_yarn(lock+lock,'p','1.2.3'))

    def test_windows(self):
        self.assertEqual(len(data('visits')),81)
        for x in data('windows'):
            v=[r for r in data('visits') if r['id']==x['id']]
            self.assertEqual([int(r['step']) for r in v],list(range(int(x['followup'])+1)))
            self.assertEqual(v[0]['sha'],x['upgrade'])
            self.assertEqual(v[-1]['sha'],x['final'])
            self.assertLessEqual(int(v[-1]['elapsed']),YEAR)
            self.assertEqual(x['full'],'1')
            self.assertEqual(v[0]['changed'],'0')
        self.assertTrue(all(r['effective']=='true' for r in data('settings')))
        c,=[r for r in data('visits') if r['changed']=='1']
        e,=data('edits')
        self.assertEqual((c['id'],c['step'],c['oid']),('P1012','51',e['new_oid']))
        self.assertEqual(e['method'],'weak')
        self.assertEqual(int(e['elapsed'])//86400,210)

    def test_pins(self):
        installed=json.loads((V13/'package-lock.json').read_text(encoding='utf8'))['packages']
        self.assertEqual(len(data('locks')),6)
        for x in data('locks'):
            self.assertEqual({p['integrity'] for k,p in installed.items() if k and p['version']==x['version']},{x['integrity']})

    def test_replay(self):
        self.assertEqual(Counter(x['state'] for x in data('replay')),{'ok':10,'syntax':2})
        for x in data('replay'):
            arms=[a for a in data('replay-conditions') if a['id']==x['id']]
            if x['state']!='ok':
                self.assertEqual((x['phase'],x['compiler']),('after','upgrade'))
                self.assertNotEqual(x['env'],'isolated')
                self.assertFalse(x['comparable'] or arms)
                continue
            self.assertEqual([x[k] for k in ARMS],[r['codes'] for r in arms])
            self.assertEqual(x['more_C'],difference(x['C'],x['A']))
            self.assertEqual(x['more_C'],'2322' if x['phase']=='after' else '')
            self.assertEqual(x['more_A'],'')
            self.assertEqual(int(x['count_delta']),-int(x['phase']=='after'))
            self.assertEqual(x['comparable']=='1',x['phase']=='before')

    def test_crossover(self):
        self.assertEqual(len(data('mechanism')),18)
        for ctx in ('before','after'):
            for target in ('before','after'):
                group=[r for r in data('mechanism') if r['context']==ctx and r['target']==target]
                self.assertEqual({r['ts'] for r in group},{'4.6.3'})
                self.assertEqual([r['codes'] for r in group],['','','2322','2322|2322',''] if target=='after' else ['']*4)
                for k in ('js','declaration','other_hash'):self.assertEqual(len({r[k] for r in group}),1)
                if ctx=='after':self.assertTrue(all(r['other']==r['unresolved']=='0' for r in group))
                if target=='after':
                    self.assertEqual([r['rhs'] for r in group],['Error','Error','any','unknown','any'])
                    self.assertEqual([r['returned'] for r in group],['Error','Error','void | Error','void | Error','Error'])

    def test_cli(self):
        for ts in ('4.4.2','4.6.3','5.1.6'):
            group=[r for r in data('cli') if r['ts']==ts]
            self.assertEqual([r['at'] for r in group],['','','2322@7','2322@6|2322@7',''])
            for k in ('js','declaration'):self.assertEqual(len({r[k] for r in group}),1)

if __name__=='__main__':unittest.main()
