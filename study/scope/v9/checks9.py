"""Behavioral controls and an audit of actual call signatures."""
from experiment9 import *

def cases(cache,ver):
    config='{"compilerOptions":{"strict":true,"target":"es2018"}}'
    before='export function prior(){try{}catch(e){}}'
    after='''export function prior(){try{}catch(e){e.message}}
    declare function accepts(x: unknown): void;
    declare function needsError(x: Error): void;
    try{}catch(e){e.message}
    try{}catch(e){const alias=e; alias.message}
    try{}catch(e){needsError(e)}
    try{}catch(e){accepts(e)}
    try{}catch(e){if(e instanceof Error)e.message}
    try{}catch(e){(e as Error).message}
    try{}catch(e){{const e:any={}; e.message}}
    try{}catch(e){returnValue()}
    declare function returnValue(): void;'''
    def index(text):
        files={'tsconfig.json':config,'demo.ts':text}
        result=node(cache,ver,files,mode='references')
        return {k:dict(x,path=k[0],oid=digest(text.encode())) for k,x in keyed(result).items()}
    old=index(before);cur=index(after)
    pairs,lost,new=match(old,cur)
    first=('demo.ts',0)
    assert pairs[first][0]==first and not lost and len(new)==8 and old[first]['uses']==0
    assert cur[first]['uses']==1 and cur['demo.ts',7]['uses']==0
    inputs={'tsconfig.json':config,'demo.ts':after}
    tags=['old_now_read','direct','alias','constrained','accept_unknown','guard','assertion','shadow','ignored']
    rows_=[]
    for arm in ('G','L'):
        additions={'demo.ts':[cur[first]['end']]} if arm=='L' else None
        out=compile9(cache,ver,inputs,arm,additions,mode='calls')
        for tag,x in zip(tags,flatten(out),strict=True):
            assert bool(x['codes'])==(arm=='L' and tag in ('direct','alias','constrained')),(ver,arm,tag,x)
            if tag=='accept_unknown':assert x['calls'][0]['kind']=='unknown'
            if tag=='constrained':assert x['calls'][0]['kind']=='specific'
            rows_.append(dict(ts=ver,arm=arm,example=tag,binding=x['type'],reads=x['uses'],
                codes='|'.join(map(str,x['codes'])),target=len(x['d2571'])+len(x['d18046'])))
    return rows_

def used(cache):
    frozen=rows(ROOT/'frozen.csv')
    rep={x['id'] for x in rows(ROOT/'fingerprints.csv') if x['id']==x['representative']}
    return [x for x in frozen if x['id'] in rep and 'call' in x['usage'].split('|')]

def inspect(cache,job):
    k=job['id']
    work=job['work']
    d=bare(cache,k,'window')
    r=next(x for x in tracks('') if x['id']==k)
    locks={x['step']:x['version'] for x in rows(ROOT/'locks.csv') if x['id']==k}
    table=[]
    for step,items in groupby(work,key=lambda x:x['step']):
        tasks=list(items)
        ver=locks[step]
        m=tree(d,tasks[0]['sha'])
        files,_=read_files(d,r,m)
        focus=sorted(set(t['path'] for t in tasks))
        res=compile9(cache,ver,files,'observed',focus=focus,mode='calls')
        for x in tasks:
            item=keyed(res)[x['path'],int(x['order'])]
            assert item['calls']
            for c in item['calls']:
                table.append(dict(id=k,step=step,path=x['path'],source_line=x['line'],ts=ver,sha=x['sha'],**c))
    return table

def check(cache,out,mode):
    if mode in ('all','calls'):
        examples=used(cache)
        jobs=[dict(id=k,work=[x for x in examples if x['id']==k]) for k in sorted({x['id'] for x in examples})]
        result=parallel(jobs,lambda job:inspect(cache,job),2)
        assert len(result)==len(jobs)
        write(out/'arguments.csv',[x for group in result for x in group])
    if mode in ('all','controls'):
        versions={x['new_ts'] for p in ('','recovered-') for x in tracks(p)}
        for p in ('','recovered-'):
            positions={(x['id'],x['step']) for x in rows(ROOT/(p+'frozen.csv'))}
            versions.update(x['version'] for x in rows(ROOT/(p+'locks.csv')) if (x['id'],x['step']) in positions)
        result=parallel([dict(id=v) for v in sorted(versions)],lambda r:cases(cache,r['id']),2)
        assert len(result)==len(versions)
        write(out/'controls.csv',[x for group in result for x in group])

if __name__=='__main__':check(Path(sys.argv[1]),ROOT,sys.argv[2] if len(sys.argv)>2 else 'all')
