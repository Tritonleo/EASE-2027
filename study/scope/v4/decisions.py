"""Describe which of the two outputs actually matches each commit, not which a user wants."""
from pathlib import Path
import sys
from sample import HERE,rows,write

def build(root):
    files=rows(root/'parent-files.csv')
    stats=[]
    for k in ('A05','A22'):
        for step in ('t1','t3'):
            group=[r for r in files if r['id']==k and r['complete']=='1' and not r['error']]
            same=sum(r['pin']==r['drop']==r[step] for r in group)
            pinned=sum(r['pin']==r[step]!=r['drop'] for r in group)
            follow=sum(r['drop']==r[step]!=r['pin'] for r in group)
            neither=len(group)-same-pinned-follow
            stats.append(dict(id=k,target=step,files=len(group),both=same,only_pin=pinned,only_default=follow,
                neither=neither,match_pin=same+pinned,match_default=same+follow,
                match_current_config=same+(pinned if step=='t1' else follow)))
    return stats

if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    table=build(out)
    write(out/'decisions.csv',table)
    print(*table,sep='\n')
