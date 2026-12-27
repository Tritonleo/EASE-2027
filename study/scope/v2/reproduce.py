"""Use a new private cache, or verify all files of an existing two-repetition run."""
import sys
from pathlib import Path
import argparse
import tempfile
import subprocess
from importlib import metadata
from packaging.requirements import Requirement
from audit import tally
from assets import HERE,write_csv,rows,fetch,unpack,releases
# screen.py makes the parent study utilities importable. Prefer the V2 runner here.
sys.path.insert(0,str(HERE))
import run as replay
assert Path(replay.__file__).resolve()==HERE/'run.py'
import lineage
import extract
import expand
import xresults
import repair
import fine
import coverage_x1

def reproduce(cache,report,reuse):
    if not reuse: cache.mkdir(parents=True,exist_ok=False)
    else: assert cache.is_dir()
    if not reuse: fetch(cache,True)
    for r in releases():
        root=unpack(cache,r)
        dist,=metadata.distributions(path=[str(root)])
        assert dist.version==r['version']
        for spec in dist.requires or []:
            req=Requirement(spec)
            if not req.marker or req.marker.evaluate():
                assert metadata.version(req.name) in req.specifier,spec
    lineage.main(cache,report)
    extract.main(cache,report)
    for phase,stem,expected in [('official','off',21),('personal','per',42)]:
        for trial in (1,2):
            path=cache/(stem+str(trial))
            if not reuse: replay.execute(cache,path,phase)
            fs=list(path.glob('*.json'))
            assert len(fs)==expected
            for f in fs: assert f.read_bytes()==(HERE/phase/f.name).read_bytes(),f.name
    for name,data in tally().items(): write_csv(report/name,data)
    out=report/'x1'
    out.mkdir()
    for phase,stem in [('official','xoff'),('personal','xper')]:
        for trial in (1,2):
            if not reuse: expand.run(cache,cache/(stem+str(trial)),phase)
    xresults.run(cache,out)
    for trial in (1,2):
        fixed,patches=repair.audit(cache,trial)
        for filename,items in [('repair.csv',fixed),('patched-hashes.csv',patches)]:
            write_csv(out/filename,items)
            assert (out/filename).read_bytes()==(HERE/'x1'/filename).read_bytes()
    if reuse:
        fine.prepare(cache,out)
        fine.analyze(cache,out)
    else:
        subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'fine.py'),str(cache),str(out)],check=True)
    write_csv(out/'sampling.csv',coverage_x1.build(out))
    files=list(report.rglob('*.csv'))
    assert set(f.name for f in out.glob('*.csv'))==set(f.name for f in (HERE/'x1').glob('*.csv'))
    for f in files:
        archived=HERE/f.relative_to(report)
        assert f.read_bytes()==archived.read_bytes(),f.name
    subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'test_v2.py')],check=True)
    print('Matched two main runs of 63 files and',len(files),'CSV tables.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('cache',type=Path)
    parser.add_argument('--reuse',action='store_true')
    a=parser.parse_args()
    if not __debug__: raise RuntimeError('Assertions must be enabled')
    with tempfile.TemporaryDirectory() as tmp:
        reproduce(a.cache.resolve(),Path(tmp),a.reuse)
