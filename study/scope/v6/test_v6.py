"""Local audit, standard library only."""
import sys,unittest,json
from collections import Counter
from registry import HERE,previous,rows
from packages import category,rank,repo
from select6 import select
from history6 import manifest,START,STOP,stamp
from track import group

def table(n):return rows(HERE/(n+'.csv'))

class Audit(unittest.TestCase):
    def test_cutoff(self):
        p={'repository':'git+https://github.com/test/example.git','devDependencies':{'prettier':'^2.8.8'}}
        d={'time':{'1.0.0':'2023-07-04T23:59:59Z','1.0.1':'2023-07-05T00:00:00Z',
                   '2.0.0-alpha':'2023-07-04T23:59:59Z'},'versions':{'1.0.0':p}}
        r=category(d)
        self.assertEqual((r['version'],r['repo'],r['status']),('1.0.0','test/example','candidate'))
        self.assertEqual(repo({'repository':{'url':'user/project','directory':'sub/library'}})[0],'subdir')
        self.assertEqual(repo({'repository':'https://other.org/user/project'})[0],'not_github')
        self.assertEqual(manifest(json.dumps(p).encode()),('','^2.8.8'))
        self.assertEqual(manifest(b'not JSON')[1],'invalid')

    def test_package_order(self):
        t=table('packages')
        self.assertEqual(len(t),512)
        self.assertEqual(len({r['name'] for r in t}),512)
        self.assertEqual([r['rank'] for r in t],sorted(rank(r['name']) for r in t))
        self.assertEqual(Counter(r['status'] for r in t),dict(no_prettier=447,candidate=53,
                          other_declaration=11,not_github=1))
        self.assertTrue(all(r['date']<'2023-07-05' for r in t))

    def test_ids(self):
        old=table('excluded')
        self.assertEqual(len(old),len(previous()))
        self.assertEqual(list(select(table('packages'),old,table('identities'))),table('pool'))
        subset=[r for r in table('pool') if r['reason']=='selected']
        self.assertEqual(subset,table('selected'))
        ids={r['repository_id'] for r in subset}
        self.assertEqual(len(ids),len(subset))
        self.assertFalse(ids & {r['repository_id'] for r in old})
        self.assertNotIn('',ids)
        self.assertLessEqual(len(ids),32)

    def test_modes(self):
        r=dict(original='x',old_actual='x',old_def='x',old_es5='x',new_es5='x',old_all='y',
               new_all='y',new_def='y',commas='1',error='')
        self.assertEqual(group(r),'sensitive')
        self.assertEqual(group(dict(r,old_all='z')),'other')
        self.assertEqual(group(dict(r,old_all='x',new_all='x',new_def='x',commas='0')),'control')
        self.assertEqual(group(dict(r,error='SyntaxError')),'error')
        self.assertEqual(group(dict(r,commas='0')),'other')

    def test_transitions(self):
        h=table('history')
        self.assertEqual([r['id'] for r in h],[r['id'] for r in table('selected')])
        for x in h:
            hits=[r for r in table('transitions') if r['id']==x['id']]
            self.assertEqual(len(hits),int(x['attempts']))
            valid=[r for r in hits if r['state']=='verified']
            self.assertEqual(len(valid),int(x['status']=='verified'))
            if valid:
                r=valid[0]
                self.assertEqual((r['commit'],r['parent']),(x['selected'],x['parent']))
                self.assertTrue(START<=stamp(r['time'])<STOP)
                self.assertEqual((r['old'][0],r['new'][0]),('2','3'))

    def test_coverage(self):
        history=table('history')
        self.assertEqual(Counter(x['status'] for x in history),dict(no_activity=12,verified=9,
            no_transition=7,different_root=2,unverified=2))
        self.assertEqual(sum(int(x['in_window']) for x in history),4055)
        self.assertEqual({x['id'] for x in table('coverage')},{x['id'] for x in history if x['status']=='no_activity'})
        self.assertEqual(Counter(x['evidence'] for x in table('coverage')),dict(tip_before_window=6,spans_interval=6))
        verified={x['selected'] for x in history if x['status']=='verified'}
        self.assertEqual(verified,{x['commit'] for x in table('provenance')})
        self.assertEqual(Counter(x['opener'] for x in table('provenance')),{'Bot':4,'User':1,'':4})

    def test_files(self):
        for prefix,n in [('',80),('literal/',337)]:
            files=table(prefix+'files')
            used=[x for x in table(prefix+'inputs') if x['status']=='used']
            edits=table(prefix+'edits')
            self.assertEqual(len(files),n)
            for x,y,z in zip(files,used,edits,strict=True):
                self.assertEqual((x['id'],x['path'],x['original'],x['merge']),
                                 (y['id'],y['path'],y['old_oid'],y['merged_oid']))
                self.assertEqual((x['id'],x['path'],group(x)),(z['id'],z['path'],z['arm']))
                self.assertFalse(x['error'])
                if z['kind']=='exact_default':
                    self.assertEqual(z['oid'],x['new_def'])
                    self.assertGreater(int(x['commas']),0)
            self.assertEqual(sum(int(x['primary_paths']) for x in table(prefix+'endpoints')),0)

    def test_timeline(self):
        for prefix in ('','literal/'):
            for t in table(prefix+'endpoints'):
                es=[x for x in table(prefix+'events') if x['id']==t['id']]
                self.assertEqual(len(es),int(t['observed_steps'])+1)
                self.assertEqual([int(x['step']) for x in es],list(range(len(es))))
                self.assertFalse(any(x['stop'] for x in es[:-1]))
                self.assertEqual(es[-1]['stop'],t['stop'])
                self.assertTrue(all(0<=int(x['elapsed'])<=30*86400 for x in es))
        e=table('literal/events')
        self.assertEqual(len(e),10)
        self.assertTrue(all(x['setting']=='es5' and x['version']=='3.2.5' for x in e))
        self.assertEqual([r['steps'] for r in table('literal/long')],['9','31','136'])
        self.assertTrue(all(r['setting']=='es5' for r in table('literal/root-history')))

    def test_additional_cases(self):
        primary=table('cohort')
        self.assertFalse(any(x['group']=='new_es5' for x in primary))
        self.assertEqual([x['id'] for x in table('literal/cohort') if x['group']=='new_es5'],['N03'])
        a=table('literal/files')
        self.assertEqual(sum(x['new_es5']==x['merge'] for x in a),335)
        self.assertEqual(sum(x['new_def']==x['merge'] for x in a),258)
        q=[x for x in a if x['arm']=='sensitive' and x['original']==x['merge']]
        self.assertEqual((len(q),sum(int(x['commas']) for x in q)),(73,264))
        self.assertEqual([x['pr_opener'] for x in table('literal/discussion')],['1','0'])
        b=[x for x in table('edits') if x['id']=='N13' and x['kind']=='exact_default']
        self.assertEqual(len(b),5)
        self.assertTrue(all(x['elapsed']=='56' and x['step']=='1' for x in b))
        checks=[x for x in table('checked-edits') if x['id']=='N13' and x['arm']=='sensitive' and x['match_current']=='1']
        self.assertEqual({r['path'] for r in b},{r['path'] for r in checks})
        self.assertEqual(sum(int(x['extra']) for x in checks),14)

    def test_cli_and_summary(self):
        from analysis6 import make
        checks=table('cli')
        self.assertEqual(sum(int(x['count']) for x in checks),1041)
        self.assertTrue(all(x['disagreements']=='0' for x in checks))
        f,l=make(HERE)
        for rows_,file in ((f,'comparison'),(l,'leave-one')):
            self.assertEqual([{k:str(v) for k,v in x.items()} for x in rows_],table(file))
        self.assertEqual(next(x['paired'] for x in l if x['omit']=='N13'),0)

if __name__=='__main__':unittest.main(verbosity=2)
