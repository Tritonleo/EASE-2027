"""Offline audits. No downloaded compiler or repository access required."""
import unittest
from rebuild8 import *

def table(n):
    return rows(HERE/(n+'.csv'))

def both(n):
    return table(n)+table('extra-'+n)

def row(n,**kwargs):
    matches=[x for x in table(n) if all(x[k]==str(v) for k,v in kwargs.items())]
    assert len(matches)==1,(n,kwargs)
    return matches[0]

class Tests(unittest.TestCase):
    def test_pre_anchor(self):
        self.assertTrue(matches('Upgrade typescript from 4.3.4 to 4.3.5'))
        self.assertFalse(matches('typescript@4.3.5-beta'))
        self.assertFalse(matches('typescript@4.3.50'))
        frame=table('frame')
        self.assertEqual(len(frame),400)
        pool=[{k:v for k,v in x.items() if k not in ('state','id')} for x in frame]
        self.assertEqual(list(assign(pool)),frame)
        self.assertEqual(len({r['sha'] for r in table('selected')}),52)
        self.assertEqual(len({r['repository_id'] for r in both('selected')}),104)
        self.assertTrue(all(x['date']<'2021-08-26' for x in both('selected')))
        counts=Counter(x['sha'] for x in frame)
        self.assertEqual([x['sha'] for x in table('extra-selected')],
            [x['sha'] for x in frame if x['state']=='cap' and counts[x['sha']]==1][:40])

    def test_pin(self):
        yarn={'yarn.lock':b'typescript@^4.3.0:\n  version "4.3.5"\n\ntypescript@~4.9.0:\n  version "4.9.2"\n'}
        npm={'package-lock.json':b'{"packages":{"node_modules/typescript":{"version":"4.5.2"}}}'}
        self.assertEqual(pin('^4.3.0',yarn),('4.3.5','ok'))
        self.assertEqual(pin('^4.3.0',npm),('4.5.2','ok'))
        self.assertEqual(pin('~4.3.0',npm)[1],'conflict')
        self.assertEqual(pin('^4.3.0',{**yarn,**npm})[1],'multiple')
        self.assertEqual(pin('4.3.5',yarn)[1],'yarn_ambiguous')

    def test_fixed_selection(self):
        for p,cap in [('',16),('extra-',12)]:
            self.assertEqual([x['id'] for x in unique(table(p+'screen'),cap=cap)],
                            [x['id'] for x in table(p+'baseline')])
        self.assertEqual(Counter(x['group'] for x in table('baseline')),dict(exposed=6,unexposed=7,incomplete=3))
        self.assertEqual(Counter(x['group'] for x in table('extra-baseline')),dict(exposed=4,unexposed=8))

    def test_compilation_boundary(self):
        paths={(x['id'],x['path']) for x in both('inventory') if x['compiled']=='1'}
        for r in both('bindings'):
            self.assertIn((r['id'],r['path']),paths)
        for r in both('baseline'):
            self.assertEqual(int(r['compiled']),sum(k==r['id'] for k,n in paths))
            self.assertEqual(int(r['bare']),sum(x['id']==r['id'] and x['kind']=='bare' for x in both('bindings')))

    def test_crossings(self):
        self.assertTrue(crossing('4.3.5','4.4.2'))
        self.assertFalse(crossing('4.2.5','4.4.2'))
        self.assertFalse(crossing('4.3.5','4.4.0-rc'))
        for p,n in [('',8),('extra-',7)]:
            history=table(p+'history')
            self.assertEqual(sum(r['status']=='ok' for r in history),n)
            for r in history:
                if r['status']!='ok':continue
                changes=[x for x in table(p+'versions') if x['id']==r['id']]
                self.assertEqual(changes[-1]['sha'],r['upgrade'])
                self.assertEqual(changes[-2]['ts'],r['old_ts'])
                self.assertTrue(crossing(r['old_ts'],r['new_ts']))
                self.assertTrue(BEGIN<=stamp(r['when'])<END)
                self.assertEqual((r['before_strict'],r['after_strict']),('true','true'))

    def test_moves_and_edits(self):
        def item(sig,kind='bare'):
            return dict(kind=kind,order=0,line=2,signature=sig)
        a,b=item('a'),item('b')
        self.assertEqual(compare({'m':[a]},{'n':[a]})[0]['reason'],'same_elsewhere')
        self.assertEqual(compare({'m':[a]},{'m':[b]})[0]['reason'],'no_growth')
        self.assertEqual(compare({'m':[item('a','any')]},{'m':[a]}),[])
        self.assertEqual(compare({'m':[a]},{'m':[a,b]})[0]['reason'],'candidate')
        self.assertEqual(compare({'m':[a]},{'n':[b]})[0]['reason'],'concurrent_loss')

    def test_insertions(self):
        v=dict(path='x.ts',signature='s',kind='bare',end=8)
        self.assertEqual(locate([v],[v,dict(v,end=16)]),({'x.ts':[8]},0))
        self.assertEqual(locate([v],[dict(v,path='new.ts')]),({},1))
        self.assertEqual(locate([dict(v,kind='any')],[v]),({},0))

    def test_first_position(self):
        for p in ('','extra-'):
            frozen=table(p+'frozen')
            scoring=table(p+'positions')
            self.assertEqual([(x['sha'],x['path'],x['line']) for x in frozen],
                             [(x['sha'],x['path'],x['line']) for x in scoring])
            self.assertEqual(scoring[0]['primary'],'1')
            self.assertEqual(sum(int(x['primary']) for x in scoring),1)
        self.assertEqual(len(both('positions')),7)
        self.assertEqual(len({x['id'] for x in both('positions')}),2)

    def test_nulls(self):
        for r in both('results'):
            self.assertEqual(r['same_types'],'1')
            self.assertEqual(r['both_zero'],'1')
            if r['positions']=='0':
                self.assertEqual(r['first_2571_diff'],'')
            else:self.assertEqual(r['first_2571_diff'],'0')
        self.assertEqual({r['id'] for r in both('results') if int(r['default2571'])},{'P016','P076'})

    def test_window_duplicates(self):
        fp=table('fingerprints')
        self.assertEqual(sum(int(x['commits'])-1 for x in fp),2354)
        self.assertEqual(len({x['fingerprint'] for x in fp}),14)
        self.assertEqual(row('fingerprints',id='P040')['fingerprint'],row('fingerprints',id='P085')['fingerprint'])
        self.assertEqual(sum(int(x['commits'])-1 for x in fp if x['id']!='P085'),2324)

    def test_references(self):
        self.assertEqual(sum(int(x['uses']) for x in table('uses')),1)
        self.assertEqual(sum(int(x['assertions']) for x in table('uses')),1)
        for x in table('uses'):
            self.assertEqual((x['G'],x['L'],x['observed']),('any','unknown','unknown'))
            self.assertEqual(x['G_codes'],x['L_codes'])
        self.assertEqual(row('assertion',arm='L')['synthetic_codes'],'2571')
        self.assertEqual(row('assertion',arm='G')['synthetic_codes'],'')

    def test_real_dependencies(self):
        for phase,sites in [('parent','5'),('upgrade','0')]:
            self.assertEqual(row('context',phase=phase,id='P076',condition='with_types')['sites'],sites)
            self.assertEqual(row('context',phase=phase,id='P016')['sites'],sites)
        self.assertEqual(row('context',phase='upgrade',id='P076',condition='original')['sites'],'1')
        self.assertFalse(any(x['bad_syntax']!='0' or x['unavailable']!='0' for x in both('coverage')))

    def test_positive_and_negative(self):
        self.assertEqual(len(table('controls')),70)
        for r in table('controls'):
            self.assertEqual(r['old_type'],'any')
            self.assertEqual(int(r['ts2571']),int(r['example']=='direct' and r['arm']=='L'))

    def test_followup(self):
        self.assertEqual(Counter(r['status'] for r in table('later')),dict(exact=9,uncertain=1))
        self.assertEqual(row('later',status='uncertain')['origin'],'115')
        self.assertEqual(row('later',status='uncertain')['index'],'116')
        known={(x['id'],x['index'],x['path'],x['line']) for x in both('positions')}
        for r in table('later'):
            self.assertIn((r['id'],r['origin'],r['path'],r['first_line']),known)
            self.assertGreater(int(r['index']),int(r['origin']))

if __name__=='__main__':
    unittest.main()
