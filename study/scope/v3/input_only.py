"""Post-hoc ablation: ignore all bytes from the # output boundary onward."""
from pathlib import Path
import re
from collections import Counter
import sys
from sensitivity import simulate
from inputs import old_files,fixed,stratify
from distfiles import HERE,rows,write_csv,black_tag

def before(raw):
    if raw is None: return None
    return re.split(rb'(?m)^# output\s*$',raw)[0]

def classify(cache,root):
    edits=rows(root/'edits.csv')
    flags=[]
    a=None
    for row in rows(root/'black.csv'):
        saved=row.copy()
        b=old_files(black_tag(cache,row))
        assert saved==row
        if a is not None:
            for r in edits:
                if r['step']!=row['step']: continue
                left,right=a.get(r['path']),b.get(r['path'])
                assert int(left!=right)==int(r['changed'])
                part='same' if left==right else 'suffix_only' if before(left)==before(right) else (
                     'presence' if left is None or right is None else 'input_side')
                flags.append(dict(step=r['step'],path=r['path'],part=part,
                                  changed=int(before(left)!=before(right))))
        a=b
    return flags

def run(cache,root,out):
    flags=classify(cache,root)
    write_csv(out/'input-side.csv',flags)
    events=rows(root/'changes.csv')
    print('file steps',Counter(x['part'] for x in flags))
    print('events',Counter(x['part'] for x in flags for r in events if
                 (r['step'],r['path'])==(x['step'],x['path'])))
    res=simulate(root,flags)
    write_csv(out/'input-only-sensitivity.csv',res)
    _,old,target=fixed(rows(root/'pool.csv'))
    primary=[]
    for step in sorted({x['step'] for x in flags}):
        changed={r['path'] for r in flags if r['step']==step and r['changed']}
        hits={r['key'] for r in events if r['step']==step and int(r['raw'])}
        for view,items in [('all',old),('chain',target)]:
            keys=stratify(items,changed)[:6]
            primary.append(dict(step=step,view=view,selected=len(keys),raw=len(set(keys)&hits),
                                keys='|'.join(keys)))
    write_csv(out/'input-only-picks.csv',primary)
    print('original seed',sum(r['raw'] for r in primary if r['view']=='all'))
    for v in ('all','chain'):
        group=[r for r in res if r['view']==v]
        print(v,Counter('S' if r['S_raw']>r['C_raw'] else '=' if r['S_raw']==r['C_raw']
                          else 'C' for r in group),sum(x['C_raw'] for x in group)/len(group))

if __name__=='__main__':
    run(Path(sys.argv[1]),HERE,Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
