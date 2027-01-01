"""Verify D015's fourth candidate against the pinned V22 tree. Offline only."""
from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import difflib
import sys
import tempfile

HERE=Path(__file__).resolve().parent
V22=HERE.parent/'v22'
sys.path.insert(0,str(V22))
from replay import ENTRY,FETCH,rows,sha,d_cache,put,run_node,write_csv

ORDER=['A','S','T','F','H']
CORE=['string','object','ok','default','broken']
EXTRA=['null','false','zero','empty','error','undefined','after_string','after_object','after_null','service_error']


def arm(n,label):
    return label if label in ('A','H') else label+str(n)


def candidates(work,out):
    cache=d_cache(work)
    data={k:v for k,v in cache.items() if k[0]!='U'}
    before=data['A'][FETCH]
    block=(HERE/'handler.txt').read_bytes().rstrip()
    assert b'\r' not in block and block.startswith(b'catch (err: unknown)') and block.endswith(b'}')
    for n,r in enumerate(rows(HERE.parent/'v20/positions.csv')[:4],1):
        start,end=int(r['new_start']),int(r['new_end'])
        assert sha(before[start:end])==r['new_text']
        changed=before[:start]+block+before[end:]
        data['F'+str(n)]={**data['A'],FETCH:changed}
        diff=difflib.unified_diff(before.decode().splitlines(True),changed.decode().splitlines(True),
                                  'A/'+FETCH,'F'+str(n)+'/'+FETCH)
        put(out/f'F{n}.diff',''.join(diff).encode())
    return data


def build(job):
    label,root,modules,input_files=job
    ts=modules/'typescript'
    version=json.loads((ts/'package.json').read_bytes())['version']
    assert version==('4.3.5' if label=='H' else '4.4.2')
    for name,data in input_files.items():
        if name=='package-lock.json':
            continue
        assert (root/name).resolve().is_relative_to(root)
        put(root/name,data)
    code,text,_=run_node(root,[ts/'lib/tsc.js','-p','.','--pretty','false'],modules,True)
    messages=text.replace(str(root),'<run>').strip().splitlines()
    dist=root/'dist'
    def summary(pattern):
        files=sorted((p.relative_to(root).as_posix(),sha(p.read_bytes())) for p in dist.rglob(pattern))
        return len(files),sha(json.dumps(files).encode())
    nj,js=summary('*.js')
    nd,decl=summary('*.d.ts')
    src=sha(input_files[FETCH])
    if label[0]!='F':
        orig,=[r for r in rows(V22/'build.csv') if r['project']=='D015' and r['arm']==label]
        assert (src,js,decl,code,messages)==(orig['source'],orig['js'],orig['declarations'],0,[]),label
    if code==0 and not messages:
        assert nj==nd==53
    dts=dist/'utils/fetch.d.ts'
    lines=dts.read_text(encoding='utf8').splitlines() if dts.exists() else []
    sigs={name:next((x for x in lines if 'function '+name+'(' in x),'') for name in ENTRY}
    put(dist/'package.json',b'{"type":"module"}\n')
    put(root/'observe.mjs',(HERE/'observe.mjs').read_bytes())
    print(label,version,code,nj,nd,decl[:10],messages[:2],flush=True)
    return dict(arm=label,ts=version,exit=code,diagnostics=json.dumps(messages),source=src,js_count=nj,
                js=js,declaration_count=nd,declarations=decl,**sigs)


def observe(job,entry,trial):
    label,cwd,modules,_=job
    args=['observe.mjs',entry,trial]
    if label!='native':
        args.append(cwd/'dist/utils/fetch.js')
    code,out,err=run_node(cwd,args,modules)
    assert code==0 and 'ERR_ACCESS_DENIED' not in out+err and str(cwd) not in out+err
    lines=out.splitlines()
    assert lines[-1].startswith('V25 ')
    record=json.loads(lines[-1][4:])
    assert record['trial']==trial and record['entry']==entry
    return dict(arm=label,**record,stdout=lines[:-1],stderr=err.splitlines())


def series(jobs,builds,entry,trial):
    order=['native'] if entry=='native' else [arm(ENTRY.index(entry)+1,k) for k in ORDER]
    order=[k for k in order if k=='native' or (not builds[k]['exit'] and builds[k]['diagnostics']=='[]')]
    seen={}
    group=[]
    for repeat,seq in enumerate((order,order[::-1]),1):
        for idx,label in enumerate(seq,1):
            obs=observe(jobs[label],entry,trial)
            if repeat==2:
                assert obs==seen[label],(label,entry,trial)
            seen[label]=obs
            group.append(dict(repeat=repeat,order=idx,**obs))
    print(entry,trial,' '.join(f"{k}={r['callback']}/{r['out']['type']}/{int(r['out']['sameReason'])}" for k,r in seen.items()),flush=True)
    return group


def main(work,out):
    out.mkdir(exist_ok=False,parents=True)
    with ExitStack() as stack:
        def tmp(base):
            return Path(stack.enter_context(tempfile.TemporaryDirectory(dir=base,prefix='v25_')))
        scratch=tmp(out)
        probe="""console.log(JSON.stringify({node:process.version,os:process.platform,arch:process.arch,
        permissions:Object.fromEntries(['net','fs.write','child','worker','addons','ffi'].map(k=>[k,process.permission.has(k)]))}))"""
        meta=json.loads(run_node(scratch,['-e',probe])[1])
        assert meta['node']=='v26.13.1' and not any(meta['permissions'].values())
        meta.update(files={p:sha((HERE/p).read_bytes()) for p in ('protocol.md','observe.mjs','handler.txt')})
        put(out/'environment.json',(json.dumps(meta,indent=2)+'\n').encode())
        jobs={}
        for key,files in candidates(work,out).items():
            base=work/'v20/full'/('H' if key=='H' else 'A')
            jobs[key]=(key,tmp(base),base/'node_modules',files)
        with ThreadPoolExecutor(2) as pool:
            builds=dict(zip(jobs,pool.map(build,jobs.values()),strict=True))
        write_csv(out/'build.csv',list(builds.values()))
        put(scratch/'observe.mjs',(HERE/'observe.mjs').read_bytes())
        jobs['native']=('native',scratch,None,{})
        with ThreadPoolExecutor(3) as pool, (out/'observations.jsonl').open('xb') as archive:
            for trialset,entries in [(CORE,ENTRY),(EXTRA,ENTRY[:1])]:
                for subset in [['native'],entries]:
                    cases=[(x,y) for x in subset for y in trialset]
                    for group in pool.map(lambda p:series(jobs,builds,*p),cases):
                        for r in group:
                            archive.write((json.dumps(r,ensure_ascii=False)+'\n').encode())
                        archive.flush()
    print('Recorded',out.name,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    p=argparse.ArgumentParser()
    p.add_argument('work',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    main(args.work.resolve(),args.out.resolve())
