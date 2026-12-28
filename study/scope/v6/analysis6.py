"""Descriptive counts. One project is one observation, not one observation per file."""
from registry import HERE,rows,write
from collections import Counter
from pathlib import Path
import sys

def make(root):
    cohort=rows(root/'cohort.csv')
    prov={r['id']:r for r in rows(root/'provenance.csv')}
    events=rows(root/'events.csv')
    files=rows(root/'files.csv')
    edits=rows(root/'edits.csv')
    endpoints=rows(root/'endpoints.csv')
    out=[]
    for r in endpoints:
        k=r['id']
        p=prov[k]
        sample=[x for x in files if x['id']==k]
        for arm in ['sensitive','control','other','error']:
            rows_in_arm=[x for x in edits if x['id']==k and x['arm']==arm]
            f=[x for x in sample if x['arm']==arm]
            assert len(f)==len(rows_in_arm)
            c=Counter(x['kind'] for x in rows_in_arm)
            out.append(dict(id=k,opener=p['opener'] or p['status'],group=r['group'],arm=arm,n=len(f),
                old_matches=sum(x['old_actual']==x['original'] for x in f),
                merge_matches=sum(bool(x['merge']) and x['new_actual']==x['merge'] for x in f),
                changed_at_merge=sum(x['original']!=x['merge'] for x in f),
                adopted_at_merge=sum(x['kind']=='exact_default' and x['step']=='0' for x in rows_in_arm),
                adopted_later=sum(x['kind']=='exact_default' and x['step']!='0' for x in rows_in_arm),
                **{reason:c[reason] for reason in ['exact_format','other_edit','missing','censored','no_edit','unscored']}))
    leave=[]
    for drop in ['none']+[r['id'] for r in endpoints]:
        keep=[r for r in endpoints if r['id']!=drop]
        paired={x['id'] for x in out if x['group']=='both_unset' and x['arm']=='sensitive' and x['n'] and x['id']!=drop}
        paired&={x['id'] for x in out if x['arm']=='control' and x['n']}
        leave.append(dict(omit=drop,n=len(keep),new_es5=sum(r['group']=='new_es5' for r in keep),
            switch=sum(bool(int(x['primary_paths'])) for x in keep),paired=len(paired),
            at_merge=sum(x['id'] in paired and x['adopted_at_merge']>0 for x in out),
            later=sum(x['id'] in paired and x['adopted_later']>0 for x in out)))
    return out,leave

def main(root,out):
    a,b=make(root)
    write(out/'comparison.csv',a)
    write(out/'leave-one.csv',b)
    print(b[0])

if __name__=='__main__':main(HERE,HERE)
