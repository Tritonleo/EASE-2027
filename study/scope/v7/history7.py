"""Retrieve and audit first-parent paths. Store timestamps, blob ids and derived facts."""
from snap7 import *
from follow import diffs
from datetime import datetime, timezone

APP='src/SIL.XForge.Scripture/ClientApp/'
TRACK={
    'D02':['tsconfig.json','package.json','yarn.lock','src/utils/PrivateRoute/components/LandingPage.tsx'],
    'D03':[APP+'tsconfig.json'],
    'D06':['cli/emit.rs','cli/lsp/language_server.rs','cli/tsc.rs','cli/tsc/99_main_compiler.js'],
    'E02':['tsconfig.json','package.json','package-lock.json','src/main.ts']}
PREFIX={'D03':APP,'E06':'client/'}

def timelog(d):
    items=[line.split() for line in git(d,'rev-list','--timestamp','--reverse','--first-parent',
                                        'refs/study/tip').decode().splitlines()]
    return [(int(t),h) for t,h in items]

def past(cache,k):
    assert k in TRACK
    return cache/'past'/(k+'.git')

def history(cache,r):
    k=r['id']
    d=past(cache,k)
    d.mkdir(parents=True,exist_ok=True)
    if not (d/'HEAD').exists():git(d,'init','--quiet','--bare')
    forward=k in ('D02','E02')
    if not (d/'refs/study/tip').exists():
        if (HERE/'windows.csv').exists():
            ref=next(z['tip'] for z in rows(HERE/'windows.csv') if z['id']==k)
        else:ref='refs/heads/'+r['branch'] if forward else r['sha']
        fetch(d,r['repo'],'--shallow-since=2021-07-01T00:00:00Z',ref+':refs/study/tip')
    log=timelog(d)
    chain=[h for t,h in log]
    index=chain.index(r['sha'])
    if not forward:assert chain[-1]==r['sha']
    start=int(datetime.fromisoformat(r['merged']).timestamp())
    window=chain[:index+1]
    if forward:
        window=[chain[index-1],chain[index]]
        for t,h in log[index+1:]:
            if t>start+365*86400:break
            window.append(h)
    stamp=dict((h,t) for t,h in log)
    delta=diffs(d,window)
    paths=TRACK[k]
    touched=[(h,n,a,b) for h in window[1:] for n,(a,b) in delta[h].items() if n in paths]
    ids={oid for _,_,a,b in touched for oid in (a,b) if oid}
    ensure(d,r['repo'],ids)
    blobs=read(d,ids)
    events=[]
    def flag(oid):
        if not oid:return 'missing'
        values=re.findall(rb'"useUnknownInCatchVariables"\s*:\s*(true|false)',blobs[oid])
        return '|'.join(v.decode() for v in values) or '-'
    for h,n,a,b in touched:
        events.append(dict(id=k,offset=chain.index(h)-index,
            utc=datetime.fromtimestamp(stamp[h],timezone.utc).isoformat(),sha=h,path=n,
            before=a,after=b,before_literals=flag(a),after_literals=flag(b)))
    events.sort(key=lambda r:(r['offset'],r['path']))
    return dict(id=k,tip=chain[-1],anchor=r['sha'],first=window[0],last=window[-1],
        before=index if not forward else 1,after=len(window)-2 if forward else 0,
        later_than_window=int(forward and stamp[chain[-1]]>start+365*86400),
        time_reversals=sum(stamp[b]<stamp[a] for a,b in zip(window,window[1:]))),events

def lockinfo(m,blobs,prefix):
    for name in ('package-lock.json','yarn.lock'):
        oid=m.get(prefix+name)
        if not oid:continue
        data=blobs[oid]
        if name=='yarn.lock':
            values=re.findall(r'(?m)^"?typescript@[^\n]*\n\s+version[ :]+"?(\d+\.\d+\.\d+)',data.decode())
            return name,oid,'|'.join(sorted(set(values))) or 'unresolved'
        obj=json.loads(data)
        p=obj.get('packages',{}).get('node_modules/typescript') or obj.get('dependencies',{}).get('typescript') or {}
        return name,oid,p.get('version','unresolved')
    return 'missing','','unresolved'

def locks(cache,r):
    k=r['id'];prefix=PREFIX.get(k,'')
    p=next(a for a in rows(HERE/'pairs.csv') if a['id']==k)
    d=store(cache,k)
    table=[]
    for phase in ('parent','merge'):
        m=tree(d,p[phase])
        ns=[prefix+n for n in ('package.json','package-lock.json','yarn.lock')]
        oids=[m[n] for n in ns if n in m]
        ensure(d,r['repo'],oids)
        blobs=read(d,oids)
        name,oid,ts=lockinfo(m,blobs,prefix)
        spec=version({'package.json':m[ns[0]]},blobs) if ns[0] in m else 'missing'
        table.append(dict(id=k,phase=phase,manifest=ns[0],spec=spec,path=prefix+name,oid=oid,typescript=ts))
    return table

def run(cache,out):
    work=[r for r in jobs() if r['id'] in TRACK]
    histories=parallel(work,lambda r:history(cache,r),3)
    assert len(histories)==len(work)
    write(out/'windows.csv',[z[0] for z in histories])
    write(out/'events.csv',[evt for z in histories for evt in z[1]])
    batch=[r for r in jobs() if r['id'][0]!='D' or r['id'] in ('D02','D03')]
    records=parallel(batch,lambda r:locks(cache,r),3)
    assert len(records)==len(batch)
    write(out/'locks.csv',[x for pair in records for x in pair])

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
