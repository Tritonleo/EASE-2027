"""Select using direct imports and imported parameter types before looking at future edits."""
from cohort11 import *
from forecast10 import old_input
from fingerprint10 import projects
from declarations10 import package,resolve,types

def predict(cache,version,inputs,ambient=None):
    strict=compile9(cache,version,inputs,'D',mode='parameters',ambient=ambient)
    glob=compile9(cache,version,inputs,'G',mode='forecast',ambient=ambient)
    assert strict['local']=='unset' and not metrics(strict)['syntax']
    assert set(strict['files'])==set(glob['files'])
    a,b=keyed(strict),keyed(glob)
    assert set(a)==set(b)
    assert all(a[k]['kind']==b[k]['kind'] for k in a)
    return strict,{k:(x,b[k]) for k,x in a.items() if x['kind']=='bare'}

def candidates_for(obj,sites):
    direct=set();indirect=set()
    for (n,i),(x,y) in sites.items():
        direct.update(pkg for pkg in x['imports'] if pkg in obj['files'][n]['missing'])
        for c in x['calls']:
            if not c['local']:continue
            unit=obj['files'].get(c['file'])
            indirect.update(pkg for pkg in c['imports'] if not unit or pkg in unit['missing'])
    return direct,indirect

def restore_set(cache,repo,lock,manifest,body,items,arm,seen):
    result=[];extra={}
    for pkg in sorted(set(package(n) for n in items)-seen):
        seen.add(pkg)
        files={};pin=None
        if not re.fullmatch(r'(?:@[\w-]+/)?[\w.-]+',pkg) or pkg.startswith('.') or '..' in pkg:
            state='local_or_non_package'
        elif manifest.get('name')==pkg:state='self'
        else:
            pin=resolve(lock,body,pkg)
            if not pin:state='unresolved_pin'
            else:
                try:
                    files=types(cache,pkg,*pin)
                    state='restored' if len(files)>1 else 'no_declarations'
                except OSError as exc:
                    state='unavailable'
                    print(repo,pkg,state,str(exc)[:60],flush=True)
        extra.update(files)
        result.append(dict(id=repo,arm=arm,package=pkg,version=pin[0] if pin else '',integrity=pin[1] if pin else '',
            state=state,dts=max(0,len(files)-1)))
    return result,extra

def unresolved(obj,n,item):
    missing=set(obj['files'][n]['missing'])&set(item['imports'])
    external=set()
    for c in item['calls']:
        if c['local']:
            unit=obj['files'].get(c['file'])
            external.update(k for k in c['imports'] if unit is None or k in unit['missing'])
    return '|'.join(sorted(missing)),'|'.join(sorted(external))

def codes(x):
    return '|'.join(map(str,x['codes']))

def root(cache,r,source_cache=None):
    k=r['id'];version=r['new_ts']
    d,m,files=old_input(source_cache or cache,r)
    lock,=set(m)&set(LOCKS)
    blobs=read(d,[m[lock],m['package.json']])
    manifest=json.loads(blobs[m['package.json']].decode('utf-8-sig'))
    body=blobs[m[lock]].decode('utf-8-sig')
    raw=predict(cache,version,files)
    direct,_=candidates_for(*raw)
    seen=set()
    lib,first=restore_set(cache,k,lock,manifest,body,direct,'D',seen)
    base=predict(cache,version,{**files,**first}) if first else raw
    _,indirect=candidates_for(*base)
    new,second=restore_set(cache,k,lock,manifest,body,indirect,'P',seen)
    aug=predict(cache,version,{**files,**first,**second}) if second else base
    run={'R':raw,'D':base,'P':aug}
    assert set(raw[1])==set(base[1])==set(aug[1])
    predictions=[];calls=[];details=[]
    for (n,i),(x,y) in sorted(raw[1].items()):
        meta=dict(id=k,path=n,order=i,line=x['line'])
        decision={}
        for arm,(obj,mapping) in run.items():
            v,g=mapping[n,i]
            assert v['signature']==x['signature']==g['signature'] and v['type']=='unknown' and g['type']=='any'
            decision[arm]=int(v['codes']!=g['codes'])
            mi,mp=unresolved(obj,n,v)
            details.append(dict(**meta,arm=arm,strict=codes(v),global_codes=codes(g),selected=decision[arm],
                file_unresolved=obj['files'][n]['unresolved'],missing_imports=mi,missing_types=mp,
                unknown_calls=sum(not a['file'] for a in v['calls'])))
            if arm=='P':decision['unresolved']=int(bool(mi or mp or any(not a['file'] for a in v['calls'])))
            for a in v['calls']:
                calls.append(dict(**meta,arm=arm,at=a['callLine'],index=a['index'],file=a['file'],
                    declaration=a['line'],local=int(a['local']),declared=a['declared'],kind=a['kind'],imports='|'.join(a['imports'])))
        predictions.append(dict(**meta,parent=r['parent'],ts=version,oid=m[n],signature=x['signature'],
            usage='|'.join(x['usage']) or 'unused',imports='|'.join(x['imports']),calls=len(x['calls']),
            all_sites=1,read=int(any(u!='write' for u in x['usage'])),target=int(bool(x['d2571'] or x['d18046'])),**decision))
    counts=dict(id=k,ts=version,bare=len(predictions),direct_pkgs=len(lib),parameter_pkgs=len(new),
        new_dts=sum(p['dts'] for p in new),calls=sum(x['calls'] for x in predictions),
        changes=sum(x['P']!=x['D'] for x in predictions),**{arm:sum(x[arm] for x in predictions) for arm in run})
    return counts,predictions,details,calls,lib+new

def forecast11(cache,out):
    work=projects(out)
    jobs=checked(work,lambda r:root(cache,r),3)
    write(out/'counts.csv',[x[0] for x in jobs])
    for i,name in enumerate(['forecast','details','calls','packages'],1):
        dump(out,name,[x for job in jobs for x in job[i]],['id','arm'])
    print('sites',sum(x[0]['bare'] for x in jobs))

if __name__=='__main__':forecast11(Path(sys.argv[1]),V11)
