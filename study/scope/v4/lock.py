"""Select each arm before the new version is opened. Use the old evidence only."""
import json,sys
from pathlib import Path
from sample import HERE,write,rows

def read_same(cache,stem,out):
    a,b=[(cache/(stem+str(i)+'.json')).read_bytes() for i in [1,2]]
    if a!=b: raise ValueError('non-repeatable '+stem)
    (out/(stem+'.json')).write_bytes(a)
    return json.loads(a)

def issue(obs):
    if any('failure' in y for y in obs): return 'parse'
    if len({y['ast'] for y in obs})!=1:return 'ast'
    if len({tuple(sorted(y['sites'])) for y in obs})!=1:return 'sites'
    return ''

def select(manifest,old):
    picked=[]
    for pid in sorted({r['id'] for r in manifest}):
        keys=[r['key'] for r in manifest if r['id']==pid and r['kind']=='client']
        for arm in ('S','T','F'):
            ordered=keys
            if arm=='T':
                ordered=sorted(keys,key=lambda k:not bool(old[k]['unset'].get('sites')))
            if arm=='F':
                def sensitive(k):
                    x,y=old[k]['es5'],old[k]['all']
                    return not issue([x,y]) and x['sites']!=y['sites']
                ordered=sorted(keys,key=lambda k:not sensitive(k))
            for i,k in enumerate(ordered[:3],1):
                picked.append(dict(id=pid,arm=arm,pos=i,key=k))
    return picked
def lock(cache,out):
    manifest=rows(out/'inputs.csv')
    old=read_same(cache,'old',out)
    other=read_same(cache,'old-off',out)
    assert set(old)==set(other)=={r['key'] for r in manifest}
    write(out/'picks.csv',select(manifest,old))
    for k in old:
        if issue(list(old[k].values())): print(k,issue(list(old[k].values())),issue(list(other[k].values())))
if __name__=='__main__':
    lock(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
