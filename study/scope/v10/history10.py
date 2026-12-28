"""Version eligibility only. The later setting and all implementation changes are hidden."""
from cohort10 import *

def trace_one(cache,r,pin):
    def attempt(anchor):
        history,audit=trace(cache,anchor,pin,anchor_ts=anchor['version'],since='2021-05-01')
        history.pop('after_local')
        return history,audit
    h,versions=attempt(r)
    merged=None
    if h['status']=='off_first_parent':
        merged=rescue(cache,h)
        if merged['status']=='ok':
            h,versions=attempt(dict(r,sha=merged['merge'],version=merged['version']))
    h['origin']='merged' if merged else 'main'
    return h,versions,merged

def history10(cache,out):
    jobs=[r for r in rows(out/'baseline.csv') if r['group'] in ('read','unused')]
    f=V10/'history.csv'
    pins={x['id']:x['tip'] for x in rows(f)} if f.exists() else {}
    data=checked(jobs,lambda r:trace_one(cache,r,pins.get(r['id'])),4)
    dump(out,'history',[a for a,b,c in data],['id','status'])
    dump(out,'versions',[x for a,b,c in data for x in b],['id','sha','ts'])
    dump(out,'merges',[c for a,b,c in data if c],['id','status'])
    print(Counter(a['status'] for a,b,c in data))

if __name__=='__main__':
    history10(Path(sys.argv[1]),V10)
