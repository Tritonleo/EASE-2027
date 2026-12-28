"""Static, root-only descriptive evidence, including declarations without resolvable locks."""
from history6 import HERE,rows,write,directory,read,ensure,git,parallel
from profiles import measure
from cohort import config_name
from pathlib import Path
import sys

def inspect(cache,r):
    d=directory(cache,r['id'])
    maps=[]
    for oid in (r['parent'],r['commit']):
        m={}
        for item in git(d,'ls-tree','-z',oid).split(b'\0'):
            if not item:continue
            attr,name=item.split(b'\t',1)
            mode,typ,h=attr.split()
            n=name.decode()
            if mode in (b'100644',b'100755') and config_name(n):m[n]=h.decode()
        maps.append(m)
    ids={h for m in maps for h in m.values()}
    ensure(d,r['repo'],ids)
    data=read(d,ids)
    (d0,c0,v0,o0),(d1,c1,v1,o1)=[measure({n:data[h] for n,h in m.items()}) for m in maps]
    assert d0==r['old_dep'] and d1==r['new_dep']
    action='unknown' if 'unknown' in (v0,v1) else 'same' if v0==v1 else 'new_es5' if v1=='es5' else 'other'
    return dict(id=r['id'],commit=r['commit'],status=r['state'],old_source=c0,new_source=c1,
                old_setting=v0,new_setting=v1,action=action,
                other_equal=int({k:v for k,v in o0.items() if k!='trailingComma'}==
                                {k:v for k,v in o1.items() if k!='trailingComma'}) if action!='unknown' else '')

def main(cache,out):
    ids={r['id']:r['repo'] for r in rows(HERE/'selected.csv')}
    jobs=[dict(r,repo=ids[r['id']]) for r in rows(HERE/'transitions.csv') if r['state']!='different_root']
    result=parallel(jobs,lambda r:inspect(cache,r),workers=3)
    assert len(result)==len(jobs)
    write(out/'settings.csv',result)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
