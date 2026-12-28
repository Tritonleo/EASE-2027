"""Unseal implementations only after both forecasts are frozen. Compare all old sites."""
from forecast10 import *
DAY=86400

def horizon(d,r,days=30):
    seq=times(d)
    i=[h for _,h in seq].index(r['upgrade'])
    assert seq[i-1][1]==r['parent'] and not int(r['reversals'])
    start=seq[i][0]
    return [(t,h) for t,h in seq[i:] if t<=start+days*DAY],int(seq[-1][0]>=start+days*DAY)

def tree_index(cache,r,d,initial,delta):
    keys={(posixpath.splitext(n)[1],h) for n,h in initial.items() if source8(n)}
    keys.update((posixpath.splitext(n)[1],b) for changes in delta.values()
                for n,(a,b) in changes.items() if source8(n) and b)
    ensure(d,r['repo'],[h for e,h in keys])
    index={}
    for i in range(0,len(keys),250):
        chunk=sorted(keys)[i:i+250]
        blobs=read(d,[h for ext,h in chunk])
        payload={}
        for ext,h in chunk:
            if b'catch' not in blobs[h]:
                index[h+ext]=dict(items=[],syntax=0)
                continue
            payload[h+ext]=blobs[h].decode('utf-8-sig')
        if payload:index.update(node(cache,r['new_ts'],payload,mode='scan'))
    assert len(keys)==len(index)
    return index

def clauses(index,m):
    result={}
    for path,oid in sorted(m.items()):
        if not source8(path):continue
        unit=index[oid+posixpath.splitext(path)[1]]
        for a in unit['items']:
            result[path,a['order']]=dict(a,path=path,oid=oid,syntax=unit['syntax'])
    return result

def changed(a,b):
    return b is None or (a['kind'],a['signature'])!=(b['kind'],b['signature'])

def track(cache,r,sites,days=30):
    k=r['id'];d=bare(cache,k,'window')
    seq,full=horizon(d,r,days)
    chain=[r['parent']]+[h for _,h in seq]
    delta=diffs(d,chain);m=tree(d,r['parent'])
    index=tree_index(cache,r,d,m,delta)
    configs={h for n,h in m.items() if isconfig(n)}
    configs.update(b for changes in delta.values() for n,(a,b) in changes.items() if b and isconfig(n))
    ensure(d,r['repo'],configs)
    parsed=parse(cache,read(d,configs))
    old=clauses(index,m)
    origins={(x['path'],int(x['order'])):x for x in sites if k==x['id']}
    for j,x in origins.items():
        a=old[j]
        assert a['kind']=='bare' and a['line']==int(x['line']) and a['oid']==x['oid'] and not a['syntax']
    updates=[];settings=[];moves=0;weak=0
    for step,(t,h) in enumerate(seq):
        changes=delta.get(h,{})
        apply(m,changes)
        if step==0 or any(isconfig(n) for n in changes):
            state=config_state('tsconfig.json',m,parsed)
            settings.append(dict(id=k,step=step,sha=h,elapsed=t-seq[0][0],local=state[0],strict=state[1],flag=state[2],effective=state[3]))
        if not any(source8(n) for n in changes):continue
        current=clauses(index,m)
        pairs,lost,added=match(old,current)
        reverse={a:(b,method) for b,(a,method) in pairs.items()}
        carry={}
        for j,x in sorted(origins.items()):
            a=old[j]
            to,method=reverse.get(j,(None,'lost'))
            b=current.get(to)
            if b is not None:
                carry[to]=x
                assert not b['syntax'],(k,step,b['path'])
                moves+=int(j[0]!=to[0]);weak+=int(method=='weak')
            if not changed(a,b) and method!='weak' and j[0]==to[0]:continue
            updates.append(dict(id=k,path=x['path'],order=x['order'],line=x['line'],step=step,elapsed=t-seq[0][0],
                previous=chain[step],sha=h,method=method,old_path=j[0],old_line=a['line'],old_kind=a['kind'],old_oid=a['oid'],
                new_path=b['path'] if b else '',new_line=b['line'] if b else '',new_kind=b['kind'] if b else '',
                new_oid=b['oid'] if b else '',file_gone=int(j[0] not in m),
                body_changed=int(not b or a['body']!=b['body']),signature_changed=int(not b or a['signature']!=b['signature'])))
        old=current;origins=carry
    assert m==tree(d,chain[-1])
    summary=dict(id=k,upgrade=r['upgrade'],final=seq[-1][1],followup=len(seq)-1,days=(seq[-1][0]-seq[0][0])//DAY,
        full=full,moved=moves,weak=weak,updates=len(updates),versions=len(index),parse_errors=sum(bool(x['syntax']) for x in index.values()))
    return summary,updates,settings

def observed(cache,out):
    # Supply the identity only. None of the rule predictions enters matching.
    sites=[{k:x[k] for k in ('id','path','order','line','oid')} for x in rows(out/'forecast.csv')]
    data=checked(projects(out),lambda r:track(cache,r,sites),3)
    write(out/'windows.csv',[a for a,b,c in data])
    dump(out,'edits',[x for a,b,c in data for x in b],['id','step'])
    write(out/'settings.csv',[x for a,b,c in data for x in c])

if __name__=='__main__':observed(Path(sys.argv[1]),V10)
