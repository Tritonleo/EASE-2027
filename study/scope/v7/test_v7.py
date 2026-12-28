"""Offline audit of V7. No credentials, npm installation or external collection required."""
import unittest
from collections import Counter
from replay7 import *
from history7 import datetime

def data(name):
    return rows(HERE/(name+'.csv'))

def lookup(name,**kwargs):
    matches=[r for r in data(name) if all(r[k]==str(v) for k,v in kwargs.items())]
    assert len(matches)==1,(name,kwargs)
    return matches[0]

class Audit(unittest.TestCase):
    def test_titles(self):
        self.assertFalse(matches('U','TypeScript 4.4'))
        self.assertTrue(matches('E','bump typescript from 4.3.5 to 4.4.2'))
        self.assertFalse(matches('U','typescript 4.3.5 to 4.4.0-beta'))
        self.assertTrue(matches('D','remove useUnknownInCatchVariables'))
        self.assertFalse(matches('D','set to false'))

    def test_selection(self):
        frame=data('frame')
        candidates=[]
        for r in frame:
            self.assertEqual(digest(f"V7|{r['repo'].lower()}|{r['number']}".encode()),r['rank'])
            candidates.append({k:v for k,v in r.items() if k not in ('id','status')})
        self.assertEqual(list(select(candidates)),frame)
        self.assertEqual(data('selected'),[r for r in frame if r['id']])
        self.assertEqual(Counter(r['id'][0] for r in jobs()),dict(D=10,U=1,E=8))
        self.assertEqual(len(set(r['repository_id'] for r in jobs())),19)
        self.assertFalse({r['repository_id'] for r in jobs()} & {r['repository_id'] for r in prior()})

    def test_chronology(self):
        table=data('evidence')
        self.assertEqual(len(table),37)
        self.assertEqual(sum(int(x['asof']) for x in table),17)
        for r in table:
            end=lookup('anchors',id=r['id'])['merged']
            self.assertEqual(int(r['asof']),int(max(r['updated'],r['created'])<=end))
        for k in ('D03','D06'):
            self.assertEqual(lookup('coding',id=k)['asof_code'],'unknown')
            self.assertEqual(lookup('coding',id=k)['current_code'],'staged_retrospective')

    def test_config_inheritance(self):
        m={'tsconfig.json':'a','dir/tsconfig.json':'b'}
        c={'a':{'strict':'true'},'b':{'extends':'../tsconfig'}}
        state=lambda:config_state('dir/tsconfig.json',m,c)
        self.assertEqual(state(),['unset','true','unset','true'])
        c['a'][KEY]='false'
        self.assertEqual(state()[-1],'false')
        c['b'][KEY]='true'
        self.assertEqual(state()[-1],'true')
        c['b']={'extends':'pkg'}
        self.assertEqual(state()[-1],'external')
        c['b']={'extends':'./tsconfig'}
        self.assertEqual(state()[-1],'cycle')

    def test_edits(self):
        self.assertEqual(len(data('configs')),129)
        self.assertEqual(Counter(r['id'] for r in data('configs') if r['old_local']!=r['new_local']),
                         dict(D01=1,D02=1,D03=1,D07=4))
        self.assertEqual(lookup('configs',id='D01')['old_under44'],'true')
        self.assertEqual(lookup('configs',id='D01')['new_under44'],'true')
        self.assertEqual(lookup('configs',id='D02')['new_under44'],'false')

    def test_controls(self):
        self.assertEqual(len(data('controls')),64)
        for r in data('controls'):
            self.assertEqual(int(r['implicit_2571']),int(r['example']=='unsafe' and r['condition'] in ('on','omit')))
            self.assertEqual(int(r['explicit_2571']),int(r['example']=='unknown' and not r['condition'].startswith('loose_')))
        self.assertEqual(lookup('controls',example='unsafe',condition='loose_on')['binding'],'unknown')

    def test_paired_aggregates(self):
        for unit,summary,n in [('diagnostics','summary',488),('expanded-sites','expanded',307)]:
            records=data(unit)
            self.assertEqual(len(records),n*2)
            for t in data(summary):
                k=t['id']
                r=summarize(k,[f for f in records if f['id']==k])
                self.assertEqual(r['paired'],r['sampled'])
                for key,value in r.items():self.assertEqual(str(value),t[key])
            for x in records:
                self.assertEqual(x['omit'],x['on'])
                self.assertEqual(x['off'],'0')

    def test_actual_locks(self):
        for r in data('expanded'):
            k=r['id']
            self.assertEqual(lookup('locks',id=k,phase='parent')['typescript'],'4.3.5')
            self.assertEqual(lookup('locks',id=k,phase='merge')['typescript'],r['ts'])
            self.assertEqual(int(r['old_added']),int(k=='E02'))
        self.assertEqual(lookup('local',id='D02',offset=0,ts='3.7.5',arm='actual')['rejected'],'5023')
        self.assertEqual(lookup('local',id='D02',offset=1,ts='4.4.3',arm='actual')['rejected'],'')

    def test_history(self):
        self.assertEqual(lookup('windows',id='D02')['after'],'1')
        for k,old,new,days in [('D03',-52,0,38),('D06',-303,0,61),('E02',0,27,141)]:
            times=[datetime.fromisoformat(next(x for x in data('events') if x['id']==k and int(x['offset'])==i)['utc'])
                   for i in (old,new)]
            self.assertEqual((times[1]-times[0]).days,days)
        self.assertFalse(any(x['path']=='tsconfig.json' and x['id']=='E02' for x in data('events')))

    def test_local_and_global(self):
        for k,a,b,changed,transition in [('D02',0,2,2,'unknown_any'),('D03',14,0,8,'any_unknown')]:
            for off,n in [(-1,a),(0,b)]:
                self.assertEqual(int(lookup('scope',id=k,offset=off,arm='omit')['diagnostics']),n)
                self.assertEqual(int(lookup('scope',id=k,offset=off,arm='off')['diagnostics']),0)
            self.assertEqual(int(lookup('scope',id=k,offset=0,arm='off' if k=='D02' else 'omit')[transition]),changed)
            for arm,n in [('off',0),('omit',1)]:
                self.assertEqual(int(lookup('ablation',id=k,variant='probe',arm=arm)['sites']),n)

    def test_context_and_cast(self):
        for ver in ('4.4.4','4.6.4'):
            self.assertEqual(lookup('ablation',variant='alone',ts=ver)['sites'],'1')
            self.assertEqual(lookup('ablation',variant='with_command',ts=ver)['sites'],'0')
        for annotation in (0,1):
            for cast in (0,1):
                for arm in ('omit','off'):
                    r=lookup('ablation',variant=f'annotation{annotation}_cast{cast}',arm=arm)
                    self.assertEqual(int(r['sites'])+int(r['explicit']),int(not cast and (arm=='omit' or annotation)))

if __name__=='__main__':
    unittest.main()
