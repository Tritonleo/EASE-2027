"""Retrieve the recorded branch as a sequence of first-parent commits. Stop at 365 days."""
from objects import HERE,git,path,fetch,parallel,tree,rows,write
from datetime import datetime,timezone
from pathlib import Path
import re,sys

def stamp(t):return int(datetime.fromisoformat(t.replace('Z','+00:00')).timestamp())
def utc(s):return datetime.fromtimestamp(s,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def chain(cache,r,target=None,alternative=False):
    k=r['id']
    d=path(cache,k)
    ref='refs/study/sensitivity' if alternative else 'refs/study/follow'
    if not (d/ref).exists():
        branch=r['branch']
        git(d,'check-ref-format','refs/heads/'+branch)
        spec=target or 'refs/heads/'+branch
        if target:assert re.fullmatch('[a-f0-9]{40}',target)
        try:fetch(d,r['repo'],'--shallow-since=2023-07-01T00:00:00Z',spec+':'+ref)
        except OSError as e:
            if "couldn't find remote ref" not in str(e) or target:raise
            return dict(id=k,tip='',found=0,commits='',in_window='',nonmonotonic=''),[]
    head=git(d,'rev-parse',ref).decode().strip()
    if target:assert head==target
    revs=git(d,'rev-list','--first-parent','--timestamp',ref).decode().splitlines()
    items=[(int(t),oid) for t,oid in (line.split() for line in revs)]
    anchor=r['sha']
    earlier=[i for i,x in enumerate(items) if x[1]==anchor]
    if not earlier:
        return dict(id=k,tip=head,found=0,commits='',in_window='',nonmonotonic=''),[]
    start=stamp(r['merged'])
    order=list(reversed(items[:earlier[0]]))
    seen=start
    selected=[]
    inversions=0
    for t,h in order:
        if t<seen:inversions+=1
        seen=max(t,seen)
        if seen>start+365*86400:break
        selected.append(dict(id=k,step=len(selected)+1,commit=h,committed=utc(t),available=utc(seen)))
    return dict(id=k,tip=head,found=1,commits=len(order),in_window=len(selected),nonmonotonic=inversions),selected

def main(cache,out):
    ok={r['id'] for r in rows(HERE/'cohort.csv') if r['group'] in ('previous_es5','both_unset','other_value','new_es5')}
    jobs=[r for r in rows(HERE/'anchors.csv') if r['id'] in ok]
    targets={r['id']:r['tip'] for r in rows(HERE/'branches.csv')} if (HERE/'branches.csv').exists() else {}
    done=parallel(jobs,lambda r:chain(cache,r,targets.get(r['id'])),workers=3)
    if done:
        branches,seq=zip(*done)
        write(out/'branches.csv',branches)
        if any(seq):write(out/'sequence.csv',[r for part in seq for r in part])
        print('Complete',len(done),'of',len(jobs),'anchored',sum(x['found'] for x in branches),'steps',sum(map(len,seq)))
    if len(done)!=len(jobs):raise RuntimeError('Investigate missing refs before interpreting results.')
    # M08-07 lost master. Separately follow main only if the same upgrade lies on its first-parent chain.
    if any(r['id']=='M08-07' and not r['found'] for r in branches):
        item=next(r for r in jobs if r['id']=='M08-07')
        pinned=rows(HERE/'alternate.csv')[0]['tip'] if (HERE/'alternate.csv').exists() else None
        alt,seq=chain(cache,dict(item,branch='main'),pinned,True)
        write(out/'alternate.csv',[dict(**alt,branch='main')])
        if seq:write(out/'alternate-sequence.csv',seq)
        print('Sensitivity only:',alt)

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
