"""Reproduce eligibility and crossing selection from the frozen old frame."""
from frame11 import *

def screen_one(cache,r):
    try:return fetch_old(cache,r,VERSIONS)
    except (OSError,subprocess.TimeoutExpired) as exc:
        print('old unavailable',r['id'],type(exc).__name__,flush=True)
        return dict(id=r['id'],repo=r['repo'],sha=r['sha'],files='',package='',lock='',config='',
            spec='',version='',strict='',local='',status='unavailable')

def screen(cache,out):
    jobs=rows(V11/'selected.csv')
    done=checked(jobs,lambda r:screen_one(cache,r),8)
    write(out/'screen.csv',done)
    print(Counter(x['status'] for x in done),flush=True)

def baseline11(cache,out):
    jobs=[x for x in rows(out/'screen.csv') if x['status']=='eligible']
    data=checked(jobs,lambda r:classify_old(cache,r),4)
    write(out/'baseline.csv',[a for a,b,c in data])
    dump(out,'old-uses',[x for a,b,c in data for x in c],['id','path','order'])
    print(Counter(a['group'] for a,b,c in data),flush=True)

def trace11(cache,out):
    jobs=[r for r in rows(out/'baseline.csv') if r['group'] in ('read','unused')]
    f=V11/'history.csv'
    pins={x['id']:x['tip'] for x in rows(f)} if f.exists() else {}
    data=checked(jobs,lambda r:trace_one(cache,r,pins.get(r['id'])),5)
    dump(out,'history',[a for a,b,c in data],['id','status'])
    dump(out,'versions',[x for a,b,c in data for x in b],['id','sha','ts'])
    dump(out,'merges',[c for a,b,c in data if c],['id','status'])
    print(Counter(a['status'] for a,b,c in data))

def identity(cache,out):
    seen={}
    for f in ('prior','identity'):
        for x in rows(V10/(f+'.csv')):seen.setdefault(x['fingerprint'],x['id'])
    result=[]
    for x in rows(out/'history.csv'):
        if x['status']!='ok':continue
        d=bare(cache,x['id'],'window')
        m=tree(d,x['parent'])
        tag=fp(m)
        result.append(dict(id=x['id'],parent=x['parent'],fingerprint=tag,representative=seen.setdefault(tag,x['id'])))
    dump(out,'identity',result,['id','parent','fingerprint','representative'])

if __name__=='__main__':
    phase=sys.argv[2:] or ['screen','baseline','trace','identity']
    for task in phase:
        {'screen':screen,'baseline':baseline11,'trace':trace11,'identity':identity}[task](Path(sys.argv[1]),V11)
