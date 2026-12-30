"""Offline consistency checks, no client repository or JavaScript runtime needed."""
import json
import unittest
from collections import Counter
from frame20 import D,read,select
from screen20 import order
from run20 import compress,SITES,CASES
from cross20 import summary

def csv(name):
    return read(D/(name+'.csv'))
def log(name):
    return [json.loads(s) for s in (D/(name+'.jsonl')).read_text(encoding='utf8').splitlines()]
def text_rows(rows):
    return [{k:str(v) for k,v in x.items()} for x in rows]

class V20(unittest.TestCase):
    def test_frame(self):
        p=csv('queries');r=csv('frame');samples=csv('selected')
        self.assertEqual(len(p),8)
        self.assertEqual(sum(int(x['returned']) for x in p),len(r))
        self.assertEqual(sum(int(x['incomplete']) for x in p),3)
        self.assertEqual(len(r),614)
        fresh=[{k:v for k,v in x.items() if k not in ('id','status')} for x in r]
        self.assertEqual(list(select(fresh)),r)
        self.assertEqual(samples,[x for x in r if x['id']])
        self.assertEqual(len({x['repo'].lower().split('/')[0] for x in samples}),76)
        self.assertEqual(len(samples),76)
        self.assertEqual(len({x['repository_id'] for x in samples}),76)

    def test_selection(self):
        f=csv('screen');files=csv('files')
        self.assertEqual([x['id'] for x in f],[x['id'] for x in csv('selected')])
        self.assertEqual(Counter(r['status'] for r in f),dict(eligible=43,no_ts=26,no_terms=5,limit=2))
        for r in f:
            subset=[q for q in files if q['id']==r['id']]
            if subset:self.assertEqual(int(r['priority']),1 if any(q['has_catch']=='1' and q['tokens'] for q in subset) else 2)
        picks=order([dict(x,review='') for x in f])
        self.assertEqual([(x['id'],str(x['review'])) for x in picks],[(x['id'],x['review']) for x in csv('review')])
        self.assertEqual({x['id']:int(x['review']) for x in f if x['review']},{x['id']:x['review'] for x in picks})
        self.assertEqual([x['id'] for x in csv('review') if x['decision']=='replayed'],['D015'])

    def test_blob_pairs(self):
        pairs=csv('compare');chosen={x['id'] for x in csv('review')}
        self.assertEqual([(x['id'],x['old'],x['path']) for x in pairs],
                         [(x['id'],x['old'],x['path']) for x in csv('files') if x['id'] in chosen])
        self.assertEqual(Counter(x['status'] for x in pairs),dict(ordered=207,structure=4))
        self.assertEqual(sum(not x['before'].strip('0') for x in pairs),4)
        def blobs(k):return [(x['old'],x['path'],x['before'],x['after']) for x in pairs if x['id']==k]
        self.assertEqual(blobs('D057'),blobs('D058'))
        self.assertEqual(blobs('D060'),blobs('D062'))
        source={x['ref']:x['blob'] for x in csv('sources') if x['path']=='src/utils/fetch.ts'}
        self.assertEqual(blobs('D015'),[('src/utils/fetch.ts','src/utils/fetch.ts',source['H'],source['A'])])

    def test_lock_and_build(self):
        pos=csv('positions')
        self.assertEqual([x['site'] for x in pos],SITES+['buildPath'])
        self.assertEqual([x['new_line'] for x in pos],['64','81','94','107','119'])
        pkgs=csv('packages')
        versions={x['ref']:x['version'] for x in pkgs if x['path']=='node_modules/typescript'}
        self.assertEqual(versions,dict(A='4.4.2',H='4.3.5'))
        self.assertEqual(Counter(x['ref'] for x in pkgs if x['installed']=='1'),dict(A=788,H=827))
        a={x['arm']:x for x in csv('build')}
        self.assertEqual(len(a),10)
        for key,x in a.items():
            self.assertEqual(x['ts'],versions['H' if key=='H' else 'A'])
            self.assertEqual((x['js_count'],x['declaration_count']),('53','53'))
            if key.startswith('U'):
                self.assertEqual(x['messages'],'1')
                self.assertRegex(x['diagnostics'],r'fetch\.ts\(\d+,\d+\): error TS2571')
                self.assertEqual(x['js'],a['S'+key[1]]['js'])
            else:self.assertEqual((x['exit'],x['diagnostics']),('0','[]'))
            if key in ('A','H'):
                self.assertEqual((x['tracked_js_lf'],x['tracked_dts_lf']),('1','1'))
            if key.startswith('S'):
                self.assertNotEqual(x['target_js'],a['A']['target_js'])
                self.assertEqual(x['declarations']==a['A']['declarations'],key!='S2')

    def test_main(self):
        raw=log('observations')
        self.assertEqual(len(raw),130)
        self.assertEqual(text_rows(compress(raw)),csv('pairs'))
        for x in csv('pairs'):
            diff=x['input'] in ('string','object')
            self.assertEqual(x['same_SH'],'1')
            self.assertEqual(int(x['diverge']),int(diff))
            if diff:
                self.assertEqual((x['A'],x['S'],x['A_value'],x['S_reason']),('fulfilled','rejected','undefined','1'))
        for x in raw:
            if x['entry']=='native' and x['input'] in ('string','object'):
                self.assertTrue(x['out']['sameReason'] and not x['out']['error'])

    def test_engines(self):
        raw=log('cross')
        self.assertEqual(len(raw),168)
        self.assertEqual(text_rows(summary(raw)),csv('cross'))
        for x in csv('cross'):
            self.assertEqual((x['stable'],x['same_SH']),('1','1'))
            self.assertEqual(x['alias']=='0',x['engine']=='deno')
            yes='object' in x['input'] or ('string' in x['input'] and x['engine']!='node18')
            self.assertEqual(x['diverge']=='1',yes)
            if yes:self.assertEqual((x['A'],x['S'],x['native_reason']),('fulfilled','rejected','1'))
            if x['engine']=='node18' and 'string' in x['input']:self.assertEqual(x['native_error'],'TypeError')
        primary=[x for x in log('observations') if x['entry'] in ('native','fetchJSON')]
        rerun=[{k:v for k,v in x.items() if k!='engine'} for x in raw if x['engine']=='node26' and x['input'] in CASES]
        self.assertCountEqual(primary,rerun)

if __name__=='__main__':unittest.main()
