"""Explanatory checks on use, actual snapshot locks and the one observed assertion."""
from score8 import *

def links(cache,r,selected):
    k=r['id'];d=bare(cache,k,'window')
    files,_,base=programs(cache,r,r['parent'])
    old=list(flatten(base))
    result=[];intervention=[]
    for sha,group in groupby(selected,key=lambda x:x['sha']):
        targets=list(group)
        m=tree(d,sha);meta=tracked(m)
        ensure(d,r['repo'],meta.values())
        ts,state=evaluate(meta,read(d,meta.values()))
        assert state=='ok'
        files,omitted,bound=programs(cache,r,sha)
        assert not omitted
        edits,_=locate(old,list(flatten(bound)))
        observed=node(cache,ts,files)
        assert not observed['configErrors'] and observed['local']=='unset' and observed['strict']
        maps={}
        for arm in ('G','L'):
            maps[arm]=keyed(node(cache,ts,files,arm,edits if arm=='L' else None))
        raw=keyed(observed)
        for x in targets:
            pos=(x['path'],int(x['order']))
            a=raw[pos];g=maps['G'][pos];l=maps['L'][pos]
            assert a['line']==int(x['line']) and a['kind']=='bare'
            result.append(dict(id=k,index=x['index'],sha=sha,path=x['path'],line=x['line'],ts=ts,
                source_oid=m[x['path']],lock_oid=next(meta[n] for n in LOCKS if n in meta),uses=a['uses'],
                assertions=a['casts'],observed=a['type'],actual_codes='|'.join(map(str,a['codes'])),
                G=g['type'],L=l['type'],G_codes='|'.join(map(str,g['codes'])),L_codes='|'.join(map(str,l['codes'])),
                delta=int(g['codes']!=l['codes']),unresolved=metrics(observed)['unresolved']))
            if k=='P036' and x['index']=='115':
                n=x['path']
                assert files[n].count('const error = _error as AxiosError;')==1
                variant={**files,n:files[n].replace('const error = _error as AxiosError;','const error = _error;')}
                for arm in ('G','L'):
                    # Rebuild offsets after the in-memory edit.
                    edited=node(cache,ts,variant,mode='boundary')
                    insert,_=locate(old,list(flatten(edited)))
                    test=keyed(node(cache,ts,variant,arm,insert if arm=='L' else None))[pos]
                    intervention.append(dict(id=k,index=x['index'],path=n,ts=ts,arm=arm,
                        real_codes='|'.join(map(str,maps[arm][pos]['codes'])),synthetic_codes='|'.join(map(str,test['codes'])),
                        direct2571=len(test['d2571']),unresolved=metrics(observed)['unresolved']))
    return result,intervention

def actual(cache,r):
    d=bare(cache,r['id'],'window')
    before=tree(d,r['parent']);after=tree(d,r['upgrade'])
    files,omitted=read_files(d,r,after)
    obs=node(cache,r['new_ts'],files)
    assert obs['status']=='ok'
    a=stats(r,0,'observed',obs,omitted,0)
    a['source_edits']=sum(source8(n) and before.get(n)!=after.get(n) for n in set(before)|set(after))
    a['tree_hash']=digest(json.dumps(sorted((n,h) for n,h in after.items() if allowed(n))).encode())
    a['binding_hash']=digest(json.dumps(sorted(x['signature'] for x in flatten(obs))).encode())
    return a

def audit(cache,out):
    work=[r for prefix in ('','extra-') for r in rows(HERE/(prefix+'history.csv')) if r['status']=='ok']
    frozen=[x for p in ('','extra-') for x in rows(HERE/(p+'frozen.csv'))]
    jobs=[r for r in work if any(x['id']==r['id'] for x in frozen)]
    results=parallel(jobs,lambda r:links(cache,r,[x for x in frozen if x['id']==r['id']]),2)
    assert len(results)==len(jobs)
    write(out/'uses.csv',[x for p in results for x in p[0]])
    write(out/'assertion.csv',[x for p in results for x in p[1]])
    data=parallel(work,lambda r:actual(cache,r),2)
    assert len(data)==len(work)
    write(out/'actual.csv',data)

if __name__=='__main__':
    audit(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
