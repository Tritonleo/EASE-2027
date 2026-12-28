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

if __name__=='__main__':unittest.main(verbosity=2)
