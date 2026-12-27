"""Select only the baseline until the patches are frozen. Cache verified wheel/sdist files."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'study'))
from sources import digest, read, write_csv

NAMES={'M':'Markdown','T':'prettytable','P':'Pygments'}


def fetch(row, cache):
    for kind in ['wheel','sdist']:
        name = row[kind]
        if not name:
            continue
        url = row[kind+'_url']
        if not url.startswith('https://files.pythonhosted.org/') or Path(name).name != name:
            raise ValueError(url)
        path=cache/name
        b=path.read_bytes() if path.exists() else read(url)
        if digest(b)!=row[kind+'_sha256']:
            raise ValueError(name)
        if not path.exists():
            path.write_bytes(b)
    print(row['project'],row['step'],row['version'],flush=True)


def choose(p, cache, limit):
    index = cache/(p+'-pypi.json')
    if not index.exists():
        index.write_bytes(read('https://pypi.org/pypi/'+NAMES[p]+'/json'))
    releases=[]
    for version, artifacts in json.loads(index.read_bytes())['releases'].items():
        valid=[a for a in artifacts if not a['yanked']]
        if not re.fullmatch(r'\d+(?:\.\d+)+',version) or not valid:
            continue
        stamp=min(a['upload_time_iso_8601'] for a in valid)
        if stamp[:10]>='2023-01-01':
            releases.append((stamp,version,valid))
    rows=[]
    for i,(stamp,v,files) in enumerate(sorted(releases)[:limit]):
        row=dict(project=p,step=i,version=v,released=stamp)
        for k,kind in [('wheel','bdist_wheel'),('sdist','sdist')]:
            match=[a for a in files if a['packagetype']==kind and
                   (kind=='sdist' or a['filename'].endswith('none-any.whl'))]
            if not match and kind=='bdist_wheel':
                raise ValueError((p,v,'No universal wheel'))
            a=match[0] if match else {}
            row[k]=a.get('filename','')
            row[k+'_sha256']=a.get('digests',{}).get('sha256','')
            row[k+'_url']=a.get('url','')
        rows.append(row)
    return rows


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('cache',type=Path)
    ap.add_argument('--select',choices=['baseline','window'])
    args=ap.parse_args()
    args.cache.mkdir(exist_ok=True,parents=True)
    if args.select:
        limit=1 if args.select=='baseline' else 7
        rows=[r for p in NAMES for r in choose(p,args.cache,limit)]
        write_csv(args.cache/(args.select+'.csv'),rows)
    else:
        with (HERE/'window.csv').open(encoding='utf8') as f:
            rows=list(csv.DictReader(f))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda r:fetch(r,args.cache),rows))
