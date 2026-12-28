"""Index historical bindings, with no diagnostic computation. Reuse the same maps in replay."""
from inputs9 import *

def bindings(cache,r,srcs,d):
    keys=sorted(srcs)
    ensure(d,r['repo'],{h for suffix,h in keys})
    index={}
    for i in range(0,len(keys),350):
        part=keys[i:i+350];blobs=read(d,[h for suffix,h in part])
        payload={}
        for suffix,h in part:
            name=h+suffix
            data=blobs[h]
            if len(data)>LIMIT:index[name]=dict(items=[],syntax=-1);continue
            try:text=data.decode('utf-8-sig')
            except UnicodeDecodeError:index[name]=dict(items=[],syntax=-2);continue
            if 'catch' not in text:index[name]=dict(items=[],syntax=0);continue
            payload[name]=text
        if payload:
            conf='{"compilerOptions":{"noLib":true,"noResolve":true,"strict":true,"jsx":"preserve"}}'
            result=node(cache,r['new_ts'],dict(payload,**{'tsconfig.json':conf}),mode='references')
            assert set(result['files'])==set(payload)
            index.update(result['files'])
    return index

def match(old,current):
    left=set(old);right=set(current);matches={}
    def pass_once(keys,label):
        a=defaultdict(list);b=defaultdict(list)
        for ids,items,buckets in [(left,old,a),(right,current,b)]:
            for j in ids:
                values=tuple(items[j][key] for key in keys)
                if label=='weak' and (not items[j]['scope'] or items[j]['kind']!='bare'):continue
                buckets[values].append(j)
        for key,lst in a.items():
            if len(lst)!=1 or len(b.get(key,[]))!=1:continue
            x=lst[0];y=b[key][0]
            matches[y]=(x,label)
            left.remove(x);right.remove(y)
    # Carry unchanged blobs by order, including repeated identical handlers.
    for j in sorted(left&right):
        if old[j]['oid']==current[j]['oid']:
            matches[j]=(j,'unchanged');left.remove(j);right.remove(j)
    for keys,label in [
        (('path','scope','tryHash','signature'),'both'),
        (('path','scope','tryHash'),'try'),
        (('path','scope','signature'),'handler'),
        (('path','tryHash','signature'),'both_path'),
        (('path','tryHash'),'try_path'),
        (('path','signature'),'handler_path'),
        (('tryHash','signature'),'move'),
        (('path','scope'),'weak')]:
        pass_once(keys,label)
    return matches,left,right

def walk(cache,r):
    d,seq=window(cache,r)
    chain=[r['parent']]+[h for t,h in seq]
    delta=diffs(d,chain);m=tree(d,chain[0])
    sources={(ext(n),h) for n,h in m.items() if source8(n)}
    sources.update((ext(n),b) for changes in delta.values() for n,(a,b) in changes.items() if b and source8(n))
    units=bindings(cache,r,sources,d)
    overview=dict(id=r['id'],versions=len(sources),unavailable=sum(x['syntax']<0 for x in units.values()),
        syntax=sum(x['syntax']>0 for x in units.values()))
    old={};stats=Counter()
    for step,h in enumerate(chain,-1):
        changes=delta.get(h,{})
        apply(m,changes)
        if step>0 and not any(source8(n) for n in changes):continue
        current={}
        for n,oid in sorted(m.items()):
            if not source8(n):continue
            u=units[oid+ext(n)]
            for x in u['items']:
                current[n,x['order']]=dict(x,path=n,oid=oid,syntax=u['syntax'])
        pairs,lost,added=match(old,current)
        losses=[old[j] for j in lost if old[j]['kind']!='none']
        events=[]
        for key,x in sorted(current.items()):
            prev,method=pairs.get(key,(None,'new'))
            a=old.get(prev)
            bare=x['kind']=='bare'
            x.update(origin=a['origin'] if a else step, seen=bool((a and a['seen']) or x['uses']),
                inherited=bool((step==-1 and bare) or (a and a['inherited'] and bare)),
                first_key=a['first_key'] if a else key, uncertain=bool((a and a['uncertain']) or
                    (not a and losses and step>=0) or x['syntax']))
            if step<=0:continue
            stats[method]+=int(method!='unchanged')
            if not bare:continue
            if a and a['kind']!='bare':
                stats['unannotated']+=1
                continue
            first=not a
            read=bool(x['uses'] and not (a and a['seen']))
            if not first and not read:continue
            risk='syntax' if x['syntax'] else ('review' if x['uncertain'] or method=='weak' else 'clear')
            events.append(dict(id=r['id'],step=step,sha=h,previous=chain[step],date=utc(seq[step][0]),
                days=(seq[step][0]-seq[0][0])//86400,path=x['path'],order=x['order'],line=x['line'],
                declaration=int(first),read=int(read),uses=x['uses'],usage='|'.join(x['usage']) or 'unused',
                method=method,origin=x['origin'],source=int(x['inherited']),losses=len(losses),risk=risk,
                signature=x['signature'],raw=x['rawSig']))
        yield step,h,current,events,overview,stats
        old=current
    assert m==tree(d,chain[-1])

def detect(cache,r):
    positions=[];summary={}
    for step,h,current,events,overview,stats in walk(cache,r):
        if step<1:summary['parent' if step==-1 else 'upgrade']=sum(x['kind']=='bare' for x in current.values())
        positions+=events
    return dict(**overview,**summary,moved=stats['move'],weak=stats['weak'],unannotated=stats['unannotated'],
        declarations=sum(x['declaration'] for x in positions),reads=sum(x['read'] for x in positions)),positions

def detect_all(cache,out,prefix):
    work=tracks(prefix)
    table=parallel(work,lambda r:detect(cache,r),2)
    assert len(table)==len(work)
    dump(out,prefix+'coverage',[x for x,y in table],['id','versions'])
    events=[z for x,y in table for z in y]
    dump(out,prefix+'events',events,['id','step','path','order','risk'])
    print('positions',len(events),Counter(x['risk'] for x in events))

if __name__=='__main__':detect_all(Path(sys.argv[1]),ROOT,sys.argv[2] if len(sys.argv)>2 else '')
