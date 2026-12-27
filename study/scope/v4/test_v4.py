"""Offline audit. No repository downloads, npm modules or third-party Python packages needed."""
from collections import Counter
from itertools import product
from pathlib import Path
import tempfile,json,unittest
from sample import HERE,rows,write,digest
from score import analyze,vote
from decisions import build
from longitudinal import summarize
from intervention import comma_only,residual
from profiles import measure

def read(name):return rows(HERE/(name+'.csv'))

class Audit(unittest.TestCase):
    def table(self,name,data):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/name
            write(f,data)
            self.assertEqual(f.read_bytes(),(HERE/name).read_bytes(),name)

    def test_selection(self):
        frame=read('frame')
        for grp,n in [('old',12),('pr',20)]:
            items=[r for r in frame if r['group']==grp]
            self.assertEqual([x['rank_sha256'] for x in items],
                       sorted(digest(f"v4|{grp}|{x['repo']}|{x['number']}".encode()) for x in items))
            chosen=[r for r in items if r['id']]
            self.assertEqual(len(chosen),n)
            if grp=='pr':self.assertEqual(len(set(r['repo'] for r in chosen)),n)
            else:self.assertTrue(all(r['date']<'2023-07-01' for r in items))
        self.assertEqual(Counter(r['status'] for r in read('base-profiles')),dict(included=9,config=6,version=5))
        base=[r for r in read('clients') if int(r['main'])]
        self.assertEqual(Counter(r['before'] for r in base),dict(unset=5,es5=1,all=2,none=1))
        self.assertTrue(all(r['before']==r['after'] and r['options_equal']=='1' for r in base))
        self.assertEqual(sum(bool(int(r['old_js'])) for r in base),6)

    def test_root_resolution(self):
        plain={'package.json':b'{"devDependencies":{"prettier":"2.8.8"}}'}
        self.assertEqual(measure(plain)[2],'unset')
        self.assertEqual(measure(plain|{'.prettierrc.json':b'{"trailingComma":"es5"}'})[2],'es5')
        for unknown in [{'.prettierrc.js':b''},{'.prettierrc.json':b'{"plugins":["x"]}'},
                        {'package.json':b'{"prettier":"share"}'},
                        {'.prettierrc.json':b'{"trailingComma":"invalid"}'},
                        {'.prettierrc.json':b'{}','.prettierrc':b'{}'}]:
            self.assertEqual(measure(plain|unknown)[2],'unknown')

    def test_b3(self):
        for o,p,u,c in product('abcd',repeat=4):
            if o==p:expected=u
            elif o==u or p==u:expected=p
            else:expected=None
            self.assertEqual(vote(o,p,u,c),'review' if expected is None else 'pass' if c==expected else 'reject')

    def test_metrics(self):
        tables=analyze(HERE)
        for name,items in tables.items(): self.table(name,items)
        files=tables['files.csv']
        self.assertEqual(len(tables['actual.csv']),35)
        self.assertTrue(all(r['state']=='unchanged' and r['actual_field_edits']==0 for r in tables['actual.csv']))
        for scope,n,hits,sites in [('primary',33,6,183),('noembed',34,13,284)]:
            eligible=[r for r in files if r['condition']==scope and r['kind']=='client' and not r['omit']]
            self.assertEqual(len(eligible),n)
            self.assertEqual(sum(r['default_shift'] for r in eligible),hits)
            self.assertEqual(sum(r['sites'] for r in eligible),sites)
            probes=[r for r in files if r['condition']==scope and r['kind']=='probe']
            self.assertEqual(len(probes),36)
            for r in probes:
                self.assertEqual(r['default_shift'],int(r['key'].endswith(('-call','-function'))))
                self.assertEqual(r['simulated'],r['default_shift']*int(r['mode']=='unset'))
        matched=[r for r in tables['sites.csv'] if r['condition']=='primary' and r['kind']=='client' and r['default_shift']]
        self.assertEqual({r['id'] for r in matched},{'P18'})
        self.assertEqual({(r['original'],r['O'],r['P'],r['U'],r['C']) for r in matched},{(0,0,0,1,0)})
        self.assertEqual({(r['B3_keep'],r['B3_drop'],r['B4_keep'],r['B4_drop']) for r in matched},
                         {('reject','pass','pass','reject')})

    def test_cli(self):
        result=read('cli')
        self.assertEqual([int(r['different']) for r in result],[0,0,0,0,2,0])
        names={x['key']:x['path'] for x in read('inputs')}
        selected={names[x['key']] for x in read('files') if x['condition']=='primary' and
                       x['kind']=='client' and x['protected'] and int(x['protected'])}
        self.assertEqual(selected,set(result[4]['paths'].split('|')))

    def test_actions(self):
        self.assertTrue(comma_only('f(a)', 'f(a,)'))
        self.assertFalse(comma_only('f(a)','g(a,)'))
        self.assertFalse(comma_only('f(a)','f(a)'))
        self.assertEqual(len(read('action-frame')),42)
        selected=[x for x in read('action-frame') if x['id']]
        self.assertEqual(len(set(x['repo'] for x in selected)),24)
        self.assertFalse({x['repo'] for x in selected}&{x['repo'] for x in read('pairs')})
        self.assertEqual({x['id'] for x in read('action-coding')},{x['id'] for x in selected})
        t=read('intervention')
        self.assertEqual(len(t),43)
        for r in t:
            self.assertEqual(r['drop'],r['all'])
            self.assertEqual(r['original'],r['keep'])
            self.assertEqual(int(r['exact']),int(r['drop']==r['merged']))
            self.assertEqual(int(r['restored']),int(r['restore']==r['original']))
        self.assertEqual(sum(int(r['exact']) for r in t),41)
        self.assertEqual(sum(int(r['extra_commas'] or 0) for r in t),107)

    def test_timeline(self):
        from history import time
        for x in read('intervals'):
            self.assertEqual(int((time(x['to_utc'])-time(x['from_utc'])).total_seconds()),int(x['seconds']))
        self.assertEqual([int(x['seconds']) for x in read('intervals')],[342,14336])
        for k in ('A05','A22'):
            chain=[r for r in read('milestones') if r['id']==k]
            self.assertEqual(chain[1]['relation'],'direct')
            self.assertEqual([r['resolved'].split('.')[0] for r in chain],['2','3','3','3'])
            self.assertEqual([x['value']=='es5' for x in chain],[False,True,True,False])
            action=next(r for r in read('action-endpoints') if r['id']==k)
            self.assertEqual([r['sha'] for r in chain[2:]],[action['before_commit'],action['after_commit']])
            row=next(r for r in read('path-history') if r['id']==k and r['rank']=='1' and r['path'].endswith('package.json'))
            self.assertEqual(row['parents'],chain[0]['sha'])
        self.assertEqual(read('follow-365')[0]['setting'],'es5')

    def test_residuals(self):
        h=digest(b'f(aa,)')
        self.assertEqual(residual('f(aa)','f(ab,)',h),('aa','ab',1))
        self.assertIsNone(residual('f(aa)','g(ab,)',h))
        self.assertIsNone(residual('f(aa)','f( ab,)',h))
        self.assertIsNone(residual('f(aa)','f(aa,)',h))
        t=read('residuals')
        failed={(r['id'],r['path']) for r in read('intervention') if r['exact']=='0'}
        self.assertEqual({(r['id'],r['path']) for r in t},failed)
        self.assertEqual(sorted(r['remaining_commas'] for r in t),['0','2'])
        self.assertTrue(all((r['old_word'],r['new_word'],r['undo_matches_drop'])==
                            ('foutColumns','fourColumns','1') for r in t))

    def test_all_parent_files(self):
        t=read('parent-files')
        self.assertEqual(len(t),189)
        self.assertTrue(all(r['complete']=='1' and not r['error'] for r in t))
        self.assertEqual(len({(r['id'],r['path']) for r in t}),189)
        self.assertTrue(all(r['old']==r['t0'] and r['pin']==r['t1'] for r in t))
        different=[r for r in t if r['pin']!=r['drop']]
        self.assertEqual(len(different),42)
        switched=[r for r in different if r['pin']==r['t1'] and r['drop']==r['t3']]
        self.assertEqual(Counter(r['id'] for r in switched),dict(A05=26,A22=15))
        self.assertTrue(all(r['actual_commas']=='1' for r in switched))
        self.assertEqual(sum(r['stable']=='1' for r in t),186)
        self.assertEqual(sum(r['drop']==r['t3'] for r in t),187)
        self.assertEqual(sum(r['pin']==r['t3'] for r in t),146)
        self.assertEqual(sum(r['alt']!=r['old'] and r['old_only']=='1' for r in t),42)
        self.assertEqual(sum(r['t3']!=r['t2'] for r in t),43)
        self.table('parent-summary.csv',summarize(t))
        self.table('decisions.csv',build(HERE))
        later={(r['id'],r['path']):r for r in read('intervention')}
        for r in t:
            if r['t2']==r['t3']:continue
            entry=later[r['id'],r['path']]
            self.assertEqual((r['t2'],r['t3']),(entry['original'],entry['merged']))
            self.assertEqual(entry['only_insert_commas'],r['actual_commas'])
            self.assertEqual(r['drop'],entry['drop'])
        self.assertEqual(sum(int(x['exact']) for x in t),38)

if __name__=='__main__':unittest.main(verbosity=2)
