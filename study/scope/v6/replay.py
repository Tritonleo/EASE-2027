"""Rebuild public repository evidence using the frozen IDs, PR attribution and tips."""
from registry import HERE
from pathlib import Path
import argparse,os,subprocess,sys,shutil,tempfile
import history6,settings,pair6,track,analysis6,coverage,literal,extended,audit6

def identical(out,files):
    for name in files.split():
        file=name+'.csv'
        if (out/file).read_bytes()!=(HERE/file).read_bytes():raise ValueError('Different: '+file)
    print('Verified',files,flush=True)

def replay(cache,out,skip):
    history6.main(cache,out)
    identical(out,'history transitions manifests')
    coverage.main(cache,out)
    identical(out,'coverage')
    settings.main(cache,out)
    identical(out,'settings')
    pair6.main(cache,out)
    identical(out,'cohort inputs')
    for f in ['package.json','package-lock.json']:
        data=(HERE/f).read_bytes().replace(b'\r\n',b'\n')
        assert data==(cache/f).read_bytes().replace(b'\r\n',b'\n')
    assert (out/'package.json').read_bytes()==(HERE/'package.json').read_bytes().replace(b'\r\n',b'\n')
    track.main(cache,out,skip)
    identical(out,'files endpoints events edits')
    analysis6.main(out,out)
    identical(out,'comparison leave-one')
    dest=out/'literal'
    literal.prepare(cache,dest)
    for f in ('package.json','package-lock.json'):
        data=(literal.B/f).read_bytes().replace(b'\r\n',b'\n')
        assert data==(cache/'b'/f).read_bytes().replace(b'\r\n',b'\n')
        if f=='package.json':assert data==(dest/f).read_bytes()
    identical(out,'literal/cohort literal/inputs')
    literal.run(cache,dest,skip)
    identical(out,'literal/files literal/endpoints literal/events literal/edits')
    extended.main(cache,dest)
    identical(out,'literal/root-history literal/long literal/discussion')
    audit6.main(cache,out)
    identical(out,'cli checked-edits')
    subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'test_v6.py')],check=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('cache',type=Path)
    parser.add_argument('--reuse',action='store_true')
    parser.add_argument('--use-runs',action='store_true')
    args=parser.parse_args()
    if not __debug__ or (args.use_runs and not args.reuse):raise ValueError('Check flags')
    cache=args.cache.resolve()
    if not args.reuse:
        cache.mkdir(parents=True,exist_ok=False)
        for src,dst in ((HERE,cache),(literal.B,cache/'b')):
            dst.mkdir(exist_ok=True)
            for f in ('package.json','package-lock.json'):shutil.copyfile(src/f,dst/f)
            subprocess.run([shutil.which('npm.cmd' if os.name=='nt' else 'npm'),'ci','--ignore-scripts',
                            '--no-audit','--no-fund'],cwd=dst,check=True)
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)
        shutil.copyfile(HERE/'provenance.csv',out/'provenance.csv')
        replay(cache,out,args.use_runs)
