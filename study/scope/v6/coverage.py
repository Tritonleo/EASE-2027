"""Distinguish an empty calendar window from a truncated first-parent chain."""
from history6 import HERE,rows,write,parallel,directory,heads,parent_ids,git,fetch,START,STOP,utc
from pathlib import Path
import sys

def check(cache,r):
    d=directory(cache,r['id'])
    seq=heads(d)
    start=seq[-1][0]
    boundary=''
    if seq[0][0]<START:
        status='tip_before_window'
    elif start<START:
        status='spans_interval'
    else:
        parents=parent_ids(d,seq[-1][1])
        if not parents:status='root_after_window'
        else:
            h=parents[0]
            if not (d/'refs/study/boundary').exists():
                fetch(d,r['repo'],'--depth=1',h+':refs/study/boundary')
            boundary=h
            start=int(git(d,'log','--no-walk','--format=%ct',h).strip())
            status='spans_interval' if start<START else 'unknown_gap'
    return dict(id=r['id'],oldest=utc(start),checked_parent=boundary,tip=utc(seq[0][0]),evidence=status)

def main(cache,out):
    selected={r['id']:r for r in rows(HERE/'selected.csv')}
    jobs=[selected[r['id']] for r in rows(HERE/'history.csv') if r['status']=='no_activity']
    table=parallel(jobs,lambda r:check(cache,r),workers=3)
    assert len(table)==len(jobs)
    write(out/'coverage.csv',table)

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
