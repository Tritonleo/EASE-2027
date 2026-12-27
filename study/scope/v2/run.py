"""Replay only verified releases, in fresh workspaces. No downloading."""
import os
import sys
import subprocess
from pathlib import Path
import json
import tempfile
import argparse
from concurrent.futures import ThreadPoolExecutor
from assets import releases,unpack,HERE
from cases import CASES,PROJECTS

def save(path,x):
    path.write_bytes((json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode())

def call(site,project,arm,python,extra=None):
    with tempfile.TemporaryDirectory() as tmp:
        env={k:v for k,v in os.environ.items() if not k.startswith(('PYTHON','SQLFLUFF','ISORT','YAMLLINT','MKDOCS','PYTEST','GITHUB_'))}
        env.update(HOME=tmp,USERPROFILE=tmp,APPDATA=tmp,LOCALAPPDATA=tmp,XDG_CONFIG_HOME=tmp,
            PYTHONUTF8='1',PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',
            LANG='C.UTF-8',LC_ALL='C.UTF-8',COLUMNS='100',TERM='dumb',TZ='UTC',NO_COLOR='1')
        script='probe.py' if extra is None else 'extract_case.py'
        r=subprocess.run([str(python),'-B','-P','-X','utf8',str(HERE/script),str(site),project,arm],
            cwd=tmp,capture_output=True,input=extra,env=env,timeout=150)
        if r.returncode:
            raise RuntimeError((r.stdout[-200:]+r.stderr[-1300:]).decode('utf8',errors='replace'))
        return json.loads(r.stdout)

def execute(cache,out,phase,env_m=None):
    out.mkdir(exist_ok=False,parents=True)
    jobs=[]
    for r in releases(phase=='baseline'):
        p=r['project']
        site=unpack(cache,r)
        for arm in (['official','personal','withdrawn'] if phase=='baseline'
                    else ['official'] if phase=='official' else ['personal','withdrawn']):
            jobs.append((p,r['checkpoint'],site,arm))
    def job(item):
        p,idx,site,arm=item
        python=env_m if env_m and p=='mkdocs' else sys.executable
        try:
            result=call(site,p,arm,python)
            save(out/f'{p}-{idx}-{arm}.json',result)
            return 0
        except Exception as e:
            print(p,idx,arm,str(e)[-770:],flush=True)
            return 1
    with ThreadPoolExecutor(max_workers=4) as pool:
        errors=sum(pool.map(job,jobs))
    print(phase,len(jobs),'jobs, failures:',errors)
    if errors: raise SystemExit(1)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('cache',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('phase',choices=['baseline','official','personal'])
    ap.add_argument('--mkdocs-python',type=Path)
    a=ap.parse_args()
    execute(a.cache.resolve(),a.out.resolve(),a.phase,a.mkdocs_python.resolve() if a.mkdocs_python else None)
