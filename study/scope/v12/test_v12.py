"""Offline checks. No client fetch, npm, Node or external package needed."""
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from collections import Counter
import base64,hashlib
from cohort12 import *
from context12 import scripts,inclusion,quality
from evaluate12 import key,labels,score,group_sites,RULES,cross_project,robustness
from declarations10 import verified_tarball
from alternatives12 import replace_spans
from controls12 import EXAMPLES

def data(name):
    return rows(V12/(name+'.csv'))

def strings(items):
    return [{k:str(v) for k,v in r.items()} for r in items]

def only(name,**want):
    return [x for x in data(name) if all(x[k]==v for k,v in want.items())]

class Tests(unittest.TestCase):
    def test_frame(self):
        self.assertEqual(data('selected'),sampled())
        self.assertEqual(len({r['repository_id'] for r in sampled()}),145)
        self.assertTrue({r['repository_id'] for r in sampled()}.isdisjoint(
            r['repository_id'] for r in rows(V11/'selected.csv')))
        self.assertEqual([(x['id'],x['sha']) for x in sampled()],[(x['id'],x['sha']) for x in data('screen')])
        self.assertEqual({x['id'] for x in only('screen',status='eligible')},{x['id'] for x in data('baseline')})
        self.assertEqual({x['id'] for x in data('baseline') if x['group'] in ('read','unused')},
                         {x['id'] for x in data('history')})

    def test_anchors(self):
        seen=previous()
        for r in data('identity'):
            self.assertEqual(seen.setdefault(r['fingerprint'],r['id']),r['representative'])
        self.assertEqual(len(projects(V12)),18)
        self.assertEqual({r['id'] for r in projects(V12)},{r['id'] for r in data('counts')})
        for r in projects(V12):
            self.assertNotIn('after_local',r)
            self.assertEqual(r['reversals'],'0')
            self.assertTrue(crossing(r['old_ts'],r['new_ts']))
            self.assertTrue(all(x['parent']==r['parent'] for x in only('forecast',id=r['id'])))

    def test_tar_integrity(self):
        url='https://example.invalid/fixture.tgz'
        blob=b'good'
        sri='sha512-'+base64.b64encode(hashlib.sha512(blob).digest()).decode()
        with TemporaryDirectory() as temp:
            root=Path(temp);p=root/'npm'/(digest(url.encode())+'.tgz')
            p.parent.mkdir();p.write_bytes(b'bad')
            def fetch(url,path):
                path.write_bytes(blob)
                return blob
            with patch('declarations10.get',side_effect=fetch) as call:
                for _ in range(2):self.assertEqual(verified_tarball(root,url,sri),blob)
                call.assert_called_once()
                self.assertEqual(p.read_bytes(),blob)
                with self.assertRaises(ValueError):verified_tarball(root,url,sri+'wrong')
                self.assertEqual(p.read_bytes(),blob)

    def test_paired(self):
        sites=data('forecast')
        self.assertEqual(len(sites),len({key(x) for x in sites}))
        details={(key(x),x['arm']):x for x in data('details')}
        extra={key(x):x for x in data('node-sites')}
        self.assertEqual(len(details),3*len(sites))
        self.assertEqual(len(sites),len(extra))
        for x in sites:
            for arm in ('R','D','P'):
                row=details[key(x),arm]
                self.assertEqual(x[arm],str(int(row['strict']!=row['global_codes'])))
            a=extra[key(x)]
            self.assertEqual(x['D'],a['before'])
            self.assertEqual(a['after'],str(int(a['strict']!=a['global_codes'])))
            for orig,new in [('strict','old_strict'),('global_codes','old_global')]:
                self.assertEqual(details[key(x),'D'][orig],a[new])
        self.assertEqual([x['id'] for x in sites if x['R']!=x['D']],['P693'])

    def test_node(self):
        root={x['id']:x for x in data('node-roots')}
        self.assertEqual(Counter(x['state'] for x in root.values()),dict(restored=14,undeclared=3,unresolved_pin=1))
        for x in data('node-sites'):
            r=root[x['id']]
            self.assertEqual(x['state'],r['state'])
            if x['state']=='restored':self.assertTrue(r['integrity'].startswith('sha512-'))
            else:self.assertEqual((x['old_strict'],x['old_global']),(x['strict'],x['global_codes']))
            self.assertEqual(x['before'],x['after'])
        self.assertEqual(sum((x['old_strict'],x['old_global'])!=(x['strict'],x['global_codes'])
                             for x in data('node-sites')),17)

    def test_commands(self):
        def parse(s):return scripts({'scripts':{'build':s}})
        self.assertEqual(parse('tsc -watch -p ./')[0],'root')
        self.assertEqual(parse('tsc -p lib --noEmit')[1][0][-1],'lib/tsconfig.json')
        self.assertEqual(parse('tsc && tsc --project "./tsconfig.b.json"')[0],'multiple')
        for s in ('tsc -p ../x','tsc -p "$TS"','tsc --version','tsc src.ts','cd app && tsc','tsc -p'):
            self.assertEqual(parse(s)[0],'unresolved')
        for s in ('echo tsc','tsc-watch','npm run build'):
            self.assertEqual(parse(s)[0],'no_tsc')
        self.assertEqual([inclusion(a) for a in ([],['0'],['0',''],['','1'])],['unknown','out','unknown','in'])
        self.assertEqual(quality({'status':'ok','configErrors':'5083'}),'config_errors')

    def test_coverage(self):
        context=data('context')
        self.assertEqual({key(x) for x in context},{key(x) for x in data('forecast')})
        for x in context:
            bits=[a['included'] for a in data('inclusion') if key(a)==key(x)]
            self.assertEqual(inclusion(bits),x['scope'])
            self.assertEqual(x['direct_return'],str(int(any(key(y)==key(x) for y in data('returns')))))
        self.assertEqual(Counter(x['scope'] for x in context),dict(unknown=10,**{'in':116}))
        self.assertEqual(len(data('returns')),0)
        self.assertEqual({x['id'] for x in only('context',scope='unknown')},{'P601','P609','P674'})

    def test_synthetic(self):
        self.assertEqual({x['ts'] for x in data('controls')},{x['new_ts'] for x in projects(V12)})
        for x in data('controls'):
            _,_,direct,buffer,code=EXAMPLES[x['example']]
            self.assertEqual((int(x['direct']),int(x['buffer']),x['aug_strict']),(direct,buffer,code))
            self.assertEqual(x['aug_global'],'')
            self.assertEqual(x['raw_strict']!=x['raw_global'],x['example'] in ('concrete','literal'))

    def test_followup(self):
        windows=data('windows')
        self.assertEqual(sum(int(x['followup']) for x in windows),168)
        self.assertEqual(sum(int(x['updates']) for x in windows),len(data('edits')))
        self.assertEqual([r['id'] for r in windows if not int(r['full'])],['P648'])
        self.assertTrue(all(0<=int(x['elapsed'])<=30*86400 for x in data('edits')))
        self.assertEqual(Counter(x['id'] for x in only('labels',day30='')),dict(P648=16,P655=2))
        self.assertEqual(Counter(x['elapsed'] for x in only('labels',day30='1')),{'0':26,'2202':16})
        self.assertEqual(strings(labels(V12)),data('labels'))

    def test_scores(self):
        for row in data('results'):
            sample=data('labels' if row['group']=='sites' else 'signatures')
            for k,v in score(sample,row['target'],row['rule']).items():self.assertEqual(str(v),row[k])
        r,=only('results',group='sites',target='day30',rule='N')
        self.assertEqual(tuple(int(r[k]) for k in ('tp','fp','fn','tn','unknown')),(40,1,2,65,18))
        self.assertEqual((r['precision_projects'],r['recall_projects']),('8','8'))

    def test_signatures(self):
        groups=group_sites(data('labels'),RULES)
        self.assertEqual(len(groups),107)
        self.assertFalse(any(r['mixed'] for r in groups))
        self.assertEqual(strings(cross_project(data('labels'))),data('cross-project'))
        self.assertEqual(len({r['signature'] for r in only('cross-project',mixed='1')}),1)

    def test_actions(self):
        hits=only('labels',day30='1',N='1')
        self.assertEqual(Counter(x['actions'] for x in hits),
                         dict(any=12,as_error=21,as_axios_and_error=3,as_string=2,guard=2))
        for x in hits:self.assertEqual(x['first_any'],str(int(x['actions']=='any')))

    def test_concentration(self):
        self.assertEqual(strings(robustness(data('labels'),V12)),data('robustness'))
        for r in only('leave-one-out',group='sites',rule='N'):
            points=[x for x in data('labels') if x['id']!=r['omitted']]
            for k,v in score(points,'day30','N').items():self.assertEqual(str(v),r[k])

    def test_utf16(self):
        self.assertEqual(replace_spans('甲😀BC',[(3,4,b'Q\x00'),(4,5,b'')]),'甲😀Q')
        with self.assertRaises(AssertionError):replace_spans('abc',[(1,3,b''),(0,2,b'')])

    def test_replay_coverage(self):
        edits=only('labels',day30='1')
        for arm in ('actual','undo','selected','all'):
            groups=only('replay-groups',arm=arm)
            self.assertEqual(Counter((x['id'],x['sha']) for x in groups),
                             Counter({(x['id'],x['sha']) for x in edits}))
            self.assertEqual(Counter((key(x),x['sha']) for x in only('replay-sites',arm=arm)),
                             Counter((key(x),x['sha']) for x in edits))
            self.assertEqual(sum(int(x['sites']) for x in groups),42)

    def test_alternatives(self):
        actual={x['sha']:x for x in only('replay-groups',arm='actual')}
        for x in data('replay-groups'):
            ref=actual[x['sha']]
            self.assertEqual(int(x['same_messages']),int(x['diagnostics']==ref['diagnostics']))
            self.assertEqual(int(x['different_js']),len(only('replay-js',sha=x['sha'],arm=x['arm'])))
            self.assertEqual(x['javascript']==ref['javascript'],x['different_js']=='0')
            if x['arm'] in ('selected','all'):
                self.assertEqual(x['same_messages'],'1')
                self.assertEqual(x['different_js']=='1',x['id'] in ('P622','P743'))
        for x in only('replay-sites',arm='undo'):self.assertEqual(x['N']=='1',x['same_codes']=='0')
        self.assertEqual(len(only('replay-sites',arm='selected',same_type='0')),30)

if __name__=='__main__':unittest.main()
