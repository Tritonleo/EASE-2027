"""Detect new positions in source history without computing type or diagnostic outcomes."""
from trail8 import *

def scan_index(cache,d,r,targets):
    # An entry is a (suffix, blob) pair. Never pass repository paths to the host file system.
    keys=sorted(targets)
    ensure(d,r['repo'],{h for ext,h in keys})
    index={}
    for j in range(0,len(keys),160):
        batch=keys[j:j+160]
        blobs=read(d,[h for ext,h in batch])
        payload={}
        for ext,h in batch:
            name=h+ext
            if len(blobs[h])>LIMIT:index[name]=dict(syntax=-1,items=[]);continue
            try:text=blobs[h].decode('utf-8-sig')
            except UnicodeDecodeError:index[name]=dict(syntax=-2,items=[]);continue
            if 'catch' not in text:index[name]=dict(syntax=0,items=[]);continue
            payload[name]=text
        if payload:index.update(node(cache,r['new_ts'],payload,mode='scan'))
    return index

def ext(n):
    return '.tsx' if n.endswith('.tsx') else '.ts'

def compare(before,after):
    previous={a['signature'] for seq in before.values() for a in seq}
    removed=Counter(a['signature'] for seq in before.values() for a in seq)
    removed.subtract(a['signature'] for seq in after.values() for a in seq)
    losses=sum(max(0,n) for n in removed.values())
    output=[]
    for n,items in sorted(after.items()):
        left=before.get(n,[])
        if items==left:continue
        count=lambda seq:sum(x['kind']!='none' for x in seq)
        for x in items:
            if x['kind']!='bare' or x['signature'] in {a['signature'] for a in left}:continue
            if count(items)<=count(left):reason='no_growth'
            elif x['signature'] in previous:reason='same_elsewhere'
            elif losses:reason='concurrent_loss'
            else:reason='candidate'
            output.append(dict(path=n,order=x['order'],line=x['line'],signature=x['signature'],
                before=count(left),after=count(items),losses=losses,reason=reason))
    return output

def window(cache,r):
    d=bare(cache,r['id'],'window')
    timeseries=times(d)
    i=[h for t,h in timeseries].index(r['upgrade'])
    return d,timeseries[i:i+int(r['steps'])+1]

def discover(cache,r):
    d,seq=window(cache,r)
    chain=[h for t,h in seq]
    delta=diffs(d,chain)
    m=tree(d,chain[0])
    keys={(ext(n),h) for n,h in m.items() if source8(n)}
    keys.update((ext(n),b) for entry in delta.values() for n,(a,b) in entry.items() if b and source8(n))
    index=scan_index(cache,d,r,keys)
    def getitems():
        return {n:index[h+ext(n)]['items'] for n,h in m.items() if source8(n) and index[h+ext(n)]['items']}
    old=getitems()
    result=[];touched=0
    for j,(t,h) in enumerate(seq[1:],1):
        changes=delta.get(h,{})
        apply(m,changes)
        if not any(source8(n) for n in changes):continue
        touched+=1
        current=getitems()
        for a in compare(old,current):
            result.append(dict(id=r['id'],index=j,sha=h,parent=seq[j-1][1],date=utc(t),
                               days=(t-seq[0][0])//86400,**a))
        old=current
    assert m==tree(d,chain[-1])
    report=dict(id=r['id'],steps=r['steps'],ts_changes=touched,source_blobs=len(keys),
        unavailable=sum(x['syntax']<0 for x in index.values()),bad_syntax=sum(x['syntax']>0 for x in index.values()),
        edits=len(result),potential=sum(x['reason'] in ('candidate','concurrent_loss') for x in result))
    return report,result

def run_discovery(cache,out,prefix=''):
    work=[r for r in rows(HERE/(prefix+'history.csv')) if r['status']=='ok']
    result=parallel(work,lambda r:discover(cache,r),2)
    assert len(work)==len(result)
    dump(out,prefix+'coverage',[p[0] for p in result],['id','steps'])
    dump(out,prefix+'candidates',[r for p in result for r in p[1]],
         ['id','index','sha','parent','date','days','path','order','line','signature','before','after','losses','reason'])
    print('projects',len(result),'potential',sum(p[0]['potential'] for p in result))

if __name__=='__main__':
    run_discovery(Path(sys.argv[1]),HERE,sys.argv[2] if len(sys.argv)>2 else '')
