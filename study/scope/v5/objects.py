"""Read-only Git plumbing for public snapshots. No checkout, external diff, plugins or customer scripts."""
from frame import HERE,rows,write,digest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
import os,sys,subprocess,re,json,time

def git(base,*args,send=None,limit=100):
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1')
    p=subprocess.run(['git','--no-pager','-C',str(base),'-c','protocol.version=2',
        '-c','core.hooksPath=/dev/null','-c','gc.auto=0','-c','fetch.writeCommitGraph=false',*args],
        input=send,capture_output=True,env=env,timeout=limit)
    if p.returncode:raise OSError(p.stderr.decode('utf8','replace')[:260])
    return p.stdout

def path(cache,k):
    assert re.fullmatch('M(0[89]|1[01])-[01][0-9]',k)
    return cache/'objects'/(k+'.git')

def fetch(d,repo,*args,send=None):
    assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo)
    url=('git@github.com:'+repo+'.git') if os.getenv('V5_SSH')=='1' else 'https://github.com/'+repo+'.git'
    for n in range(2):
        try:
            settings=['-c','fetch.negotiationAlgorithm=noop'] if send else []
            git(d,*settings,'fetch','--quiet','--no-tags','--no-recurse-submodules','--filter=blob:none','--no-write-fetch-head',
                url,*args,send=send,limit=160)
            return
        except (OSError,subprocess.TimeoutExpired):
            if n:raise
            time.sleep(2)

def tree(d,sha):
    results={}
    for line in git(d,'ls-tree','-rz','--full-tree',sha).split(b'\0'):
        if not line:continue
        attr,name=line.split(b'\t',1)
        mode,kind,oid=attr.split()
        if kind==b'blob' and mode in (b'100644',b'100755'):
            results[name.decode('utf8')]=oid.decode()
    return results

def missing(d,oids):
    if not oids:return []
    status=git(d,'cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)',
            send=('\n'.join(oids)+'\n').encode()).decode().splitlines()
    assert len(oids)==len(status)
    return [x.split()[0] for x in status if x.endswith(' missing')]

def ensure(d,repo,oids):
    want=missing(d,sorted(set(oids)))
    for i in range(0,len(want),1500):
        chunk=want[i:i+1500]
        assert all(re.fullmatch('[a-f0-9]{40}',x) for x in chunk)
        fetch(d,repo,'--stdin',send=('\n'.join(chunk)+'\n').encode())
        assert not missing(d,chunk)

def read(d,oids):
    oids=sorted(set(oids))
    if not oids:return {}
    raw=git(d,'cat-file','--batch',send=('\n'.join(oids)+'\n').encode())
    out={}
    pos=0
    for h in oids:
        end=raw.index(b'\n',pos)
        key,kind,size=raw[pos:end].decode().split()
        assert key==h and kind=='blob'
        pos=end+1+int(size)
        out[h]=raw[end+1:pos]
        assert raw[pos:pos+1]==b'\n'
        pos+=1
    assert pos==len(raw)
    return out

def parent(cache,r):
    d=path(cache,r['id'])
    d.mkdir(parents=True,exist_ok=True)
    if not (d/'HEAD').exists():git(d,'init','--quiet','--bare')
    assert re.fullmatch('[a-f0-9]{40}',r['sha'])
    if not (d/'refs/study/upgrade').exists():
        fetch(d,r['repo'],'--depth=2',r['sha']+':refs/study/upgrade')
    assert git(d,'rev-parse','refs/study/upgrade').decode().strip()==r['sha']
    header=git(d,'cat-file','commit',r['sha']).split(b'\n\n',1)[0]
    parents=[x.decode() for x in re.findall(rb'^parent ([0-9a-f]{40})$',header,re.M)]
    base=parents[0]
    maps=[tree(d,x) for x in (base,r['sha'])]
    names=set().union(*maps)
    wanted={k for k in names if '/' not in k and (k in ('package.json','package-lock.json',
          'npm-shrinkwrap.json','yarn.lock','pnpm-lock.yaml','.editorconfig','.prettierignore')
          or k.startswith(('.prettierrc','prettier.config.')))}
    if 'package.json' not in names:wanted=set()
    ensure(d,r['repo'],[m[n] for m in maps for n in wanted if n in m])
    return dict(id=r['id'],parent=base,merge=r['sha'],parents=len(parents),
         base_matches=int(base==r['base_hint']),files_before=len(maps[0]),files_after=len(maps[1]),
         root='|'.join(sorted(wanted)))

def parallel(jobs,fn,workers=4):
    with ThreadPoolExecutor(max_workers=workers) as pool:
        batch={pool.submit(fn,r):r['id'] for r in jobs}
        done={}
        for job in as_completed(batch):
            k=batch[job]
            try:done[k]=job.result();print(k,'ok',flush=True)
            except Exception as exc:print(k,type(exc).__name__,str(exc)[:200],flush=True)
    return [done[r['id']] for r in jobs if r['id'] in done]

def main(cache,out):
    jobs=[r for r in rows(HERE/'anchors.csv') if r['state']=='ok']
    table=parallel(jobs,lambda r:parent(cache,r))
    if table:write(out/'parents.csv',table)
    if len(table)!=len(jobs):raise RuntimeError('Partial collection. Retry before scoring.')

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
