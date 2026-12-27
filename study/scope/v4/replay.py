"""Replay against frozen PRs. Search pages and manual text labels are inputs, not new observations."""
import sys,tempfile,subprocess,shutil,os,json
from pathlib import Path
import argparse
from sample import HERE,write,rows
import trees,profiles,joined,score,lock,cli,stages,history,actions,verify_actions,intervention,longitudinal,decisions

def require_equal(out,name):
    actual=out/name
    if actual.read_bytes()!=(HERE/name).read_bytes():
        raise ValueError('Evidence mismatch: '+name)

def run(cache,out):
    def node(stage,dest,option=''):
        subprocess.run(['node',str(HERE/'probe.cjs'),str(cache),stage,str(dest),option],check=True,timeout=180)
    node('test',cache/'unused')
    for side in ('base','merged'):
        trees.pull(cache,out,side)
        require_equal(out,side+'-trees.csv')
        profiles.prepare(cache,out,side)
        require_equal(out,side+'-profiles.csv')
    joined.prepare(cache,out)
    for stage,stem,opt in [('base','old',''),('base','old-off','noembed'),
                           ('new','new',''),('new','new-off','noembed'),('merged','merged','')]:
        for i in (1,2): node(stage,cache/f'{stem}{i}.json',opt)
    lock.lock(cache,out)
    score.main(cache,out)
    cli.main(cache,out)
    # Manual classifications are fixed. Audit patch hashes without rerunning a live issue search.
    frame={r['id']:r for r in rows(HERE/'action-frame.csv') if r['id']}
    for r in rows(HERE/'action-patches.csv'):
        method,files,sha=actions.diff(cache,frame[r['id']])
        assert sha==r['sha256'] and method==r['mode'] and len(files)==int(r['paths']),r['id']
    shutil.copyfile(HERE/'action-frame.csv',out/'action-frame.csv')
    verify_actions.inspect(cache,out)
    require_equal(out,'action-endpoints.csv')
    intervention.run(cache,out)
    history.collect(cache,out)
    require_equal(out,'path-history.csv')
    history.trace(cache,out)
    stages.fetch(cache,out)
    stages.verify(cache,out)
    longitudinal.run(cache,out)
    write(out/'decisions.csv',decisions.build(out))
    static={'action-frame.csv','action-coding.csv','action-patches.csv','action-queries.csv',
            'frame.csv','history.csv','pairs.csv','queries.csv','package.json','package-lock.json'}
    wanted={p.name for p in HERE.iterdir() if p.suffix in ['.csv','.json']}-static
    assert wanted=={p.name for p in out.iterdir()}-static
    for f in sorted(wanted):require_equal(out,f)
    print('Rebuilt',len(wanted),'evidence files. All match.')
    subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'test_v4.py')],check=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('--reuse',action='store_true',help='Use an existing cache, including installed locked modules')
    args=p.parse_args()
    if not __debug__:raise RuntimeError('Run without -O')
    cache=args.cache.resolve()
    if not args.reuse:
        cache.mkdir(parents=True,exist_ok=False)
        for f in ['package.json','package-lock.json']:shutil.copyfile(HERE/f,cache/f)
        subprocess.run([shutil.which('npm.cmd' if os.name=='nt' else 'npm'),'ci','--ignore-scripts',
                        '--no-audit','--no-fund'],cwd=cache,check=True)
    for f in ['package.json','package-lock.json']:
        assert (cache/f).read_bytes().replace(b'\r\n',b'\n')==(HERE/f).read_bytes().replace(b'\r\n',b'\n')
    with tempfile.TemporaryDirectory() as temp:
        run(cache,Path(temp))
