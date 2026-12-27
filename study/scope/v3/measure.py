"""One Black release per interpreter, formatting strings only. Save digests, AST field and errors."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inputs import collect,chains
from distfiles import HERE,package,digest,rows,write_csv

def worker(site,version):
    sys.path.insert(0,site)
    import black
    assert Path(black.__file__).resolve().is_relative_to(site) and black.__version__==version
    results={}
    mode=black.Mode()
    for key,text in json.load(sys.stdin).items():
        assert digest(text.encode())==key
        code=''
        try:
            code=black.format_str(text,mode=mode)
            tree=ast.parse(code)
            prior=chains(ast.parse(text))
            after=chains(tree)
            assert [k for k,_ in prior]==[k for k,_ in after], 'signature'
            results[key]=dict(output=digest(code.encode()),field=''.join(str(b) for _,b in after),error='')
        except Exception as ex:
            results[key]=dict(output=digest(code.encode()) if code else '',field='',
                              error=type(ex).__module__+'.'+type(ex).__name__)
    print(json.dumps(results,sort_keys=True))

def run(cache,manifest,session):
    from importlib.metadata import distributions,version
    from packaging.requirements import Requirement
    session.mkdir(parents=True,exist_ok=False)
    data,pool,inventory=collect(cache)
    assert len(data)==1159
    jobs=[]
    for r in manifest:
        site=package(cache,r)
        dist,=distributions(path=[str(site)])
        for item in dist.requires or []:
            req=Requirement(item)
            if req.marker and not req.marker.evaluate(): continue
            if version(req.name) not in req.specifier: raise ValueError((r['version'],item))
        jobs.append((site,r['version']))
    def do(job):
        site,v=job
        with tempfile.TemporaryDirectory() as tmp:
            env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP')}
            env.update(HOME=tmp,USERPROFILE=tmp,APPDATA=tmp,LOCALAPPDATA=tmp,NO_COLOR='1',
                       PYTHONHASHSEED='0',PYTHONNOUSERSITE='1',TZ='UTC',PYTHONUTF8='1')
            r=subprocess.run([sys.executable,'-B','-P','-X','utf8',str(HERE/'measure.py'),
                     'worker',str(site),v],cwd=tmp,env=env,input=json.dumps(data).encode(),
                     capture_output=True,timeout=420)
            if r.returncode: raise RuntimeError(r.stderr[-650:])
            readings=json.loads(r.stdout)
            assert set(readings)==set(data)
            items=[dict(version=v,key=k,**obs) for k,obs in readings.items()]
            write_csv(session/(v+'.csv'),items)
            print(v,len(items),sum(bool(i['error']) for i in items),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(do,jobs))

if __name__=='__main__':
    if sys.argv[1]=='worker': worker(*sys.argv[2:])
    else: run(Path(sys.argv[1]),rows(HERE/sys.argv[2]),Path(sys.argv[3]))
