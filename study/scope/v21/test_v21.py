"""Offline only. Read committed CSV and JSONL files without importing any runner."""
from pathlib import Path
from collections import Counter
import csv,json,unittest
D=Path(__file__).resolve().parent
def read(name):
    with (D/(name+'.csv')).open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))
class V21(unittest.TestCase):
    def test_coverage(self):
        a=read('repos');b=read('scan')
        self.assertEqual(len(a),74)
        self.assertEqual(len({x['id'] for x in a}),74)
        self.assertEqual(sum(int(x['commits']) for x in a),4983)
        self.assertTrue(all(x['status']=='ok' for x in a))
        self.assertEqual([x['repo'] for x in a],[x['repo'] for x in b])
        self.assertEqual(sum(int(x['read']) for x in b),28587)
        self.assertEqual(sum(int(x['large']) for x in b),0)
        self.assertEqual(len({x['repo'] for x in read('hits')}),22)
    def test_calls(self):
        c=read('calls')
        self.assertEqual(len({(x['repo'],x['blob'],x['line']) for x in c}),272)
        self.assertTrue(all(x['errors']=='0' for x in c))
        self.assertEqual(len({x['repo'] for x in c}),15)
        self.assertEqual(Counter(x['options'] for x in c),dict(none=69,fixed=202,signal=1))
        self.assertEqual(len({(x['repo'],x['blob']) for x in c}),98)
    def test_link(self):
        c,p,s=read('calls'),read('paths'),read('snapshots')
        self.assertEqual(len({x['repo'] for x in p}),14)
        self.assertEqual(len(s),82)
        covered={(x['repo'],x['blob']) for x in p}
        self.assertEqual(sum((x['repo'],x['blob']) not in covered for x in c),4)
        for r in s:
            files=[x for x in p if (x['repo'],x['commit'])==(r['repo'],r['commit'])]
            matches=[x for y in files for x in c if x['blob']==y['blob'] and x['repo']==y['repo']]
            self.assertEqual((len(files),len(matches)),(int(r['files']),int(r['calls'])))
            self.assertEqual(sum(x['options']=='signal' for x in matches),int(r['signals']))
        one,=[x for x in s if int(x['signals'])]
        self.assertEqual((one['repo'],one['calls']),('ChumsInc/b2b-products','17'))
        self.assertEqual({x['commit'] for x in read('sources')},{one['commit'],one['pin']})
        self.assertEqual(next(x['version'] for x in read('versions') if x['pin']==one['pin']),'2.4.27')
    def test_origin(self):
        src={x['path']:x['blob'] for x in read('../v20/sources') if x['ref']=='A'}
        same,=[v for v in read('versions') if v['fetch_js']==src['dist/utils/fetch.js'] and v['fetch_ts']==src['src/utils/fetch.ts']]
        group=[x for x in read('snapshots') if x['pin']==same['pin'] and int(x['calls'])]
        self.assertEqual({x['repo'] for x in group},{'ChumsInc/wo-shipping','ChumsInc/direct-labor'})
        self.assertTrue(all(x['signals']=='0' for x in group))
    def test_states(self):
        records=[json.loads(z) for z in (D/'observations.jsonl').read_text(encoding='utf8').splitlines()]
        groups=read('states')
        self.assertEqual((len(records),len(groups)),(40,20))
        self.assertEqual({(x['arm'],x['input']) for x in groups},
            {(a,i) for a in ('L','A','S1','H') for i in ('success','empty','default','object','string')})
        for x in groups:
            a,i=x['arm'],x['input']
            r,t=[z for z in records if z['arm']==a and z['input']==i]
            self.assertEqual(dict(r,round=2),t)
            self.assertEqual(r['received'],['KEEP','NEXT'])
            self.assertEqual(r['before'],['KEEP'])
            self.assertEqual(r['seed'],'item-search/load/resolved')
            self.assertEqual(r['aborted'],i in ('default','object','string'))
            self.assertFalse(r['loading'])
            self.assertEqual((r['action'],r['error'],'|'.join(r['after']),int(bool(r['clear']))),
                (x['action'],x['error'],x['after'],int(x['cleared'])))
            if i=='success':expected=['NEXT']
            elif i=='default' or (a=='A' and r['aborted']) or (a=='L' and i=='string'):expected=['KEEP']
            else:expected=[]
            self.assertEqual(r['after'],expected)
            self.assertEqual(r['action'],'item-search/load/'+('rejected' if expected==['KEEP'] else 'resolved'))
            if i=='default':self.assertEqual(r['error'],'AbortError')
            if i in ('object','string') and a=='A':self.assertEqual(r['error'],'TypeError')
if __name__=='__main__':unittest.main()
