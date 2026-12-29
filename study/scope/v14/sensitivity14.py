"""Supplement the frozen forecast with root-selected declarations for unresolved file imports."""
from variants14 import *
from declarations10 import types,resolve,package

def pin_yarn(doc,pkg,spec):
    if not re.fullmatch(r'\d+\.\d+\.\d+',spec):return None
    entries=[]
    for entry in re.split(r'\n(?=\S)',doc):
        parts=entry.partition('\n')[0].rstrip(':').split(',')
        if pkg+'@'+spec in [s.strip(' "') for s in parts]:
            entries.append(entry)
    if len(entries)!=1:return None
    value=resolve('yarn.lock',entries[0],pkg)
    return value if value and value[0]==spec else None

def supplement(cache,r,x):
    d=bare(cache,r['id'],'window');m=tree(d,r['parent'])
    files,missing=read_files(d,r,m)
    assert not missing
    lock,=set(LOCKS)&set(m)
    doc=read(d,[m[lock]])[m[lock]].decode('utf-8-sig')
    manifest=json.loads(files['package.json'])
    root={**manifest.get('devDependencies',{}),**manifest.get('dependencies',{})}
    path=x['path'];ordinal=int(x['order'])
    state,unit,_=compile14(cache,r['new_ts'],files,path,ordinal,emit=False)
    assert state=='ok'
    wanted={package(a) for a in unit['missing']} & set(root)
    if '@types/node' in root:wanted.add('@types/node')
    records=[];extras={}
    for name in sorted(wanted):
        spec=root[name]
        pin=pin_yarn(doc,name,spec) if lock=='yarn.lock' else resolve(lock,doc,name)
        libs=types(cache,name,*pin) if pin else {}
        extras.update(libs)
        records.append(dict(id=r['id'],package=name,spec=spec,version=pin[0] if pin else '',
            integrity=pin[1] if pin else '',declarations=max(0,len(libs)-1)))
    ambient=['node'] if 'node_modules/@types/node/package.json' in extras else []
    state,data=comparison(cache,r['new_ts'],{**files,**extras},path,ordinal,x['signature'],ambient,declaration=True)
    assert state=='ok'
    return records,[dict(id=r['id'],path=path,order=ordinal,ts=r['new_ts'],comparable=equivalent(data),**z) for z in data]

def sensitivity14(cache,out):
    projects={r['id']:r for r in rows(out/'history.csv')}
    work=rows(out/'parent-casts.csv')
    assert len({x['id'] for x in work})==len(work), 'this supplement expects one site per project'
    def one(x):return supplement(cache,projects[x['id']],x)
    data=checked(work,lambda x:guarded(one,x),2)
    write(out/'root-packages.csv',[x for a,b in data for x in a])
    write(out/'root-conditions.csv',[x for a,b in data for x in b])

if __name__=='__main__':sensitivity14(Path(sys.argv[1]),V14)
