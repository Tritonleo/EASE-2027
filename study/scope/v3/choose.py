"""Derive selections only from old input hashes and path-level edit bits."""
from pathlib import Path
import sys
from distfiles import HERE,rows,write_csv,black_tag
from inputs import fixed,stratify,old_files

def select(pool,versions,flags):
    issue,old,target=fixed(pool)
    picks=[]
    for prev,nxt in zip(versions,versions[1:]):
        files={r['path'] for r in flags if r['step']==nxt['step'] and int(r['changed'])}
        for view,items in [('chain',target),('all',old)]:
            size=min(len(issue),len(items))
            groups={'D':issue,'S':stratify(items),'C':stratify(items,files)}
            for arm,order in groups.items():
                for pos,k in enumerate(order[:size],1):
                    picks.append(dict(step=nxt['step'],source=prev['version'],version=nxt['version'],
                                      view=view,arm=arm,position=pos,key=k))
    return picks

def prepare(cache,out):
    pool=rows(HERE/'pool.csv')
    versions=rows(out/'black.csv')
    assert versions[0]==rows(HERE/'black-start.csv')[0]
    files=sorted({r['path'] for r in pool if r['arm']=='old'})
    flags=[]
    prev=None
    for record in versions:
        row=record.copy()
        src=old_files(black_tag(cache,row))
        assert record==row
        if prev is not None:
            for path in files:
                flags.append(dict(step=row['step'],path=path,before=int(path in prev),
                        after=int(path in src),changed=int(prev.get(path)!=src.get(path))))
        prev=src
    write_csv(out/'edits.csv',flags)
    write_csv(out/'picks.csv',select(pool,versions,flags))

if __name__=='__main__':
    prepare(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
