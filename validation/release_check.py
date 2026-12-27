"""Exploratory witness selected from Markdown 3.4.4 AFTER V1. No change to V1 scores."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from run import ENV, PY, load_csv, prepare, save, verified
from seeds import FILES
from releases_v1 import HERE, digest

CHILD=r"""
import sys,pathlib,json
sys.path[:0]=[sys.argv[1],str(pathlib.Path.cwd())]
import markdown
from adapters import render_markdown
assert pathlib.Path(markdown.__file__).resolve().is_relative_to(pathlib.Path.cwd())
task,arm,image=sys.argv[2:]
combo=('# **Photo** '+image if task=='M1' else 'Photo\\\n'+image)
print(json.dumps([render_markdown(text,task,arm) for text in (image,combo)]))
"""


def witness(v,cache):
    path='tests/test_syntax/inline/test_raw_html.py'
    test='test_inline_html_backslashes'
    with tarfile.open(verified(v,cache,'sdist')) as t:
        file,=[m for m in t if m.name.endswith('/'+path)]
        src=t.extractfile(file).read()
    fn,=[n for n in ast.walk(ast.parse(src)) if isinstance(n,ast.FunctionDef) and n.name==test]
    call=fn.body[0].value
    assert call.func.attr=='assertMarkdownRenders'
    raw,expected=map(ast.literal_eval,call.args)
    assert expected=='<p>'+raw+'</p>'
    return dict(path=path,test=test,sha256=digest(src),input=raw,expected=expected)


def run(cache):
    versions=[v for v in load_csv(HERE/'window.csv') if v['project']=='M'][:3]
    assert [v['version'] for v in versions]==['3.4.2','3.4.3','3.4.4']
    data=witness(versions[2],cache)
    raw=data['input']
    data['expectations']={'M1':[raw,'# <strong>Photo</strong> '+raw],
                          'M2':[data['expected'],'<p>Photo<br />\n'+raw+'</p>']}
    frozen=json.loads((HERE/'results/observations.json').read_bytes())
    obs={}
    for task in ('M1','M2'):
        with tempfile.TemporaryDirectory() as d:
            jobs=prepare(task,versions,cache,Path(d))
        for meta,v,personal in jobs:
            if meta['step']==0:
                continue
            key=f"{task}-{meta['step']}-{meta['arm']}"
            assert meta==frozen[key]['meta']
            with tempfile.TemporaryDirectory() as d:
                folder=Path(d)
                with zipfile.ZipFile(verified(v,cache,'wheel')) as z:
                    z.extractall(folder)
                if personal is not None:
                    (folder/FILES[task]).write_bytes(personal.encode())
                obs[key]=json.loads(subprocess.check_output(
                    [*PY,'-c',CHILD,str(HERE),task,meta['arm'],raw],cwd=folder,env=ENV,timeout=45))
    data['outputs']=obs
    return data


def check(data):
    obs=data['outputs']
    for task in ('M1','M2'):
        assert obs[f'{task}-1-official'][0]!=data['expected']==obs[f'{task}-2-official'][0]
        for arm in ('source','adapter'):
            old,new=[obs[f'{task}-{i}-{arm}'] for i in (1,2)]
            assert all(a!=b==c for a,b,c in zip(old,new,data['expectations'][task],strict=True))
    print('One upstream witness, two tasks. Both arms adopt the 3.4.4 rendering on both inputs.')


if __name__=='__main__':
    if sys.flags.optimize:
        raise RuntimeError('Use normal Python without -O')
    path=HERE/'release_check.json'
    if len(sys.argv)==1:
        check(json.loads(path.read_bytes()))
    else:
        out=Path(sys.argv[2])
        if out.exists():
            raise FileExistsError(out)
        result=run(Path(sys.argv[1]).resolve())
        save(out,result)
        check(result)
        if path.exists() and path.read_bytes()!=out.read_bytes():
            raise ValueError('Release witness changed')
