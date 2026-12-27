"""Offline audit. Python standard library only, no Git remotes or formatter packages."""
from frame import HERE,assign,digest,rows,versions
from score5 import summarize,windows,matched,strict
from timeline import stamp
from cohort import classify
from collections import Counter
import unittest

def data(name):return rows(HERE/(name+'.csv'))
def total(t,key):return sum(int(r[key]) for r in t)
def texts(table):return [{k:str(v) for k,v in r.items()} for r in table]

class Audit(unittest.TestCase):
    def test_selection(self):
        self.assertEqual(versions('update Prettier v2.8.8 to 3.0.2'),('2.8.8','3.0.2'))
        for t in ['prettier 12.8.4 3.0.0','prettier 2.0.0 to 3.0.1-beta','3.0.0 to 2.0.0 prettier']:
            self.assertEqual(versions(t),('',''))
        frame=data('frame')
        self.assertEqual(len(frame),400)
        self.assertEqual(sum(bool(x['before']) for x in frame),249)
        for r in frame:
            self.assertEqual(r['rank'],digest(f"v5|{r['repo']}|{r['number']}".encode()))
        self.assertEqual(list(assign(frame)),frame)
        chosen=[r for r in frame if r['id']]
        self.assertEqual(chosen,data('selected'))
        self.assertEqual(Counter(r['month'] for r in chosen),dict.fromkeys(['8','9','10','11'],10))
        self.assertEqual(len({r['repository_id'] for r in data('anchors')}),40)

    def test_anchors(self):
        for a,b,c in zip(data('selected'),data('anchors'),data('parents'),strict=True):
            self.assertEqual((a['id'],a['merged'],a['repo'],a['number']),(b['id'],b['merged'],b['repo'],b['number']))
            self.assertEqual((b['id'],b['sha'],b['base_hint']==c['parent']),(c['id'],c['merge'],c['base_matches']=='1'))
        self.assertEqual(total(data('parents'),'base_matches'),18)

    def test_origin(self):
        t=data('origin')
        self.assertEqual(Counter(r['opener_type'] for r in t),{'Bot':39,'User':1})
        keep={r['id'] for r in data('summary')}
        self.assertEqual({r['id'] for r in t if r['id'] in keep and r['opener_type']=='Bot'},keep)
        self.assertEqual(len(keep),21)
        self.assertEqual([(r['id'],r['group']) for r in t],[(r['id'],r['group']) for r in data('cohort')])

    def test_cohort(self):
        t=data('cohort')
        for r in t:
            a,b=[{k[len(prefix):]:v for k,v in r.items() if k.startswith(prefix)} for prefix in ('old_','new_')]
            self.assertEqual(classify(a,b),r['group'])
        self.assertEqual(Counter(r['group'] for r in t),dict(both_unset=9,previous_es5=3,other_value=9,
            unverified=3,not_transition=3,no_root=3,config_unknown=8,nested_conflict=2))
        self.assertEqual((total(t,'eligible'),total(t,'unchanged')),(556,543))

    def test_formatted(self):
        t=data('files')
        self.assertEqual(len(t),556)
        for r,x in zip(t,data('inputs'),strict=True):
            self.assertEqual([r[k] for k in ('id','path','source','merged')],[x[k] for k in ('id','path','old_oid','merged_oid')])
            self.assertFalse(r['error'] or r['extra_error'])
            self.assertEqual(strict(r),int(r['strict']))
            if r['group']=='both_unset':
                self.assertEqual(r['actual'],r['drop'])
                self.assertEqual(int(r['cli_old']),int(r['old']!=r['source']))
                self.assertEqual(int(r['cli_new']),int(r['actual']!=r['source']))
        self.assertEqual(texts(summarize(t)),data('summary'))
        self.assertEqual([total(data('summary'),k) for k in ('changed','changed_matches','cli_files','strict')],[13,9,281,36])

    def test_branches(self):
        for name,seq in [('branches','sequence'),('alternate','alternate-sequence')]:
            for r in data(name):
                follow=[x for x in data(seq) if x['id']==r['id']]
                self.assertEqual(len(follow),int(r['in_window'] or 0))
                self.assertEqual([int(x['step']) for x in follow],list(range(1,len(follow)+1)))
                times=[stamp(x['available']) for x in follow]
                self.assertEqual(times,sorted(times))
        self.assertEqual(total(data('branches'),'found'),20)
        self.assertEqual(len(data('sequence')),1227)

    def test_censoring(self):
        events=data('events')
        self.assertEqual(total(events,'change'),0)
        start={r['id']:stamp(r['merged']) for r in data('anchors')}
        for r in data('windows'):
            if r['state']=='branch_unavailable':
                self.assertEqual((r['id'],r['arm']),('M08-07','primary'))
                continue
            history=[x for x in events if x['id']==r['id'] and x['arm']==r['arm']]
            end=start[r['id']]+int(r['days'])*86400
            self.assertLessEqual(stamp(r['time']),end)
            stop=history[-1]
            if stop['stop'] and stamp(stop['time'])<=end:
                self.assertEqual((r['state'],r['step'],r['options']),(stop['stop'],stop['step'],''))
            else:
                self.assertIn(r['state'],['observed','no_activity'])
                self.assertEqual(history[0]['options'],r['options'])
        main=[r for r in data('windows') if r['arm']=='primary' and r['days']=='30']
        self.assertEqual(Counter(r['state'] for r in main),dict(observed=12,no_activity=2,
                      version_changed=5,version_unknown=1,branch_unavailable=1))

    def test_matched(self):
        self.assertEqual(texts(windows(HERE,data('files'))),data('window-scores'))
        self.assertEqual(texts(matched(HERE,data('files'))),data('matched'))
        panel=[r for r in data('matched') if r['arm']=='primary' and r['days']=='30']
        keys=['n','merge_pin','merge_drop','end_pin','end_drop']
        self.assertEqual([total(panel,k) for k in keys],[21,16,5,2,19])
        rest=[r for r in panel if r['id']!='M11-01']
        self.assertEqual([total(rest,k) for k in keys],[7,2,5,2,5])

    def test_first_edits(self):
        raw={(r['id'],r['path']):r for r in data('files') if r['strict']=='1'}
        events=data('first-edit')
        self.assertEqual(set(raw),{(r['id'],r['path']) for r in events})
        self.assertEqual(Counter(r['status'] for r in events),dict(later=14,at_merge=5,censored=6,
                    branch_unavailable=9,no_edit=2))
        edited=data('edits')
        self.assertEqual(len(edited),28)
        self.assertEqual(sum(int(r['count'] or 0) for r in edited),62)
        for x in events:
            if not x['commit']:continue
            f=raw[x['id'],x['path']]
            self.assertEqual(x['oid'],f['drop'])
            p,=[r for r in edited if r['after']==x['commit'] and r['path']==x['path']]
            self.assertEqual((p['comma_only'],p['original'],p['merged'],p['all_drift']),('1',f['source'],x['oid'],'0'))
            self.assertEqual(int(x['seconds']),84832 if x['status']=='later' else 0)

if __name__=='__main__':unittest.main(verbosity=2)
