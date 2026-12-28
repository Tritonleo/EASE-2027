"""Paired tests of annotation scope, a missing import and a cast."""
from validate7 import *

def score(cache,k,version,files,config,variant,arms,focus=None):
    cases=invoke(cache,dict(id=k,version=version,files=files,config=config,arms=arms))
    for c in cases:
        assert not c['header']['errors']
        obs=[r for r in c['rows'] if not focus or r['file']==focus]
        assert obs and not any(f['syntax'] for f in obs)
        yield dict(id=k,ts=version,variant=variant,arm=c['header']['arm'],files=len(files),
            sites=sum(len(f['sites']) for f in obs),explicit=sum(len(f['explicit']) for f in obs),
            annotation1196=sum(f['annotation1196'] for f in obs),
            unresolved=sum(f['unresolved'] for f in obs),binding='|'.join(b for f in obs for b in f['binding']))

def versions_for(cache,r):
    k=r['id'];table=[];stages={}
    for desc,files,config,m in prepare(cache,r):
        stages[desc['offset']]=(files,config)
    if k in ('D02','D03'):
        source,config=stages[0]
        probe={'src/future.ts':'export {}; try {} catch (e) { e.message; }'}
        table.extend(score(cache,k,TARGETS[k],probe,config,'probe',['omit','off']))
        if k=='D02':
            old,c=stages[-1]
            table.extend(score(cache,k,'3.7.5',old,c,'pre_annotation',['omit']))
            table.extend(score(cache,k,'3.7.5',source,config,'post_annotation',['omit']))
        else:
            auth='src/xforge-common/auth.service.ts'
            dep='src/xforge-common/command.service.ts'
            assert "from './command.service'" in source[auth]
            for ver in ('4.4.4','4.6.4'):
                for variant,names in [('alone',[auth]),('with_command',[auth,dep])]:
                    table.extend(score(cache,k,ver,{n:source[n] for n in names},config,
                        variant,['omit'],auth))
    if k=='E02':
        files,config=stages[26]
        assert config==stages[27][1]
        n='src/main.ts'
        for annotation in (False,True):
            for cast in (False,True):
                src=files[n]
                assert src.count('catch (e)')==src.count('e.message')==1
                if annotation:src=src.replace('catch (e)','catch (e: unknown)')
                if cast:src=src.replace('e.message','(e as Error).message')
                variant='annotation'+str(int(annotation))+'_cast'+str(int(cast))
                table.extend(score(cache,k,'4.5.4',{**files,n:src},config,variant,['omit','off']))
    return table

def normalized(files):
    return {n:re.sub(r'\bcatch \((\w+): any\)',r'catch (\1)',src) for n,src in files.items()}

def cross(cache,k):
    ver=TARGETS[k]
    units=rows(HERE/'units.csv')
    d=past(cache,k)
    files=[]
    for i in ('-1','0'):
        tree_map={x['path']:x['oid'] for x in units if x['id']==k and x['offset']==i}
        blobs=read(d,tree_map.values())
        files.append({n:blobs[b].decode() for n,b in tree_map.items()})
    assert normalized(files[0])==normalized(files[1])
    diffs=sum(v!=files[1][n] for n,v in files[0].items())
    rows_c=rows(HERE/'catches.csv')
    def bindings(i,arm):
        return {(r['file'],j):t for r in rows_c if r['id']==k and r['ts']==ver and
                r['offset']==i and r['arm']==arm for j,t in enumerate(r['binding'].split('|')) if t}
    before=bindings('-1','actual')
    for r in rows(HERE/'local.csv'):
        if r['id']!=k or r['ts']!=ver or r['offset'] not in ('-1','0'):continue
        if r['arm'] not in ('omit','off'):continue
        observed=bindings(r['offset'],r['arm'])
        assert observed.keys()==before.keys()
        moves=Counter((before[key],value) for key,value in observed.items())
        yield dict(id=k,ts=ver,offset=r['offset'],arm=r['arm'],files=len(files[0]),
            changed_files=diffs,any_annotations=r['any'],diagnostics=int(r['sites'])+int(r['explicit']),
            any_any=moves['any','any'],any_unknown=moves['any','unknown'],
            unknown_any=moves['unknown','any'],unknown_unknown=moves['unknown','unknown'])

def mechanism(cache,out):
    work=[r for r in jobs() if r['id'] in OFFSETS]
    data=parallel(work,lambda r:versions_for(cache,r),2)
    assert len(data)==len(work)
    write(out/'ablation.csv',[x for g in data for x in g])
    write(out/'scope.csv',[x for k in ('D02','D03') for x in cross(cache,k)])

if __name__=='__main__':
    mechanism(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
