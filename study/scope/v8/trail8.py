"""Resolve stable compiler boundaries on anchored first-parent chains without inspecting new catches."""
from base8 import *
from timeline import stamp,utc
BEGIN=stamp('2021-08-26T00:00:00Z')
END=stamp('2022-08-26T00:00:00Z')
CUTOFF='2023-08-25T23:59:59Z'

def target(cache,r,pin):
    k=r['id']
    if pin:return pin
    addr='https://api.github.com/repos/'+r['repo']+'/commits?'+urlencode(dict(until=CUTOFF,per_page=1))
    result=json.loads(get(addr,cache/'cutoff'/(k+'.json')))
    if not result:return ''
    return result[0]['sha']

def times(d):
    raw=git(d,'rev-list','--first-parent','--reverse','--timestamp','refs/study/window').decode()
    return [(int(t),h) for t,h in (line.split() for line in raw.splitlines())]

def metadata(m):
    return {n:h for n,h in m.items() if n in ('package.json',*LOCKS) or isconfig(n)}

def tracked(m):
    return {n:h for n,h in m.items() if n in ('package.json',*LOCKS)}

def apply(m,delta):
    for n,(old,new) in delta.items():
        assert m.get(n,'')==old
        if new:m[n]=new
        else:m.pop(n,None)

def evaluate(meta,blobs):
    spec=version(meta,blobs)
    ts,why=pin(spec,{n:blobs[h] for n,h in meta.items() if n in LOCKS})
    return ts,why

def crossing(before,after):
    return bool(re.fullmatch(r'4\.3\.\d+',before) and re.fullmatch(r'4\.[4-9]\.\d+',after))

def trace(cache,r,fixed=None,anchor_ts='4.3.5',since='2021-06-01'):
    k=r['id'];d=bare(cache,k,'window')
    head=target(cache,r,fixed)
    report=dict(id=k,repo=r['repo'],group=r['group'],base=r['sha'],tip=head,tip_time='',after_base='',
        reversals='',status='',parent='',upgrade='',when='',old_ts='',new_ts='',before_strict='',
        after_strict='',before_local='',after_local='',steps='',activity_days='',beyond='')
    audit=[]
    def done(state):return dict(report,status=state),audit
    if not head:return done('no_head')
    assert re.fullmatch('[0-9a-f]{40}',head)
    if not (d/'refs/study/window').exists():
        fetch(d,r['repo'],'--shallow-since='+since+'T00:00:00Z',head+':refs/study/window')
    seq=times(d)
    assert seq[-1][1]==head
    report['tip_time']=utc(seq[-1][0])
    positions=[i for i,x in enumerate(seq) if x[1]==r['sha']]
    if not positions:return done('off_first_parent')
    seq=seq[positions[0]:]
    report.update(after_base=len(seq)-1,reversals=sum(b[0]<a[0] for a,b in zip(seq,seq[1:])))
    if seq[-1][0]<BEGIN:return done('inactive')
    chain=[h for t,h in seq]
    upto=max(i for i,x in enumerate(seq) if x[0]<END)
    delta=diffs(d,chain[:upto+1])
    m=tree(d,chain[0])
    changes=[(0,tracked(m))]
    for i in range(1,upto+1):
        apply(m,delta.get(chain[i],{}))
        if tracked(m)!=changes[-1][1]:changes.append((i,tracked(m)))
    assert m==tree(d,chain[upto])
    before=''
    ix=None
    for pos in range(0,len(changes),16):
        part=changes[pos:pos+16]
        oids=set(h for _,meta in part for h in meta.values())
        ensure(d,r['repo'],oids);blobs=read(d,oids)
        for i,meta in part:
            ts,why=evaluate(meta,blobs)
            if not i:assert ts==anchor_ts
            audit.append(dict(id=k,index=i,sha=chain[i],utc=utc(seq[i][0]),ts=ts,status=why,
                package=meta.get('package.json',''),lock='|'.join(meta.get(n,'') for n in LOCKS if n in meta)))
            if BEGIN<=seq[i][0]<END and crossing(before,ts):
                ix=i;break
            before=ts
        if ix is not None:break
    if ix is None:return done('no_crossing')
    i=ix;start=seq[i][0];end=start+365*86400
    later=[]
    for when,h in seq[i+1:]:
        if when>end:break
        later.append((when,h))
    report.update(parent=chain[i-1],upgrade=chain[i],when=utc(start),old_ts=before,new_ts=ts,steps=len(later),
                  activity_days=(max([start]+[t for t,_ in later])-start)//86400,beyond=int(seq[-1][0]>end))
    states=[metadata(tree(d,h)) for h in (chain[i-1],chain[i])]
    conf={h for meta in states for n,h in meta.items() if isconfig(n)}
    ensure(d,r['repo'],conf);parsed=parse(cache,read(d,conf))
    for tag,meta in zip(('before','after'),states):
        local,strict,value,_=config_state('tsconfig.json',meta,parsed)
        report[tag+'_strict']=strict;report[tag+'_local']=local
        if tag=='before' and value!='unset':return done('old_setting')
    if report['before_strict']!='true' or report['after_strict']!='true':return done('strict_change')
    return done('ok')

def eligible(prefix=''):
    return [r for r in rows(HERE/(prefix+'baseline.csv')) if r['group'] in ('exposed','unexposed')]

def run(cache,out,prefix=''):
    work=eligible(prefix)
    f=HERE/(prefix+'history.csv')
    pins={r['id']:r['tip'] for r in rows(f)} if f.exists() else {}
    result=parallel(work,lambda r:trace(cache,r,pins.get(r['id'])),3)
    if result:
        write(out/(prefix+'history.csv'),[p[0] for p in result])
        dump(out,prefix+'versions',[r for p in result for r in p[1]],['id','index','sha','utc','ts','status','package','lock'])
    print(Counter(p[0]['status'] for p in result))
    assert len(result)==len(work)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
