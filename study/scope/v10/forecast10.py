"""Predict edits using only pre-upgrade implementation, old lock and targeted TS version."""
from fingerprint10 import *
from selective9 import choose

def old_input(cache,r):
    d=bare(cache,r['id'],'window')
    m=tree(d,r['parent'])
    files,omitted=read_files(d,r,m)
    assert not omitted,(r['id'],omitted)
    return d,m,files

def score_parent(cache,r,extra=None):
    d,m,files=old_input(cache,r)
    if extra:files.update(extra)
    version=r['new_ts']
    D=compile9(cache,version,files,'D',mode='forecast')
    G=compile9(cache,version,files,'G',mode='forecast')
    assert D['local']=='unset' and not metrics(D)['syntax']
    assert set(D['files'])==set(G['files'])
    default,glob=keyed(D),keyed(G)
    selected=set(choose(default,glob))
    sites=[]
    for (n,i),x in sorted(default.items()):
        if x['kind']!='bare':continue
        y=glob[n,i]
        assert y['type']=='any' and x['type']=='unknown'
        unit=D['files'][n]
        imports=x['imports']
        missing=set(unit['missing'])
        sites.append(dict(id=r['id'],parent=r['parent'],ts=version,path=n,oid=m[n],order=i,line=x['line'],
            signature=x['signature'],usage='|'.join(x['usage']) or 'unused',
            uses=sum(v!='write' for v in x['usage']),strict_codes='|'.join(map(str,x['codes'])),
            global_codes='|'.join(map(str,y['codes'])),all_sites=1,no_sites=0,read=int(any(v!='write' for v in x['usage'])),
            direct=int(bool(x['d2571'] or x['d18046'])),S=int((n,i) in selected),
            imports='|'.join(imports),unresolved_imports='|'.join(sorted(set(imports)&missing)),
            file_unresolved=unit['unresolved']))
    assert len(sites)==metrics(D)['bare']
    totals=dict(id=r['id'],parent=r['parent'],ts=version,compiled=metrics(D)['compiled'],unresolved=metrics(D)['unresolved'],
          bare=len(sites),read=sum(x['read'] for x in sites),direct=sum(x['direct'] for x in sites),
          S=len(selected),with_missing=sum(bool(x['unresolved_imports']) for x in sites))
    return totals,sites

def forecast(cache,out):
    results=checked(projects(out),lambda r:score_parent(cache,r),3)
    dump(out,'counts',[a for a,b in results],['id','bare'])
    dump(out,'forecast',[x for a,b in results for x in b],['id','path','order','S'])
    print('roots',len(results),'sites',sum(len(b) for a,b in results))

if __name__=='__main__':
    forecast(Path(sys.argv[1]),V10)
