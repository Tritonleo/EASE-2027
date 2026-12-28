"""Exploratory global type recovery. Does not alter the predictions."""
from predict11 import *

def inspect_ambient(cache,r,old):
    d,m,files=old_input(cache,r)
    k=r['id']
    spec=json.loads(files['package.json'])
    deps=set(spec.get('dependencies',{}))|set(spec.get('devDependencies',{}))
    names=deps&{'@types/'+x for x in ('node','jest','jasmine','vscode')}
    lock,=set(m)&set(LOCKS)
    text=read(d,[m[lock]])[m[lock]].decode('utf-8-sig')
    direct={name for row in old for name in row['missing_imports'].split('|') if name}
    seen=set()
    _,base=restore_set(cache,k,lock,spec,text,direct,'D',seen)
    packages,extra=restore_set(cache,k,lock,spec,text,names,'ambient',seen)
    ambient=[x['package'].split('/')[-1] for x in packages if x['state']=='restored']
    obj,sites=predict(cache,r['new_ts'],{**files,**base,**extra},ambient)
    result=[]
    for x in old:
        n=x['path'];j=n,int(x['order'])
        v,g=sites[j]
        missing,_=unresolved(obj,n,v)
        result.append(dict(id=k,path=n,order=j[1],line=v['line'],packages='|'.join(ambient),
            before=x['selected'],after=int(codes(v)!=codes(g)),unknown_before=x['unknown_calls'],
            unknown_after=sum(not a['file'] for a in v['calls']),imports_before=x['missing_imports'],
            imports_after=missing,strict=codes(v),global_codes=codes(g)))
    return packages,result

def ambient11(cache,out):
    raw=[x for x in rows(out/'details.csv') if x['arm']=='D']
    ids={x['id'] for x in raw if x['missing_imports'] or int(x['unknown_calls'])}
    jobs=[x for x in projects(out) if x['id'] in ids]
    data=checked(jobs,lambda r:inspect_ambient(cache,r,[x for x in raw if x['id']==r['id']]),3)
    write(out/'ambient-packages.csv',[x for a,b in data for x in a])
    write(out/'ambient.csv',[x for a,b in data for x in b])

if __name__=='__main__':ambient11(Path(sys.argv[1]),V11)
