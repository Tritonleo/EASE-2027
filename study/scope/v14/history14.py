"""Read upgrade eligibility only after publishing the old position table."""
from cohort14 import *
from history10 import trace_one
from cohort12 import previous as prior12
from experiment9 import match

def history14(cache,out,late=False):
    work=[dict(x,group='late' if late else 'cast') for x in rows(out/'baseline.csv') if x['state']==('no_cast' if late else 'candidate')]
    frozen=(V14/'late' if late else V14)/'history.csv'
    pins={x['id']:x['tip'] for x in rows(frozen)} if frozen.exists() else {}
    def call(r):return trace_one(cache,r,pins.get(r['id']))
    jobs=checked(work,lambda r:guarded(call,r),3)
    dump(out,'history',[x for x,_,_ in jobs],['id','status','tip'])
    dump(out,'versions',[t for _,a,b in jobs for t in a],['id','index','sha','ts','status'])
    dump(out,'merges',[m for _,a,m in jobs if m],['id','status'])
    print(Counter(x['status'] for x,_,_ in jobs))

def prior14():
    seen=prior12()
    for x in rows(V12/'identity.csv'):seen.setdefault(x['fingerprint'],x['id'])
    return seen

def index(obj,m):
    return {(a['path'],a['order']):dict(a,oid=m[a['path']]) for a in flatten(obj)}

def parent14(cache,out,late=False):
    seen=prior14();summary=[];sites=[];mapping=[]
    if late:
        for row in rows(out.parent/'identity.csv'):seen.setdefault(row['fingerprint'],row['id'])
    for r in rows(out/'history.csv'):
        if r['status']!='ok':continue
        k=r['id'];d=bare(cache,k,'window')
        m=tree(d,r['parent'])
        tag=fp(m);rep=seen.setdefault(tag,k)
        files,omitted=read_files(d,r,m)
        obj=node(cache,r['old_ts'],files,mode='assert14')
        state=('duplicate' if rep!=k else 'incomplete' if omitted or sum(map(source8,m))>1200
              else 'config' if obj['status']!='ok' or not obj['strict'] or obj['configErrors'] or obj['local']!='unset'
              else 'syntax' if metrics(obj)['syntax'] else 'no_cast' if not candidates(obj) else 'candidate')
        summary.append(dict(id=k,parent=r['parent'],fingerprint=tag,representative=rep,state=state,
                            sites=len(candidates(obj)),ts=r['new_ts']))
        if state not in ('candidate','no_cast'):continue
        anchor=next(x for x in rows(out/'baseline.csv') if x['id']==k)
        old=bare(cache,k)
        tm=tree(old,anchor['sha'])
        src,missing=read_files(old,r,tm)
        assert not missing
        a=index(node(cache,anchor['version'],src,mode='assert14'),tm)
        b=index(obj,m)
        pairs,_,_=match(a,b)
        reverse={left:(right,t) for right,(left,t) in pairs.items()}
        for j,x in sorted(a.items()):
            if x['kind']!='bare' or not x['assertions']:continue
            dest,via=reverse.get(j,(None,'lost'));y=b.get(dest)
            mapping.append(dict(id=k,path=j[0],order=j[1],line=x['line'],method=via,
                parent_path=dest[0] if y else '',parent_order=dest[1] if y else '',parent_line=y['line'] if y else '',
                eligible=int(y['kind']=='bare' and bool(y['assertions'])) if y else ''))
        for x in candidates(obj):
            j=(x['path'],x['order']);old_j,via=pairs.get(j,(None,'new'))
            sites.append(dict(id=k,parent=r['parent'],oid=m[j[0]],**point(x),method=via,
                anchor_path=old_j[0] if old_j else '',anchor_line=a[old_j]['line'] if old_j else '',
                old_cast=int(bool(old_j and a[old_j]['kind']=='bare' and a[old_j]['assertions']))))
    dump(out,'identity',summary,['id','parent','fingerprint','representative','state','sites','ts'])
    dump(out,'parent-casts',sites,['id','path','order','line'])
    dump(out,'mapping',mapping,['id','path','order','method'])
    print('retained',len(sites),flush=True)

if __name__=='__main__':
    for phase in sys.argv[2:] or ['trace','parent']:
        {'trace':history14,'parent':parent14}[phase](Path(sys.argv[1]),V14)
