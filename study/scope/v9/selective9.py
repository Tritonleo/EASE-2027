"""Retrospective within-input experiment. No model fitting or future labels."""
from local9 import *
from emit9 import summary
from concurrent.futures import ThreadPoolExecutor

def choose(d,g):
    assert set(d)==set(g)
    return [k for k,x in sorted(d.items()) if x['kind']=='bare' and x['codes']!=g[k]['codes']]

def one(cache,job):
    r,environment=job
    k=r['id']
    d=bare(cache,k,'window')
    m=tree(d,r['parent'])
    files,omitted=read_files(d,r,m)
    assert not omitted
    if environment=='axios':
        extra,_,_=restore(cache,d,m)
        files.update(extra)
    def run(arm,insert=()):
        ins=defaultdict(list)
        for n,i in insert:ins[n].append(default[n,i]['end'])
        obj=compile9(cache,r['new_ts'],files,arm,ins,mode='standardEmit')
        assert obj['local']=='unset' and not metrics(obj)['syntax']
        msgs=[(n,code,h) for n,f in obj['files'].items() for code,h in f['messages']]
        js=obj['outputs']
        digest0=dict(semantic=len(msgs),unresolved=metrics(obj)['unresolved'],diagnostics=summary(msgs),
                     outputs=len(js),javascript=summary(js.items()))
        return keyed(obj),digest0
    default,D=run('D')
    glob,G=run('G')
    chosen=choose(default,glob)
    old=[j for j,x in default.items() if x['kind']=='bare']
    local,S=run('L',chosen) if chosen else (default,D)
    assert set(default)==set(local)
    assert all(default[j]['type']=='unknown' and glob[j]['type']=='any' and
               local[j]['type']==('any' if j in chosen else 'unknown') for j in old)
    head=dict(id=k,group=r['group'],environment=environment,parent=r['parent'],ts=r['new_ts'])
    outcomes=[];removed=[]
    for tag,fields in [('D',D),('G',G),('S',S)]:
        outcomes.append(dict(**head,arm=tag,**fields))
    for key in chosen:
        rest=[j for j in chosen if j!=key]
        _,summary0=run('L',rest) if rest else (default,D)
        removed.append(dict(**head,path=key[0],order=key[1],line=default[key]['line'],
            before='|'.join(map(str,default[key]['codes'])),global_codes='|'.join(map(str,glob[key]['codes'])),
            **summary0,equals_global=int(summary0['diagnostics']==G['diagnostics'])))
    result=dict(**head,bare=len(old),selected=len(chosen),retained=len(old)-len(chosen),
        before=D['semantic'],global_count=G['semantic'],after=S['semantic'],unresolved=D['unresolved'],
        before_equal=int(D['diagnostics']==G['diagnostics']),after_equal=int(S['diagnostics']==G['diagnostics']),
        js_files=D['outputs'],same_js=int(D['javascript']==S['javascript']),
        omissions_equal=sum(x['equals_global'] for x in removed))
    print(k,environment,len(chosen),result['after_equal'],result['same_js'],flush=True)
    return result,outcomes,removed

def selective(cache,out):
    ids={r['representative'] for r in rows(ROOT/'fingerprints.csv')}
    jobs=[(r,'base') for p in ('','recovered-') for r in tracks(p) if r['id'] in ids]
    jobs.append((next(r for r,e in jobs if r['id']=='P019'),'axios'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda x:one(cache,x),jobs))
    write(out/'selective.csv',[r for r,a,b in results])
    write(out/'selective-arms.csv',[x for r,a,b in results for x in a])
    write(out/'omissions.csv',[x for r,a,b in results for x in b])

if __name__=='__main__':
    selective(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else ROOT)
