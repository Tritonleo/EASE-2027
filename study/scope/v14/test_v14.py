"""Offline checks for the historical frame, experimental arms and follow-up."""
import unittest
from variants14 import *
from late14 import select
from history14 import prior14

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

if __name__=='__main__':unittest.main()
