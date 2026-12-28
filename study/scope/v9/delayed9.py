"""Inspect static build references and fixed-compiler checks. Never execute repository code."""
from experiment9 import *

def sources(cache,r):
    k=r['id'];d,seq=window(cache,r)
    root=tree(d,r['upgrade'])
    names=sorted(n for n in root if n in ('package.json','tsconfig.json','rollup.config.js','webpack.config.js')
             or (n.startswith('.github/workflows/') and n.endswith(('.yml','.yaml'))))
    ensure(d,r['repo'],[root[n] for n in names])
    manifest=[dict(id=k,sha=r['upgrade'],path=n,oid=root[n]) for n in names]
    results=[]
    if k not in ('P019','P250'):return manifest,results
    t0=seq[0][0]
    def inspect(m,i,tag,watch):
        configs=tracked(m)
        ensure(d,r['repo'],configs.values())
        version,why=evaluate(configs,read(d,configs.values()))
        files,omitted=read_files(d,r,m)
        obs=node(cache,r['new_ts'],files,mode='measure')
        assert obs['status']=='ok'
        seen={x['path'] for x in flatten(obs) if x['d2571'] or x['d18046']}
        results.append(dict(id=k,stage=tag,step=i,sha=seq[i][1],days=(seq[i][0]-t0)//86400,lock=version,
            resolution=why,ts=r['new_ts'],strict=int(obs['strict']),local=obs['local'],
            config_errors=obs['configErrors'],syntax=metrics(obs)['syntax'],omitted=len(omitted),
            watched='|'.join(sorted(watch)),not_compiled='|'.join(sorted(watch-set(obs['files']))),
            sites=sum(len(x['d2571'])+len(x['d18046']) for x in flatten(obs)),
            remaining='|'.join(sorted(seen)),unresolved=metrics(obs)['unresolved']))
        return seen
    watch=inspect(root,0,'upgrade',set())
    assert watch
    chain=[h for t,h in seq];delta=diffs(d,chain)
    first=next((i for i,h in enumerate(chain[1:],1) if set(delta.get(h,{})) & (watch|{'tsconfig.json'})),None)
    if first is not None:inspect(tree(d,chain[first]),first,'first_touch',watch)
    inspect(tree(d,chain[-1]),len(chain)-1,'last',watch)
    return manifest,results

def check_later(cache,out):
    work=[r for p in ('','recovered-') for r in tracks(p) if r['id'] in ('P019','P250','P213','P079')]
    data=parallel(work,lambda r:sources(cache,r),2)
    assert len(data)==4
    write(out/'entries.csv',[x for a,b in data for x in a])
    write(out/'later.csv',[x for a,b in data for x in b])

if __name__=='__main__':check_later(Path(sys.argv[1]),ROOT)
