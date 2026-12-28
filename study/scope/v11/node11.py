"""Post-outcome sensitivity on every parent with an explicit, pinned @types/node."""
from predict11 import *

def inspect_node(cache,r,out):
    d=bare(cache,r['id'],'window')
    m=tree(d,r['parent'])
    lock,=set(m)&set(LOCKS)
    blobs=read(d,[m[lock],m['package.json']])
    doc=blobs[m[lock]].decode('utf-8-sig')
    manifest=json.loads(blobs[m['package.json']].decode('utf-8-sig'))
    declared=set(manifest.get('dependencies',{}))|set(manifest.get('devDependencies',{}))
    k=r['id'];base=[x for x in rows(out/'details.csv') if x['arm']=='D' and x['id']==k]
    inputs={}
    state='undeclared'
    pin=None
    if '@types/node' in declared:
        pin=resolve(lock,doc,'@types/node')
        state='unresolved_pin'
        if pin:
            inputs=types(cache,'@types/node',*pin)
            state='restored' if len(inputs)>1 else 'no_declarations'
    if state=='restored':
        d,m,files=old_input(cache,r)
        for lib in rows(out/'packages.csv'):
            if lib['id']==k and lib['arm']=='D' and lib['state']=='restored':
                files.update(types(cache,lib['package'],lib['version'],lib['integrity']))
        obj,sites=predict(cache,r['new_ts'],{**files,**inputs},['node'])
        assert len(sites)==len(base)
    results=[]
    for x in base:
        a,b=x['strict'],x['global_codes']
        if state=='restored':
            v,g=sites[x['path'],int(x['order'])]
            a,b=codes(v),codes(g)
        results.append(dict(id=k,path=x['path'],order=x['order'],line=x['line'],state=state,
           old_strict=x['strict'],old_global=x['global_codes'],strict=a,global_codes=b,
           before=int(x['selected']),after=int(a!=b)))
    return dict(id=k,lock=m[lock],state=state,version=pin[0] if pin else '',integrity=pin[1] if pin else '',
        changes=sum(x['before']!=x['after'] for x in results)),results

def node11(cache,out):
    data=checked(projects(out),lambda r:inspect_node(cache,r,out),3)
    write(out/'node-roots.csv',[a for a,b in data])
    write(out/'node-sites.csv',[x for a,b in data for x in b])

if __name__=='__main__':node11(Path(sys.argv[1]),V11)
