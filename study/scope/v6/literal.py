"""A separate post-hoc subset. Replace one static export in memory only after a strict AST check."""
from pair6 import HERE,rows,write,parallel,chosen,collect,ACCEPT
from cohort import state
from track import run_format,project
from functools import lru_cache
from pathlib import Path
import json,sys,subprocess

B=HERE/'literal'
NAMES={prefix+'.'+ext for prefix in ('.prettierrc','prettier.config') for ext in ('cjs','js')}

@lru_cache(maxsize=64)
def parse(cache,data):
    result=subprocess.run(['node',str(HERE/'literal.cjs'),str(cache)],input=data,capture_output=True,check=True,timeout=25)
    return json.loads(result.stdout)

def reader(cache):
    def inspect(m,raw):
        scripts=sorted(NAMES & set(m))
        if len(scripts)!=1 or '.prettierrc.json' in m:return state(m,raw)
        name=scripts[0]
        obj=parse(cache,raw[m[name]])
        if obj is None:return state(m,raw)
        alt=m.copy();oid=alt.pop(name)
        alt['.prettierrc.json']='static_payload'
        info,cfg=state(alt,dict(raw,static_payload=json.dumps(obj).encode()))
        if cfg is not None:info['source']=name
        return info,cfg
    return inspect

def prepare(cache,out):
    base={r['id']:r for r in chosen()}
    picks=[base[r['id']] for r in rows(HERE/'cohort.csv') if 'external_format' in (r['old_source'],r['new_source'])]
    packets=cache/'b'
    subprocess.run(['node',str(HERE/'literal.cjs'),str(packets),'test'],check=True)
    inspect=reader(packets)
    stat=parallel(picks,lambda r:collect(cache,r,inspect,packets),workers=3)
    assert len(stat)==len(picks)
    cohort,ledgers=zip(*stat)
    out.mkdir(exist_ok=True,parents=True)
    write(out/'cohort.csv',cohort)
    write(out/'inputs.csv',[x for batch in ledgers for x in batch])
    versions=sorted({r[k] for r in cohort if r['files'] for k in ('old_version','new_version')})
    deps={'@babel/parser':'7.26.10',**{'fmt-'+v.replace('.','-'):'npm:prettier@'+v for v in versions}}
    pkg=dict(name='v6-static-options',private=True,dependencies=deps)
    (out/'package.json').write_bytes((json.dumps(pkg,indent=2)+'\n').encode())
    print([(r['id'],r['group'],r['files'],r['unchanged']) for r in cohort])

def run(cache,out,skip=False):
    base={r['id']:r for r in chosen()}
    jobs=[{**base[r['id']],**r} for r in rows(B/'cohort.csv') if r['group'] in ACCEPT]
    files=run_format(cache/'b',jobs,skip,B)
    write(out/'files.csv',files)
    inspect=reader(cache/'b')
    runs=parallel(jobs,lambda r:project(cache,r,{f['path']:f for f in files if f['id']==r['id']},inspect),workers=3)
    assert len(runs)==len(jobs)
    summary,events,edits=zip(*runs)
    write(out/'endpoints.csv',summary)
    write(out/'events.csv',[x for group in events for x in group])
    write(out/'edits.csv',[x for group in edits for x in group])
    print(summary)

if __name__=='__main__':
    if sys.argv[2]=='prepare':prepare(Path(sys.argv[1]),B)
    elif sys.argv[2]=='run':run(Path(sys.argv[1]),B,'--reuse' in sys.argv)
    else:raise ValueError('prepare or run')
