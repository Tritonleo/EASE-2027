"""Locked declaration sensitivity and the delayed local annotations in the primary cohort."""
from delayed9 import *
import tarfile,base64,hashlib,io

def restore(cache,d,m):
    yarn=read(d,[m['yarn.lock']])[m['yarn.lock']].decode()
    block,=[x for x in re.split(r'\n(?=\S)',yarn) if x.startswith('axios@')]
    ver=re.search(r'  version "([0-9.]+)"',block)[1]
    integrity=re.search(r'  integrity (sha512-\S+)',block)[1]
    assert ver in ('0.21.2','1.1.3')
    raw=get('https://registry.npmjs.org/axios/-/axios-'+ver+'.tgz',cache/('axios-'+ver+'.tgz'))
    assert 'sha512-'+base64.b64encode(hashlib.sha512(raw).digest()).decode()==integrity
    files={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
        for name in ('package.json','index.d.ts'):
            info=t.getmember('package/'+name)
            assert info.isfile() and info.size<LIMIT
            files['node_modules/axios/'+name]=t.extractfile(info).read().decode('utf-8-sig')
    return files,ver,integrity

def dependency(cache,out):
    d=bare(cache,'P019','window')
    result=[]
    for r in rows(ROOT/'later.csv'):
        if r['id']!='P019':continue
        m=tree(d,r['sha']);files,omitted=read_files(d,next(x for x in tracks('recovered-') if x['id']=='P019'),m)
        assert not omitted
        extra,ver,sri=restore(cache,d,m)
        for compiler in dict.fromkeys([r['ts'],r['lock']]):
            for name,additions in [('without',{}),('with',extra)]:
                obj=compile9(cache,compiler,{**files,**additions},'observed')
                result.append(dict(stage=r['stage'],sha=r['sha'],ts=compiler,axios=ver,types=name,
                    ts2571=issue_count(flatten(obj),'d2571'),ts18046=issue_count(flatten(obj),'d18046'),
                    syntax=metrics(obj)['syntax'],unresolved=metrics(obj)['unresolved'],integrity=sri))
        print(r['stage'],ver,flush=True)
    write(out/'dependency.csv',result)

def repair(cache,out):
    k='P250'
    d=bare(cache,k,'window')
    start,edit=[r for r in rows(ROOT/'later.csv') if r['id']==k and r['stage']!='last']
    seq=times(d)
    idx=next(i for i,(t,h) in enumerate(seq) if h==start['sha'])
    base=seq[idx+2][1]
    m=tree(d,base)
    changed=tree(d,edit['sha'])
    files,omitted=read_files(d,next(x for x in tracks('') if x['id']==k),m)
    assert not omitted and all(changed[n]==m[n] for n in ['tsconfig.json','package.json',*set(LOCKS).intersection(m)])
    paths=edit['watched'].split('|')
    raw=read(d,[changed[n] for n in paths])
    annotations={};patches=[]
    for n in paths:
        a=files[n].splitlines()
        b=raw[changed[n]].decode('utf-8-sig').splitlines()
        # Keep only the changed catch bindings, even if the real commit also changes other code.
        for i,(line1,line2) in enumerate(zip(a,b),1):
            if 'catch (error)' in line1 and line2==line1.replace('catch (error)','catch (error: any)'):
                annotations[n,i]=True
    assert len(annotations)==3,annotations
    outputs=[]
    before=compile9(cache,start['ts'],files,'D')
    items=list(flatten(before))
    selected=[x for x in items if (x['path'],x['line']) in annotations]
    assert len(selected)==3
    all_bare=[x for x in items if x['kind']=='bare']
    for x in selected:
        patches.append(dict(path=x['path'],line=x['line'],before_sha=base,after_sha=edit['sha'],
            before=m[x['path']],after=changed[x['path']],sites='|'.join(x['d2571'])))
    variants=[('default',[]),('global',[]),('all_local',all_bare),('three_local',selected)]
    variants.extend((f'omit_{i+1}',[z for z in selected if z!=x]) for i,x in enumerate(selected))
    for tag,chosen in variants:
        inserted=defaultdict(list)
        for x in chosen:inserted[x['path']].append(x['end'])
        obj=before if tag=='default' else compile9(cache,start['ts'],files,'G' if tag=='global' else 'L',inserted)
        outcomes=keyed(obj)
        outputs.append(dict(id=k,variant=tag,ts=start['ts'],inserted=len(chosen),
            before_bare=len(all_bare),as_any=sum(outcomes[x['path'],x['order']]['type']=='any' for x in all_bare),
            ts2571=issue_count(outcomes.values(),'d2571'),
            all_semantic=sum(v['all'] for v in obj['files'].values()),
            catch_codes='|'.join(map(str,sorted(code for x in outcomes.values() for code in x['codes']))),
            syntax=metrics(obj)['syntax'],
            unresolved=metrics(obj)['unresolved'],elapsed=seq[idx+3][0]-seq[idx][0]))
    write(out/'annotations.csv',patches)
    write(out/'repair.csv',outputs)

if __name__=='__main__':
    cache=Path(sys.argv[1]);out=Path(sys.argv[3]) if len(sys.argv)>3 else ROOT
    {'dependency':dependency,'repair':repair}[sys.argv[2]](cache,out)
