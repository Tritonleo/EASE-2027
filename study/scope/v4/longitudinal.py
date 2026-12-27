"""Full-scope replay on each upgrade parent. Path-level denominators, without input replenishment."""
import sys,tarfile,json,subprocess
from pathlib import Path,PurePosixPath
from collections import Counter
from sample import HERE,write,rows,digest
from trees import allowed,EXCLUDED
from stages import points,snapshot_path
from intervention import comma_only
from verify_actions import FILES

def screen(n,x):
    if set(PurePosixPath(n.lower()).parts[:-1])&EXCLUDED:return 'directory'
    if n.lower().endswith(('.min.js','.bundle.js','.generated.js','.d.ts','.min.ts')) or (
                           'generated' in PurePosixPath(n).name.lower()):return 'name'
    if not 0<x.size<=102400:return 'size'
    return ''

def inputs(cache,out):
    import yaml
    groups=[];ledger=[];actual={}
    for k,repo,shas,_,_ in points(out):
        cfg,_=FILES[k]
        prefix='apps/dashboard/' if k=='A05' else ''
        settings=[];maps=[]
        for step,sha in enumerate(shas):
            with tarfile.open(snapshot_path(cache,k,sha)) as t:
                assert t.pax_headers['comment']==sha
                files={x.name.partition('/')[2]:x for x in t if x.isfile()}
                options=yaml.safe_load(t.extractfile(files[cfg]).read()) if cfg in files else {}
                assert set(options)<={'bracketSpacing','singleQuote','trailingComma'}
                settings.append(options)
                if step==0:
                    corpus={}
                    for n,x in sorted(files.items()):
                        if not n.startswith(prefix) or not n.lower().endswith(('.js','.jsx','.ts','.tsx')):continue
                        reason=screen(n,x)
                        if not reason:
                            raw=t.extractfile(x).read()
                            if allowed(raw):corpus[n]=raw
                            else:reason='encoding_or_generated'
                        ledger.append(dict(id=k,path=n,bytes=x.size,selection=reason or 'used'))
                    maps.append(corpus)
                else:
                    maps.append({n:t.extractfile(files[n]).read() for n in corpus if n in files})
        assert settings[0]==settings[3]
        assert settings[1]==settings[2]==dict(**settings[0],trailingComma='es5')
        versions=[r['resolved'] for r in rows(out/'milestones.csv') if r['id']==k]
        assert versions[1]==versions[2]==versions[3]
        groups.append(dict(id=k,settings=settings,versions=versions,
                           inputs=[(n,x.decode('utf8')) for n,x in corpus.items()]))
        for n in corpus:
            chain=[m.get(n) for m in maps]
            present=all(x is not None for x in chain)
            stable=present and len(set(chain[:3]))==1
            def h(x):return digest(x) if x is not None else ''
            actual[k,n]=dict(id=k,path=n,t0=h(chain[0]),t1=h(chain[1]),t2=h(chain[2]),t3=h(chain[3]),
                             complete=int(present),stable=int(stable),
                             actual_commas=int(comma_only(chain[2].decode(),chain[3].decode())) if present else '')
    (cache/'parent.json').write_text(json.dumps(groups),encoding='utf8')
    write(out/'parent-frame.csv',ledger)
    return actual

def summarize(table):
    data=[]
    for k in ('A05','A22'):
        for scope in ('complete','stable'):
            cohort=[r for r in table if r['id']==k and int(r[scope]) and not r['error']]
            c=Counter()
            for r in cohort:
                pred,obs=int(r['old_only']),int(r['actual_commas'])
                c['tp' if obs and pred else 'fp' if pred else 'fn' if obs else 'tn']+=1
                c['exact']+=int(r['exact'])
                c['pre_as_is']+=r['old']==r['t0']
                c['pinned_as_is']+=r['pin']==r['t1']
                c['drop_equals_merge']+=r['drop']==r['t3']
                c['drop_delta']+=r['drop']!=r['pin']
            data.append(dict(id=k,scope=scope,n=len(cohort),tp=c['tp'],fp=c['fp'],fn=c['fn'],tn=c['tn'],
                exact=c['exact'],pre_as_is=c['pre_as_is'],pinned_as_is=c['pinned_as_is'],
                drop_equals_merge=c['drop_equals_merge'],drop_delta=c['drop_delta']))
    return data

def run(cache,out):
    evidence=inputs(cache,out)
    results=[]
    for i in [1,2]:
        saved=cache/f'parent-run-{i}.json'
        subprocess.run(['node',str(HERE/'parent.cjs'),str(cache),str(saved)],check=True,timeout=300)
        results.append(saved.read_bytes())
    assert results[0]==results[1]
    details=[]
    for r in json.loads(results[0]):
        obs=evidence.pop((r['id'],r['file']))
        assert obs['t0']==r['source']
        checks={x:r.get(x,'') for x in ('old','alt','pin','drop','old_only','new_only','error')}
        strict=not r['error'] and obs['stable'] and obs['actual_commas'] and (
            obs['t0']==r['old']==r['pin'] and obs['t3']==r['drop'] and r['new_only'])
        details.append(dict(**obs,**checks,exact=int(strict)))
    assert not evidence
    write(out/'parent-files.csv',details)
    table=summarize(details)
    write(out/'parent-summary.csv',table)
    print(*table,sep='\n')

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
