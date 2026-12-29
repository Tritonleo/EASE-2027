"""Held-out old anchors. No later implementation or target flag in these tables."""
from pathlib import Path
import sys
V12=Path(__file__).resolve().parent
sys.path.insert(0,str(V12.parent/'v11'))
from cohort11 import *
from fingerprint10 import projects

def sampled():
    return [dict(x,id=f'P{n:03d}') for n,x in enumerate(
        (r for r in rows(V11/'frame.csv') if r['status']=='cap'),601)]

def screen12(cache,out):
    jobs=sampled()
    assert len(jobs)==145
    write(out/'selected.csv',jobs)
    result=checked(jobs,lambda r:screen_one(cache,r),8)
    write(out/'screen.csv',result)
    print(Counter(x['status'] for x in result),flush=True)

def history12(cache,out):
    work=[r for r in rows(out/'baseline.csv') if r['group'] in ('read','unused')]
    frozen=V12/'history.csv'
    pins={x['id']:x['tip'] for x in rows(frozen)} if frozen.exists() else {}
    items=checked(work,lambda r:trace_one(cache,r,pins.get(r['id'])),5)
    write(out/'history.csv',[a for a,b,c in items])
    dump(out,'versions',[x for a,b,c in items for x in b],['id','sha','ts'])
    dump(out,'merges',[c for a,b,c in items if c],['id','status'])
    print(Counter(a['status'] for a,b,c in items),flush=True)

def previous():
    seen={}
    for path in (V10/'prior.csv',V10/'identity.csv',V11/'identity.csv'):
        for x in rows(path):seen.setdefault(x['fingerprint'],x['id'])
    return seen

def identity12(cache,out):
    seen=previous();data=[]
    for x in rows(out/'history.csv'):
        if x['status']!='ok':continue
        d=bare(cache,x['id'],'window')
        tag=fp(tree(d,x['parent']))
        data.append(dict(id=x['id'],parent=x['parent'],fingerprint=tag,representative=seen.setdefault(tag,x['id'])))
    dump(out,'identity',data,['id','parent','fingerprint','representative'])

if __name__=='__main__':
    for phase in sys.argv[2:] or ('screen','baseline','history','identity'):
        {'screen':screen12,'baseline':baseline11,'history':history12,'identity':identity12}[phase](Path(sys.argv[1]),V12)
