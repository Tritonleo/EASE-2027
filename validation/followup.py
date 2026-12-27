"""Exploratory checks chosen after the frozen replay. Never overwrite the primary run."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from xml.etree import ElementTree as ET
import zipfile

from run import ENV, PY, execute, load_csv, merge, prepare, save, verified
from seeds import FILES, replace, seed
from releases_v1 import HERE, digest


def markdown(cache, versions):
    # Counterfactual: put only the nearby comment and docstring back at 3.4.4.
    # Preserve all other changes and compare the merged bytes to a reseeded 3.5.
    vs=[r for r in versions if r['project']=='M']
    def load(i):
        with zipfile.ZipFile(verified(vs[i],cache,'wheel')) as z:
            return z.read(FILES['M2']).decode().replace('\r\n','\n')
    base,new=load(2),load(3)
    rule=r"LINE_BREAK_RE = r'  \n'"
    before='# two spaces at end of line\n'+rule
    after=rule+'\n""" Match two spaces at end of line. """'
    if before not in base:
        raise ValueError('old context')
    control=replace(new,after,before)
    with tempfile.TemporaryDirectory() as d:
        jobs=prepare('M2',vs[:3],cache,Path(d))
        local=jobs[-1][2]
        assert local==seed('M2',base)
        _,n=merge(Path(d),local,base,new)
        resolved,m=merge(Path(d),local,base,control)
        restored=replace(resolved,seed('M2',before),seed('M2',after))
    assert n==1 and m==0 and restored==seed('M2',new)
    meta=dict(task='M2',arm='source',step=3,version=vs[3]['version'])
    result=execute((meta,vs[3],restored),cache,True)
    return dict(original=n,local_doc_reverted=m,old_rule=rule,
                reseed_sha256=digest(restored.encode()),after_restoration=result)


def pygments(job, cache):
    meta,row,patch=job
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        with zipfile.ZipFile(verified(row,cache,'wheel')) as z:
            z.extractall(root)
        if patch is not None:
            (root/FILES['P1']).write_bytes(patch.encode())
        # A distinct, unconfigured lexer provides a stricter boundary.
        code="""import pathlib, sys, json
sys.path.insert(0,str(pathlib.Path.cwd()))
import pygments
assert pathlib.Path(pygments.__file__).resolve().is_relative_to(pathlib.Path.cwd())
from pygments.lexers.data import JsonLdLexer
print(json.dumps([(str(t),s) for t,s in JsonLdLexer().get_tokens('{"@id": "urn:x"}')]))"""
        observed=json.loads(subprocess.check_output([*PY,'-c',code],cwd=root,env=ENV,timeout=60))
        record=dict(jsonld=observed)
        if not meta['step']:
            return record
        with tarfile.open(verified(row,cache,'sdist')) as archive:
            for obj in archive:
                name=obj.name.split('/',1)[-1]
                if not obj.isfile():
                    continue
                if name in ('tests/__init__.py','tests/conftest.py','tests/snippets/conftest.py') or (
                    name.startswith('tests/snippets/json/test_') and name.endswith('.txt') and
                    len(name.split('/'))==4):
                    target=root/name
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(archive.extractfile(obj).read())
        cmd=code.split('from pygments.lexers.data')[0]+'import pytest; sys.exit(pytest.main(sys.argv[1:]))'
        result=subprocess.run([*PY,'-c',cmd,'-q','--tb=short','-p','no:cacheprovider',
                               '--junitxml=report.xml','tests/snippets/json'],
                              cwd=root,env=ENV,capture_output=True,timeout=90)
        if result.returncode not in (0,1):
            raise RuntimeError(result.stdout[-1000:],result.stderr[-300:])
        cases=ET.parse(root/'report.xml').findall('.//testcase')
        assert cases and not any(c.find('error') is not None or c.find('skipped') is not None for c in cases)
        record['cases']=sorted(c.get('classname','')+'::'+c.get('name','') for c in cases)
        record['failures']=sorted(c.get('classname','')+'::'+c.get('name','')
                                  for c in cases if c.find('failure') is not None)
        assert len(record['cases'])==len(set(record['cases']))
        return record


def main(cache,out):
    versions=load_csv(HERE/'window.csv')
    if out.exists():
        raise FileExistsError(out)
    result={'M2':markdown(cache,versions)}
    with tempfile.TemporaryDirectory() as d:
        jobs=prepare('P1',[r for r in versions if r['project']=='P'],cache,Path(d))
    jobs=[j for j in jobs if j[0]['arm']!='adapter']
    with ThreadPoolExecutor(max_workers=3) as pool:
        for job,obs in zip(jobs,pool.map(lambda j:pygments(j,cache),jobs)):
            m=job[0]
            key='P1-'+str(m['step'])+'-'+m['arm']
            print(key,len(obs.get('cases',[])),len(obs.get('failures',[])),flush=True)
            result[key]=obs
    save(out,result)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
