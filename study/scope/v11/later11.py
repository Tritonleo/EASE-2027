"""Exploratory 365-day trace of the three false positives and their one matched example."""
from predict11 import *
from observed10 import track

def later11(cache,out):
    allsites=rows(out/'forecast.csv')
    false={(x['id'],x['path'],x['order']) for x in rows(out/'labels.csv') if x['P']=='1' and x['day30']=='0'}
    assert len(false)==3
    signatures={x['signature'] for x in allsites if (x['id'],x['path'],x['order']) in false}
    sites=[x for x in allsites if x['signature'] in signatures]
    assert len(sites)==4
    work=[r for r in projects(out) if r['id'] in {x['id'] for x in sites}]
    data=checked(work,lambda r:track(cache,r,sites,365),3)
    write(out/'long-windows.csv',[a for a,b,c in data])
    dump(out,'long-edits',[x for a,b,c in data for x in b],['id','step'])
    write(out/'long-settings.csv',[x for a,b,c in data for x in c])
    shared=[x for x in sites if x['path']=='src/lib/tools.ts']
    assert len(shared)==2 and shared[0]['signature']==shared[1]['signature']
    result=[]
    for x in shared:
        r=next(r for r in work if r['id']==x['id'])
        _,_,source=old_input(cache,r)
        for ts in sorted({a['ts'] for a in shared}):
            obj,items=predict(cache,ts,source)
            v,g=items[x['path'],int(x['order'])]
            result.append(dict(id=x['id'],parent=x['parent'],ts=ts,path=x['path'],line=x['line'],signature=v['signature'],
                strict=codes(v),global_codes=codes(g),selected=int(codes(v)!=codes(g)),file_unresolved=obj['files'][x['path']]['unresolved']))
    write(out/'cross-version.csv',result)

if __name__=='__main__':later11(Path(sys.argv[1]),V11)
