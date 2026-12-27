"""Fetch pinned wheels and test archives. Default scope is baseline only."""
import csv
import json
import sys
import zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
from screen import read, digest, HERE, REPOS, write_csv

def rows(path):
    with path.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))

def releases(baseline=False):
    return [r for r in rows(HERE.parent/'frame.csv') if r['status']=='baseline' or
            (not baseline and r['status']=='upgrade')]

def checked(cache,row,k):
    item=cache/row[k]
    if digest(item.read_bytes())!=row[k+'_sha256']:
        raise ValueError(item)
    return item

def unpack(cache,row):
    root=cache/('site-'+row['wheel_sha256'][:16])
    path=checked(cache,row,'wheel')
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.startswith('/') or '..' in Path(n).parts or Path(n).drive:
                raise ValueError(n)
        if not root.is_dir():
            z.extractall(root)
        for n in z.namelist():
            if not n.endswith('/') and (root/n).read_bytes()!=z.read(n):
                raise ValueError(n)
    return root.resolve()

def fetch(cache,all_steps):
    cache.mkdir(parents=True,exist_ok=True)
    def job(r):
        for k in ('wheel','sdist'):
            path=cache/r[k]
            if not path.exists():
                idx=cache/(r['project']+'-index.json')
                if not idx.exists():
                    idx.write_bytes(read(r['metadata']))
                files=json.loads(idx.read_bytes())['releases'][r['version']]
                url,=[x['url'] for x in files if x['filename']==r[k]]
                if not url.startswith('https://files.pythonhosted.org/') or path.name!=r[k]:
                    raise ValueError(url)
                data=read(url)
                if digest(data)!=r[k+'_sha256']:
                    raise ValueError(url)
                path.write_bytes(data)
            checked(cache,r,k)
        unpack(cache,r)
        print(r['project'],r['version'],flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(job,releases(not all_steps)))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('cache',type=Path)
    ap.add_argument('--all',action='store_true')
    a=ap.parse_args()
    fetch(a.cache,a.all)
