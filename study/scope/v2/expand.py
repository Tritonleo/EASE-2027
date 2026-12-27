"""X1. Reuse baseline data only. No test module import, and no copies of inputs in Git."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import os
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent))
from assets import rows,write_csv,digest,HERE,releases,unpack

def corpus(cache):
    tag,=[r for r in rows(HERE/'lineage.csv') if r['project']=='yamllint' and r['checkpoint']=='0']
    path=cache/tag['archive']
    assert digest(path.read_bytes())==tag['archive_sha256']
    data,items={},[]
    with tarfile.open(path) as archive:
        for m in sorted(archive.getmembers(),key=lambda x:x.name):
            name=m.name.partition('/')[2]
            if not m.isfile() or not Path(name).match('tests/rules/test_*.py'): continue
            tree=ast.parse(archive.extractfile(m).read())
            for x in sorted((n for n in ast.walk(tree) if isinstance(n,ast.Call)),key=lambda n:n.lineno):
                if not (isinstance(x.func,ast.Attribute) and x.func.attr=='check'
                        and isinstance(x.func.value,ast.Name) and x.func.value.id=='self'): continue
                value=x.args[0] if x.args else None
                key=''
                status='skip_'+type(value).__name__
                if isinstance(value,ast.Constant) and isinstance(value.value,str):
                    key=digest(value.value.encode())
                    status='repeat' if key in data else 'include'
                    data[key]=value.value
                items.append(dict(path=name,line=x.lineno,sha256=key,status=status))
    return data,items

def worker(site,arm):
    sys.path.insert(0,site)
    import yamllint
    from probe import lint
    if not Path(yamllint.__file__).resolve().is_relative_to(site): raise ValueError(site)
    output={}
    for key,text in json.load(sys.stdin).items():
        try:
            raw,fields=lint('Y1',dict(text=text),arm=='personal')
            output[key]=dict(raw=raw,fields=fields)
        except Exception as e:
            output[key]=dict(error=type(e).__module__+'.'+type(e).__name__)
    print(json.dumps(output,sort_keys=True))

def run(cache,out,phase,versions=None):
    data,items=corpus(cache)
    out.mkdir(parents=True,exist_ok=False)
    write_csv(out/'corpus.csv',items)
    jobs=[]
    for r in (releases() if versions is None else versions):
        if r['project']!='yamllint': continue
        site=unpack(cache,r)
        for arm in (['official'] if phase=='official' else ['personal','withdrawn']):
            jobs.append((r['checkpoint'],site,arm))
    def invoke(job):
        idx,site,arm=job
        with tempfile.TemporaryDirectory() as tmp:
            env={k:v for k,v in os.environ.items() if not k.startswith(('PYTHON','YAMLLINT','GITHUB_'))}
            env.update(HOME=tmp,USERPROFILE=tmp,APPDATA=tmp,LOCALAPPDATA=tmp,XDG_CONFIG_HOME=tmp,
                        PYTHONHASHSEED='0',PYTHONNOUSERSITE='1',LANG='C.UTF-8',LC_ALL='C.UTF-8',
                        TERM='dumb',TZ='UTC',COLUMNS='100',NO_COLOR='1')
            r=subprocess.run([sys.executable,'-B','-P','-X','utf8',str(HERE/'expand.py'),
                              'worker',str(site),arm],cwd=tmp,env=env,capture_output=True,
                              input=json.dumps(data).encode(),timeout=300)
            if r.returncode: raise RuntimeError(r.stderr[-800:])
            obs=json.loads(r.stdout)
            assert set(obs)==set(data)
            (out/f'{idx}-{arm}.json').write_bytes(r.stdout)
            print(idx,arm,len(obs),sum('error' in v for v in obs.values()),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(invoke,jobs))

if __name__=='__main__':
    if sys.argv[1]=='worker':
        worker(*sys.argv[2:])
    else:
        if sys.argv[3] not in ('official','personal'): raise ValueError(sys.argv[3])
        run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
