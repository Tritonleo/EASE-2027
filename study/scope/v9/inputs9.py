"""Load only source and config blobs for the frozen history. No working trees or scripts."""
from history9 import *

def tracks(prefix):
    return [r for r in rows(ROOT/(prefix+'history.csv')) if r['status']=='ok']

def project(cache,r):
    d,seq=window(cache,r)
    chain=[r['parent']]+[h for t,h in seq]
    delta=diffs(d,chain)
    m=tree(d,chain[0])
    yield -1,d,chain[0],m.copy(),{}
    for i,h in enumerate(chain[1:]):
        diff=delta.get(h,{})
        apply(m,diff)
        yield i,d,h,m.copy(),diff
    assert m==tree(d,chain[-1])

def obtain(cache,r):
    keys=set()
    for i,d,h,m,delta in project(cache,r):
        if i<0:keys.update(oid for n,oid in m.items() if allowed(n))
        else:keys.update(b for n,(_,b) in delta.items() if b and allowed(n))
    ensure(d,r['repo'],keys)
    print(r['id'],len(keys))
    return len(keys)

def prepare(cache,prefix):
    jobs=tracks(prefix)
    results=parallel(jobs,lambda r:obtain(cache,r),3)
    assert len(results)==len(jobs)

if __name__=='__main__':
    prepare(Path(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else '')
