"""Prepare only plain files for offline measurement. Downloads are explicit, integrity pinned."""
import argparse
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import build_opener, HTTPRedirectHandler

V = Path(__file__).resolve().parent
REFS = {'A':'62fec880948ed81c288c61d9d211ea2aede42fed','H':'188016edcfbb7167cd48191375dab75c850e6ab0'}
REPO = 'sepulsa/post-integration-action'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write_csv(path, data):
    with path.open('w',encoding='utf8',newline='') as f:
        wr = csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(data)


def sources(work,ref):
    cmd=['git','--no-lazy-fetch','-C',str(work/'v8/window/P076.git')]
    env=dict(os.environ,GIT_ALLOW_PROTOCOL='file')
    ls=subprocess.check_output(cmd+['ls-tree','-r',REFS[ref],'--','src','package.json','tsconfig.json','package-lock.json'],env=env,timeout=30).decode()
    paths = {}
    for row in ls.splitlines():
        mode,kind,oid,path=row.split()
        assert mode in ('100644','100755') and kind=='blob' and re.fullmatch(r'[\w./-]+',path) and '..' not in path
        paths[path]=oid
    data=io.BytesIO(subprocess.check_output(cmd+['cat-file','--batch'],env=env,timeout=30,
                                            input=('\n'.join(paths.values())+'\n').encode()))
    files={}
    for path,oid in paths.items():
        header=data.readline().decode().split()
        assert len(header)==3 and header[:2]==[oid,'blob'],path
        files[path]=data.read(int(header[2]))
        assert data.read(1)==b'\n'
    return files,[dict(ref=ref,repo=REPO,commit=REFS[ref],path=p,blob=paths[p],sha256=sha(b)) for p,b in files.items()]


def packages(files):
    lock = json.loads(files['package-lock.json'])['packages']
    # Full production imports plus visible top-level @types and their dependencies.
    names = set(json.loads(files['package.json'])['dependencies'])-{'patch-package'}
    paths = {'node_modules/'+k for k in names|{'typescript'}}
    paths.update(p for p in lock if p.startswith('node_modules/@types/') and p.count('/')==2)
    todo = sorted(paths)
    while todo:
        path=todo.pop()
        for dep in lock[path].get('dependencies',{}):
            parent=path
            while True:
                trial=(parent+'/' if parent else '')+'node_modules/'+dep
                if trial in lock:
                    break
                assert parent,dep
                parent=parent.rpartition('node_modules/')[0].rstrip('/')
            if trial not in paths:
                paths.add(trial)
                todo.append(trial)
    answer=[]
    for path in sorted(paths):
        info=lock[path]
        name=path.split('node_modules/')[-1]
        version=info['version']
        assert re.fullmatch(r'(@[\w.-]+/)?[\w.-]+',name) and '..' not in path
        url=f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz"
        assert info['resolved']==url and info['integrity'].startswith(('sha512-','sha1-')),path
        answer.append(dict(path=path,name=name,version=version,url=url,integrity=info['integrity']))
    return answer


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('Unexpected redirect')


def cached(work,item,download=False):
    url=item['url']
    name=sha(url.encode())+'.tgz'
    cache=work/'v23/npm'/name
    paths=[cache,*sorted(work.glob('v*/npm/'+name))]
    algo,expected=item['integrity'].split('-',1)
    def check(b):
        return base64.b64encode(hashlib.new(algo,b).digest()).decode()==expected
    for path in paths:
        if path.is_file():
            data=path.read_bytes()
            assert check(data),item['name']
            return data
    if not download:
        raise FileNotFoundError(name)
    assert re.fullmatch(r'https://registry\.npmjs\.org/(?:@[\w.-]+/)?[\w.-]+/-/[\w.+-]+\.tgz',url)
    for attempt in range(2):
        try:
            with build_opener(NoRedirect).open(url,timeout=22) as f:
                data=f.read(24*1024*1024)
            assert check(data)
            cache.write_bytes(data)
            return data
        except OSError:
            if attempt:
                raise
            time.sleep(3)


def unpack(dest,item,data):
    root=dest/item['path']
    assert root.resolve().is_relative_to(dest)
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
        for m in tar:
            if not m.isfile() or not m.name.endswith(('.js','.json','.d.ts','.cjs')):
                continue
            parts=PurePosixPath(m.name).parts[1:]
            assert parts and all(re.fullmatch(r'[\w@.+-]+',p) and p!='..' for p in parts)
            path=root.joinpath(*parts)
            assert path.resolve().is_relative_to(root) and not path.exists()
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(tar.extractfile(m).read())
    meta=json.loads((root/'package.json').read_bytes())
    assert (meta['name'],meta['version'])==(item['name'],item['version'])


def prep(work,download):
    dst=work/'v23'
    (dst/'npm').mkdir(exist_ok=True,parents=True)
    source_rows=[]
    pkg=[]
    sources_by_ref={}
    for ref in REFS:
        files,items=sources(work,ref)
        sources_by_ref[ref]=files
        source_rows.extend(items)
        pkg.extend(dict(ref=ref,**x) for x in packages(files))
    write_csv(dst/'sources.csv',source_rows)
    uniq={item['url']:item for item in pkg}
    def one(u):
        b=cached(work,uniq[u],download)
        return sha(b)
    with ThreadPoolExecutor(3) as pool:
        digests=dict(zip(uniq,pool.map(one,uniq)))
    for row in pkg:
        row['sha256']=digests[row['url']]
    write_csv(dst/'packages.csv',pkg)
    print('prepared',len(source_rows),len(pkg),len(uniq),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    parser=argparse.ArgumentParser()
    parser.add_argument('work',type=Path)
    parser.add_argument('--download',action='store_true')
    args=parser.parse_args()
    prep(args.work.resolve(),args.download)
