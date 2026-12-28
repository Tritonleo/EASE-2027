"""Collect versions, not diagnostics. Resolve only the direct dependency of each frozen root."""
from admission9 import *

def locks_at(cache,r,entries):
    wanted={int(x['step']) for x in entries}
    if not wanted:return []
    specs={}
    for i,d,h,m,delta in project(cache,r):
        if i in wanted:specs[i]=(h,tracked(m))
    ids={v for h,meta in specs.values() for v in meta.values()}
    ensure(d,r['repo'],ids)
    blobs=read(d,ids)
    result=[]
    for i,(h,meta) in specs.items():
        ts,why=evaluate(meta,blobs)
        result.append(dict(id=r['id'],step=i,sha=h,version=ts,status=why,manifest=meta.get('package.json',''),
            lock='|'.join(meta[n] for n in LOCKS if n in meta)))
    return result

def record(cache,out,prefix):
    work=tracks(prefix)
    raw=rows(ROOT/(prefix+'events.csv'))
    table=parallel(work,lambda r:locks_at(cache,r,[x for x in raw if x['id']==r['id']]),2)
    assert len(work)==len(table)
    data=[x for a in table for x in a]
    dump(out,prefix+'locks',data,['id','step','sha','version','status','manifest','lock'])
    print(Counter(x['version'] for x in data))

if __name__=='__main__':record(Path(sys.argv[1]),ROOT,sys.argv[2] if len(sys.argv)>2 else '')
