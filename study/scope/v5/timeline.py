"""Retrieve the recorded branch as a sequence of first-parent commits. Stop at 365 days."""
from objects import HERE,git,path,fetch,parallel,tree,rows,write
from datetime import datetime,timezone
from pathlib import Path
import re,sys

def stamp(t):return int(datetime.fromisoformat(t.replace('Z','+00:00')).timestamp())
def utc(s):return datetime.fromtimestamp(s,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def chain(cache,r,target=None):
    k=r['id']
    d=path(cache,k)
    ref='refs/study/follow'
    if not (d/ref).exists():
        branch=r['branch']
        git(d,'check-ref-format','refs/heads/'+branch)
        spec=target or 'refs/heads/'+branch
        if target:assert re.fullmatch('[a-f0-9]{40}',target)
        fetch(d,r['repo'],'--shallow-since=2023-07-01T00:00:00Z',spec+':'+ref)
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

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
