"""Replay V1 offline with a fresh interpreter for each package/arm and test suite."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import difflib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from seeds import FILES, SUITES, seed
from scoring import grade
from releases_v1 import HERE, digest, write_csv

ENV={k:v for k,v in os.environ.items() if not k.startswith(('PYTEST_', 'PYTHON'))}
ENV.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', TERM='dumb', COLUMNS='100', NO_COLOR='1')
TASKS=['M1','M2','T1','T2','P1','P2']
PY=[sys.executable,'-I','-B','-X','utf8']


def load_csv(path):
    with path.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def save(path,data):
    path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode())


def merge(root,personal,base,new):
    for name,text in [('personal',personal),('base',base),('new',new)]:
        (root/name).write_bytes(text.encode())
    result=sp.run(['git','merge-file','-p','personal','base','new'],cwd=root,timeout=30,capture_output=True)
    if not 0<=result.returncode<=127:
        raise RuntimeError(result.stderr)
    return result.stdout.decode('utf8'),result.returncode


def verified(row, cache, kind):
    asset=cache/row[kind]
    if digest(asset.read_bytes())!=row[kind+'_sha256']:
        raise ValueError(asset)
    return asset


def prepare(task, versions, cache, out):
    # Only the source-patch arm needs the target file and a three-way merge.
    jobs=[]
    stopped=False
    base=personal=None
    for version in versions:
        i=int(version['step'])
        project=task[0]
        frozen=dict(task=task,version=version['version'],step=i)
        wheel=verified(version,cache,'wheel')
        jobs.append((dict(**frozen,arm='official'),version,None))
        if task not in FILES:
            continue
        jobs.append((dict(**frozen,arm='adapter'),version,None))
        path=FILES[task]
        header=dict(**frozen,arm='source')
        if stopped:
            jobs.append((dict(header,stage='stopped'),version,None))
            continue
        with zipfile.ZipFile(wheel) as z:
            if path not in z.namelist():
                jobs.append((dict(header,stage='missing_file'),version,None))
                stopped=True
                continue
            new=z.read(path).decode('utf8').replace('\r\n','\n')
        meta=dict(upstream=digest(new.encode()),changed=int(base!=new) if i else '')
        if i==0:
            personal,n=seed(task,new),0
        else:
            with tempfile.TemporaryDirectory() as d:
                personal,n=merge(Path(d),personal,base,new)
        base=new
        delta=''.join(difflib.unified_diff(new.splitlines(True),personal.splitlines(True),
                                           fromfile='a/'+path,tofile='b/'+path))
        if n or i==0:
            (out/(task+('-conflict.txt' if n else '-seed.diff'))).write_bytes(delta.encode())
        stopped=bool(n)
        stage='conflict' if n else ('merged' if i else 'seed')
        jobs.append((dict(header,**meta,stage=stage,source=digest(personal.encode()),conflicts=n),
                     version,None if n else personal))
    return jobs


def suite(folder,task,row,cache):
    tests=SUITES[task[0]]
    wanted={s for s in tests if s.endswith('.py')}
    found=set()
    with tarfile.open(verified(row,cache,'sdist')) as archive:
        for m in archive:
            name=m.name.split('/',1)[-1]
            if m.isfile() and name in wanted:
                target=folder/name
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(archive.extractfile(m).read())
                found.add(name)
    if found!=wanted:
        return dict(status='missing_test',missing=sorted(wanted-found))
    mod={'T':'prettytable','M':'markdown','P':'pygments'}[task[0]]
    command=('import sys, pathlib; sys.path.insert(0,str(pathlib.Path.cwd())); '
             'pkg=__import__(sys.argv.pop(1)); '
             'assert pathlib.Path(pkg.__file__).resolve().is_relative_to(pathlib.Path.cwd()); '
             'import pytest; raise SystemExit(pytest.main(sys.argv[1:]))')
    plugins=[]
    if task[0]=='T':
        # The two distributions share a module / entry-point name. Use the
        # explicit pytest11 entry point corresponding to the suite's import.
        code=(folder/'tests/test_prettytable.py').read_text(encoding='utf8')
        plugins=['-p','pytest_lazyfixture' if 'from pytest_lazy_fixtures import' in code else 'lazy-fixture']
    r=sp.run([*PY,'-c',command,mod,'-q','--tb=short','-p','no:cacheprovider',*plugins,
              '--junitxml=report.xml',*tests],cwd=folder,capture_output=True,env=ENV,timeout=120)
    if r.returncode not in (0,1):
        print(task,row['version'],r.stdout.decode('utf8',errors='replace')[-900:],
              r.stderr.decode('utf8',errors='replace')[-400:],flush=True)
        return dict(status='collection_or_env',exit=r.returncode)
    nodes=ET.parse(folder/'report.xml').findall('.//testcase')
    def names(tag):
        return sorted(n.get('classname','')+'::'+n.get('name','') for n in nodes if n.find(tag) is not None)
    return dict(status='ok' if nodes and not names('error') else 'error',count=len(nodes),
                failures=names('failure'),skipped=names('skipped'),errors=names('error'),
                ids=digest(json.dumps(names_all(nodes),sort_keys=True).encode()))


def names_all(nodes):
    return sorted(n.get('classname','')+'::'+n.get('name','') for n in nodes)


def execute(job,cache,testing):
    meta,version,source=job
    task,arm=meta['task'],meta['arm']
    group=task[0]+str(meta['step'])
    result={'meta':meta}
    if arm=='source' and source is None:
        return result
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        with zipfile.ZipFile(verified(version,cache,'wheel')) as z:
            z.extractall(folder)
        if arm=='source':
            path=folder/FILES[task]
            path.write_bytes(source.encode())
        def probe(mode):
            r=sp.run([*PY,str(HERE/'probe_v1.py'),str(folder),task,mode],
                     cwd=folder,env=ENV,capture_output=True,timeout=60)
            if r.returncode:
                print(task,version['version'],arm,r.stderr.decode('utf8',errors='replace')[-600:],flush=True)
                return dict(error=r.stderr.decode('utf8',errors='replace').splitlines()[-1].split(':')[0])
            return json.loads(r.stdout)
        result['actual']=probe(arm)
        if arm!='official':
            if arm=='source':
                with zipfile.ZipFile(cache/version['wheel']) as z:
                    path.write_bytes(z.read(FILES[task]))
            result['withdrawn']=probe('official')
            if arm=='source':
                path.write_bytes(source.encode())
        # Original tests exercise package code. For unchanged packages reuse one official suite per release.
        if testing and (arm=='source' or (arm=='official' and task.endswith('1'))):
            result['suite']=suite(folder,task,version,cache)
            print(group,arm,task,result['suite'].get('count',result['suite']['status']),
                  len(result['suite'].get('failures',[])),flush=True)
    return result


def collate(results, out):
    observations={}
    suites={}
    for r in results:
        meta=r['meta']
        task,step,arm=meta['task'],meta['step'],meta['arm']
        key=f'{task}-{step}-{arm}'
        observations[key]={k:v for k,v in r.items() if k!='suite'}
        if 'suite' in r:
            suites[key if arm=='source' else f'{task[0]}-{step}']=r['suite']
    save(out/'observations.json',observations)
    save(out/'suites.json',suites)
    rows=[]
    for key,r in observations.items():
        m=r['meta']
        task,step,arm=m['task'],m['step'],m['arm']
        actual=r.get('actual')
        ref=observations[f'{task}-{step}-official']['actual']
        score=dict(visible='',held='',boundary='',miss='',eligible='')
        withdrawn=''
        if actual is None:
            state=m['stage']
        elif 'error' in ref:
            state='environment'
        elif 'error' in actual:
            state='runtime'
        else:
            score=grade(task,actual,ref)
            if arm!='official':
                withdrawn=int(r['withdrawn']==ref)
            state=('ok' if score['eligible'] else 'unmet' if arm=='official' else
                   'boundary' if not score['boundary'] else 'loss' if not score['held'] else 'visible_only')
        ref_key=f'{task[0]}-{step}'
        suite_key=key if arm=='source' else ref_key
        up=suites.get(ref_key,{})
        test=suites.get(suite_key,{})
        delta=''
        if test.get('status')==up.get('status')=='ok' and test['ids']==up['ids'] and test['skipped']==up['skipped']:
            delta=len(set(test['failures'])-set(up['failures']))
        rows.append(dict(task=task,step=step,version=m['version'],arm=arm,stage=m.get('stage',''),
                         changed=m.get('changed',''),state=state,**score,withdrawn=withdrawn,
                         suite=suite_key if test else '',tests=test.get('count',''),added_failures=delta))
    write_csv(out/'trace.csv',rows)
    for task in TASKS:
        print(task,[(row['arm'],row['state'],row['miss']) for row in rows if row['task']==task and row['step']==0])


def run(cache,out,baseline=False,probes_only=False,workers=4):
    versions=load_csv(HERE/('baseline.csv' if baseline else 'window.csv'))
    out.mkdir(parents=True,exist_ok=False)
    assert [v for v in versions if v['step']=='0']==load_csv(HERE/'baseline.csv')
    jobs=[job for t in TASKS for job in prepare(t,[v for v in versions if v['project']==t[0]],cache,out)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        records=list(pool.map(lambda j: execute(j,cache,not probes_only),jobs))
    collate(records,out)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('cache',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--baseline',action='store_true')
    ap.add_argument('--probes-only',action='store_true')
    ap.add_argument('--workers',type=int,default=4)
    a=ap.parse_args()
    run(a.cache.resolve(),a.out,a.baseline,a.probes_only,a.workers)
