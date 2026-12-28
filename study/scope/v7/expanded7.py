"""Sensitivity to file cap and pinned patch version, U and E only."""
from replay7 import *

def expanded(cache,r):
    k=r['id'];d=store(cache,k)
    row=next(x for x in rows(HERE/'pairs.csv') if x['id']==k)
    a,b=[tree(d,row[t]) for t in ('parent','merge')]
    old,v=[x['typescript'] for x in rows(HERE/'locks.csv') if x['id']==k]
    assert old=='4.3.5' and v in ('4.4.2','4.4.3')
    inputs=[dict(id=k,path=n,old_oid=a[n],new_oid=b.get(n,'')) for n in sorted(a) if source(n)]
    oids=[f[p] for f in inputs for p in ('old_oid','new_oid') if f[p]]
    ensure(d,r['repo'],oids)
    result=run_files(cache,inputs,read(d,oids),v)
    return dict(ts=v,**summarize(k,result)),result

def expand(cache,out):
    work=[r for r in jobs() if r['id'][0] in 'UE']
    result=parallel(work,lambda r:expanded(cache,r),2)
    assert len(result)==len(work)
    write(out/'expanded.csv',[x[0] for x in result])
    write(out/'expanded-sites.csv',[r for x in result for r in x[1]])

if __name__=='__main__':
    expand(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
