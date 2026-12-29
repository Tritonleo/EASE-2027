"""Follow every previously adjudicated first change. Client code is never executed."""
from pathlib import Path
import sys,traceback
V13=Path(__file__).resolve().parent
sys.path.insert(0,str(V13.parent/'v12'))
from cohort12 import *
from observed10 import DAY,tree_index,clauses,changed
from evaluate10 import key
from objects import fetch
YEAR=365*DAY
BATCHES=(V12,V11,V10)
# V10's human review and probe.csv recovered two anchors absent from the automatic map.
RECOVERED={('P324','src/shared/repositories/user.repository.ts','20'):'4d81a683a4eb0f5ddfb60232a2684e841626ff19',
           ('P348','zod/src/zod.ts','70'):'00dda2f0f1e26bddf948471fcdf20a52b1618763'}

def frozen():
    items=[]
    for base in BATCHES:
        updates=rows(base/'edits.csv')
        for r in rows(base/'labels.csv'):
            if r['day30']!='1':continue
            e,=[x for x in updates if key(x)==key(r) and x['sha']==r['sha']]
            if not e['new_kind']:
                assert base==V10 and e['method']=='lost'
                oid=RECOVERED[r['id'],r['path'],r['line']]
                assert any(t['stage']=='upgrade' and all(t[n]==r[n] for n in ('id','path','line'))
                           for t in rows(V10/'probe.csv'))
                e=dict(e,new_kind='any',new_path=r['path'],new_line=r['line'],new_oid=oid)
            assert e['new_kind'] in ('bare','any')
            items.append(dict(site=f'L{len(items)+1:03d}',batch=base.name,
                **{k:r[k] for k in ('id','path','order','line','sha','elapsed')},
                action=r['actions'].split('|')[0],step=e['step'],binding=e['new_kind'],recovered=int(e['method']=='lost'),
                start_path=e['new_path'],start_line=e['new_line'],start_oid=e['new_oid']))
    assert len(items)==len({key(x) for x in items})==101
    return items

def histories(out):
    ids={x['id'] for x in rows(out/'anchors.csv')}
    ordered=[dict(x,batch=base.name) for base in BATCHES for x in projects(base) if x['id'] in ids]
    assert len(ordered)==len(ids)
    return {r['id']:r for r in ordered}

def repository(cache,r):
    sibling=cache.parent/r['batch']/'window'/(r['id']+'.git')
    d=sibling if (sibling/'refs/study/window').exists() else bare(cache,r['id'],'window')
    if not (d/'refs/study/window').exists():
        assert re.fullmatch(r'[0-9a-f]{40}',r['tip'])
        fetch(d,r['repo'],'--shallow-since=2021-05-01T00:00:00Z',r['tip']+':refs/study/window')
    return d

def mark(item,prefix):
    return {prefix+'_'+k:item[k] if item else '' for k in
            ('path','line','order','oid','kind','signature','tryHash','scope','syntax')}

def trace13(cache,r,anchors):
    d=repository(cache,r)
    seq=times(d)
    assert seq[-1][1]==r['tip']
    i=[h for t,h in seq].index(r['upgrade'])
    seq=seq[i:]
    assert all(a[0]<=b[0] for a,b in zip(seq,seq[1:]))
    begin=min(int(x['step']) for x in anchors)
    chain=[h for _,h in seq[begin:]]
    delta=diffs(d,chain)
    m=tree(d,chain[0])
    units=tree_index(cache,r,d,m,delta)
    old=clauses(units,m)
    alive={};starts=[];visits=[];events=[]
    fixes={(x['site'],int(x['step'])):x for x in rows(V13/'recover.csv')
           if x['site'] in {a['site'] for a in anchors}}
    used=set()
    def activate(index,cur):
        t,h=seq[index]
        for x in anchors:
            if int(x['step'])!=index:continue
            assert x['sha']==h and int(x['elapsed'])==t-seq[0][0]
            j,=[p for p,a in cur.items() if p[0]==x['start_path'] and str(a['line'])==x['start_line']]
            a=cur[j]
            assert a['kind']==x['binding'] and a['oid']==x['start_oid'] and not a['syntax']
            assert j not in alive
            alive[j]=(x,t)
            starts.append(dict(site=x['site'],id=r['id'],sha=h,ordinal=j[1],signature=a['signature'],
                since=t,tip=r['tip'],seconds=seq[-1][0]-t,full=int(seq[-1][0]-t>=YEAR),
                steps=len(seq)-index-1,year_steps=sum(t1-t<=YEAR for t1,_ in seq[index+1:])))
    activate(begin,old)
    for step in range(begin+1,len(seq)):
        t,h=seq[step]
        changes=delta.get(h,{})
        apply(m,changes)
        if any(source8(n) for n in changes):
            cur=clauses(units,m)
            pairs,lost,added=match(old,cur)
            reverse={a:(b,method) for b,(a,method) in pairs.items()}
            carry={}
            for j,(x,t0) in sorted(alive.items()):
                a=old[j]
                dest,method=reverse.get(j,(None,'lost'))
                token=x['site'],step
                if token in fixes:
                    fix=fixes[token]
                    assert method=='lost' and j in lost
                    dest,=[p for p in added if p[0]==a['path'] and str(cur[p]['line'])==fix['line']]
                    assert cur[dest]['oid']==fix['oid'] and fix['reason']
                    method='reviewed'
                    used.add(token)
                b=cur.get(dest)
                if b and not b['syntax'] and b['kind']==x['binding']:
                    assert dest not in carry
                    carry[dest]=(x,t0)
                if method=='unchanged':continue
                flag=changed(a,b) or a['path']!=b['path'] or method in ('weak','reviewed') or b.get('syntax',0)
                meta=dict(site=x['site'],id=r['id'],step=step,previous=seq[step-1][1],sha=h,
                    age=t-t0,year=int(t-t0<=YEAR),after30=int(t-seq[0][0]>30*DAY),method=method)
                visits.append(dict(**meta,path=a['path'],old=a['line'],new=b['line'] if b else '',
                    review=int(bool(flag))))
                if flag:
                    events.append(dict(**meta,**mark(a,'old'),**mark(b,'new'),file_gone=int(a['path'] not in m)))
            alive=carry
            old=cur
        activate(step,old)
    assert m==tree(d,chain[-1]) and len(starts)==len(anchors)
    assert used==set(fixes)
    report=dict(id=r['id'],batch=r['batch'],repo=r['repo'],ts=r['new_ts'],upgrade=r['upgrade'],tip=r['tip'],
        sites=len(anchors),commits=len(chain)-1,versions=len(units),syntax=sum(bool(u['syntax']) for u in units.values()),
        visits=len(visits),events=len(events),surviving=len(alive))
    return report,starts,visits,events

def guarded(fn,r):
    try:return fn(r)
    except Exception:
        traceback.print_exc()
        raise

def gather(cache,out):
    anchors=frozen()
    write(out/'anchors.csv',anchors)
    jobs=list(histories(out).values())
    def one(r):
        return trace13(cache,r,[x for x in anchors if x['id']==r['id']])
    data=checked(jobs,lambda r:guarded(one,r),4)
    write(out/'windows.csv',[a for a,b,c,d in data])
    for i,name in enumerate(('starts','visits','events'),1):
        dump(out,name,[x for job in data for x in job[i]],['site','id','step'])
    print('sites,visits,events',*[sum(len(j[i]) for j in data) for i in range(1,4)])

if __name__=='__main__':gather(Path(sys.argv[1]),V13)
