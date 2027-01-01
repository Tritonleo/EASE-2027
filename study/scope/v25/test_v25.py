"""Test the offline checker on disposable copies. No third-party code is run."""
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import csv
import io
import json
import shutil
import sys
import unittest

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import score


class Checks(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder=Path(d.name)
        for p in ROOT.iterdir():
            if p.is_file() and p.suffix in {'.json','.jsonl','.csv','.diff','.ts','.txt','.mjs','.md'}:
                shutil.copyfile(p,self.folder/p.name)
        self.enterContext(patch.object(score,'V',self.folder))
        self.enterContext(patch.object(sys,'argv',['score.py']))
        self.enterContext(redirect_stdout(io.StringIO()))

    def audit(self):
        score.evidence()
        g=score.compare()
        score.states(g)
        score.backcheck(g)

    def table(self,name,rows):
        with (self.folder/name).open('w',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(rows)

    def refresh(self,name):
        # Simulate a recording error made consistently in both runs.
        rows=score.read(self.folder/'replication.csv')
        r,=[r for r in rows if r['file']==name]
        path=self.folder/name
        r.update(bytes=path.stat().st_size,trial1=score.digest(path),trial2=score.digest(path))
        self.table('replication.csv',rows)
        score.evidence()

    def test_export_matches_archive(self):
        names=['pairs.csv','metrics.csv','policies.csv','backcheck.csv']
        for name in names:
            (self.folder/name).write_bytes(b'')
        with patch.object(sys,'argv',['score.py','--export']):
            self.audit()
        for name in names:
            self.assertEqual((ROOT/name).read_bytes(),(self.folder/name).read_bytes())
        self.audit()

    def test_mismatched_repeat_digest(self):
        name='replication.csv'
        rows=score.read(self.folder/name)
        rows[0]['trial2']='0'*64
        self.table(name,rows)
        with self.assertRaises(AssertionError):
            score.evidence()

    def test_incorrect_cause_despite_same_list(self):
        name='state.csv'
        states=score.read(self.folder/name)
        for r in states:
            if r['input']=='null' and r['arm']=='A':
                self.assertEqual(r['after'],'KEEP')
                r['error']='AbortError'
        self.table(name,states)
        self.refresh(name)
        g=score.compare()
        with self.assertRaises(AssertionError):
            score.states(g)

    def test_missing_reason_despite_rejection(self):
        name='observations.jsonl'
        path=self.folder/name
        rows=score.log(path)
        for r in rows:
            if r['arm']=='F1' and r['trial']=='null':
                self.assertEqual(r['callback'],'rejected')
                r['out']['sameReason']=False
        path.write_bytes(b''.join((json.dumps(r)+'\n').encode() for r in rows))
        self.refresh(name)
        with self.assertRaises(AssertionError):
            score.compare()

    def test_unjustified_policy(self):
        name='policies.csv'
        rows=score.read(self.folder/name)
        f,=[r for r in rows if r['arm']=='F1']
        f['transparent_and_keep']='1'
        self.table(name,rows)
        g=score.compare()
        with self.assertRaisesRegex(AssertionError,'policies.csv'):
            score.states(g)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    unittest.main()
