"""Post-hoc probes. Do not feed these measurements into the frozen forecasts."""
from declarations10 import *
from observed10 import horizon

def unannotate(files,n,line):
    lines=files[n].splitlines(keepends=True)
    old=lines[line-1]
    new,count=re.subn(r'(\bcatch\s*\(\s*\w+): any(\))',r'\1\2',old)
    assert count==1
    lines[line-1]=new
    return dict(files,**{n:''.join(lines)})

def inspect_probe(cache,job):
    r,h,stage,sites=job
    k=r['id'];ts=r['new_ts']
    d=bare(cache,k,'window');m=tree(d,h)
    files,missing=read_files(d,r,m)
    assert not missing
    ensure(d,r['repo'],[m['yarn.lock']])
    lock=read(d,[m['yarn.lock']])[m['yarn.lock']].decode('utf-8-sig')
    names=['typeorm-transactional-cls-hooked'] if k=='P324' else ['react-hook-form','yup','zod','computed-types']
    packages0=[];extra={};computed={}
    for pkg in names:
        ver,sri=resolve('yarn.lock',lock,pkg)
        additions=types(cache,pkg,ver,sri)
        packages0.append(dict(id=k,stage=stage,sha=h,lock=m['yarn.lock'],package=pkg,version=ver,
                              integrity=sri,dts=len(additions)-1))
        (computed if pkg=='computed-types' else extra).update(additions)
    modes={'direct':extra}
    if k=='P348':
        assert 'src/index.ts' in files and 'dist/index.d.ts' not in files
        proxy={'dist/index.d.ts':"export * from '../src/index';\n"}
        modes.update(types={**extra,**computed},source={**extra,**proxy},both={**extra,**computed,**proxy})
    results=[]
    for mode,patch in modes.items():
        inputs={**files,**patch}
        focus=sorted(set(x['path'] for x in sites))
        def measure(code,arm='D',scope=focus):
            return compile9(cache,ts,code,arm,focus=scope,mode='forecast')
        actual=measure(inputs)
        if stage=='parent':global0=measure(inputs,'G')
        for x in sites:
            n=x['path'];line=int(x['line'])
            def find(program):
                unit=program['files'][n]
                assert unit['syntax']==0
                item,=[j for j in unit['items'] if j['line']==line]
                return item
            observed=find(actual)
            if stage=='parent':
                assert observed['kind']=='bare'
                comparison=find(global0)
                condition='global'
            else:
                assert observed['kind']=='any'
                comparison=find(measure(unannotate(inputs,n,line),scope=[n]))
                assert comparison['kind']=='bare' and observed['signature']==comparison['signature']
                condition='drop_annotation'
            results.append(dict(id=k,stage=stage,sha=h,ts=ts,path=n,line=line,mode=mode,
                    file_unresolved=actual['files'][n]['unresolved'],kind=observed['kind'],
                    observed='|'.join(map(str,observed['codes'])),comparison=condition,
                    alternative='|'.join(map(str,comparison['codes'])),
                    different=int(observed['codes']!=comparison['codes'])))
        print(k,stage,mode,flush=True)
    return packages0,results

def probe(cache,out):
    jobs=[]
    for r in projects(out):
        k=r['id']
        if k not in ('P324','P348'):continue
        events=[x for x in rows(out/'labels.csv') if x['id']==k and x['upgrade']=='1']
        for stage in ('parent','upgrade'):
            jobs.append((r,r[stage],stage,events))
        if k=='P324':
            seq,_=horizon(bare(cache,k,'window'),r)
            jobs.append((r,seq[1][1],'next',[x for x in events if x['line']=='57']))
    with ThreadPoolExecutor(max_workers=3) as pool:
        data=list(pool.map(lambda x:inspect_probe(cache,x),jobs))
    write(out/'probe-packages.csv',[x for a,b in data for x in a])
    write(out/'probe.csv',[x for a,b in data for x in b])

if __name__=='__main__':probe(Path(sys.argv[1]),V10)
