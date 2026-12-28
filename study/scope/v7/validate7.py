"""Post-screen checks using the clients' internal modules and observed lock versions."""
from history7 import *
from collections import Counter

OFFSETS={'D02':[-1,0,1],'D03':[-53,-52,-1,0],'E02':[-1,0,26,27]}
TARGETS={'D02':'4.4.3','D03':'4.6.4','E02':'4.4.2'}

def invoke(cache,payload):
    raw=subprocess.run(['node',str(HERE/'local.cjs'),str(cache.resolve())],
        input=json.dumps(payload).encode(),stdout=subprocess.PIPE,check=True,timeout=180)
    return json.loads(raw.stdout)

def prepare(cache,r):
    k=r['id'];d=past(cache,k)
    log=timelog(d)
    pos=[h for t,h in log].index(r['sha'])
    prefix=PREFIX.get(k,'')
    snapshots=[]
    ids=set()
    for delta in OFFSETS[k]:
        t,h=log[pos+delta]
        m=tree(d,h)
        paths=[n for n in sorted(m) if n.startswith(prefix+'src/') and n.endswith(('.ts','.tsx'))]
        meta=[prefix+n for n in ('package.json','tsconfig.json','package-lock.json','yarn.lock') if prefix+n in m]
        ids.update(m[n] for n in paths+meta)
        snapshots.append((delta,t,h,m,paths))
    ensure(d,r['repo'],ids)
    blobs=read(d,ids)
    for delta,t,h,m,paths in snapshots:
        lock,lock_oid,version=lockinfo(m,blobs,prefix)
        config=m[prefix+'tsconfig.json']
        desc=dict(id=k,offset=delta,sha=h,utc=datetime.fromtimestamp(t,timezone.utc).isoformat(),
             lock=version,lock_oid=lock_oid,config_oid=config,files=len(paths))
        files={n[len(prefix):]:blobs[m[n]].decode('utf-8-sig') for n in paths}
        yield desc,files,blobs[config].decode('utf-8-sig'),m

def subset(n):
    return 'test' if re.search(r'\.(test|spec)\.tsx?$',n) or '/__tests__/' in n else 'rest'

def collect(cache,r):
    k=r['id'];results=[];counts=[];units=[]
    for desc,files,config,m in prepare(cache,r):
        for n in files:
            path=PREFIX.get(k,'')+n
            units.append(dict(id=k,offset=desc['offset'],path=path,oid=m[path],subset=subset(n)))
        for ver in dict.fromkeys([desc['lock'],TARGETS[k]]):
            payload=dict(id=k,files=files,config=config,version=ver,arms=['actual','omit','off','on'])
            for x in invoke(cache,payload):
                header=dict(**desc,ts=ver,**x['header'])
                table=x['rows']
                score=dict(**header)
                for name in ('syntax','unresolved','otherErrors','bare','any','unknown','other','noBinding'):
                    score[name]=sum(f[name] for f in table) if table else ''
                for name in ('sites','explicit'):
                    score[name]=sum(len(f[name]) for f in table) if table else ''
                score['test_sites']=sum(len(f['sites']) for f in table if subset(f['file'])=='test') if table else ''
                score['affected']=sum(bool(f['sites']) for f in table) if table else ''
                counts.append(score)
                for f in table:
                    if not any(f[name] for name in ('bare','any','unknown','other','noBinding')):continue
                    results.append(dict(id=k,offset=desc['offset'],ts=ver,arm=header['arm'],
                        file=f['file'],bare=f['bare'],any=f['any'],unknown=f['unknown'],other=f['other'],
                        noBinding=f['noBinding'],binding='|'.join(f['binding']),sites='|'.join(f['sites']),
                        explicit='|'.join(f['explicit'])))
        print(k,desc['offset'],desc['lock'],len(files),flush=True)
    return counts,results,units

def run(cache,out):
    work=[r for r in jobs() if r['id'] in OFFSETS]
    data=parallel(work,lambda r:collect(cache,r),2)
    assert len(data)==len(work)
    for i,name in enumerate(('local','catches','units')):
        write(out/(name+'.csv'),[x for group in data for x in group[i]])

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
