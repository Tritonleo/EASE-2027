"""Rebuild in a temporary folder from the frozen sample, PR metadata and branch end points."""
from frame import HERE,rows,write
from pathlib import Path
import sys,subprocess,shutil,argparse,tempfile,os
import objects,cohort,timeline,follow,score5

def check(out,*names):
    for n in names:
        if (out/n).read_bytes()!=(HERE/n).read_bytes():raise ValueError('Mismatch: '+n)
    print('Verified',*names,flush=True)

def verify(cache,out,skip):
    for f in ['package.json','package-lock.json']:
        if (cache/f).read_bytes().replace(b'\r\n',b'\n')!=(HERE/f).read_bytes().replace(b'\r\n',b'\n'):
            raise ValueError('Tool dependency differs: '+f)
    objects.main(cache,out)
    check(out,'parents.csv')
    cohort.main(cache,out)
    check(out,'cohort.csv','inputs.csv')
    timeline.main(cache,out)
    check(out,'branches.csv','sequence.csv','alternate.csv','alternate-sequence.csv')
    follow.main(cache,out)
    check(out,'events.csv','windows.csv','window-files.csv')
    if not skip:
        for mode in ('format','extra'):
            for i in (1,2):
                subprocess.run(['node',str(HERE/'format.cjs'),str(cache),str(cache/f'{mode}-{i}.json'),mode],
                               check=True,timeout=900)
    score5.main(cache,out)
    check(out,'files.csv','summary.csv','first-edit.csv','edits.csv','window-scores.csv','matched.csv')
    assert len(list(out.glob('*.csv')))==16
    subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'test_v5.py')],check=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('--reuse',action='store_true')
    p.add_argument('--use-runs',action='store_true',help='Retain two existing runs of each Node mode')
    args=p.parse_args()
    if not __debug__ or (args.use_runs and not args.reuse):raise ValueError('Check flags')
    cache=args.cache.resolve()
    if not args.reuse:
        cache.mkdir(exist_ok=False,parents=True)
        for name in ['package.json','package-lock.json']:shutil.copyfile(HERE/name,cache/name)
        subprocess.run([shutil.which('npm.cmd' if os.name=='nt' else 'npm'),'ci','--ignore-scripts',
                         '--no-audit','--no-fund'],cwd=cache,check=True)
    with tempfile.TemporaryDirectory() as tmp:
        verify(cache,Path(tmp),args.use_runs)
