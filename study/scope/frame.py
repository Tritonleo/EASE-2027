"""V2 design only. Read PyPI metadata without downloading future code or tests."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sources import read, write_csv

REPOS = dict(sqlfluff='sqlfluff/sqlfluff',isort='PyCQA/isort',
             yamllint='adrienverge/yamllint',mkdocs='mkdocs/mkdocs')
CUTOFFS = ['2023-07-01','2024-01-01','2024-07-01','2025-01-01',
           '2025-07-01','2026-01-01','2026-07-01']


def generate(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for project,repo in REPOS.items():
        url='https://pypi.org/pypi/'+project+'/json'
        path=cache/(project+'-index.json')
        if not path.exists():
            path.write_bytes(read(url))
        candidates={}
        for version,assets in json.loads(path.read_bytes())['releases'].items():
            if not re.fullmatch(r'\d+(?:\.\d+)+',version):
                continue
            valid=[a for a in assets if not a['yanked']]
            if valid:
                stamp=min(a['upload_time_iso_8601'] for a in valid)
                candidates[stamp,version]=valid
        previous=None
        for step,cutoff in enumerate(CUTOFFS):
            key=max(k for k in candidates if k[0]<cutoff)
            stamp,label=key
            status='baseline' if not step else 'same' if label==previous else 'upgrade'
            row=dict(project=project,repo=repo,checkpoint=step,before_utc=cutoff,
                     uploaded_utc=stamp,version=label,status=status,metadata=url)
            for kind,tag in [('wheel','bdist_wheel'),('sdist','sdist')]:
                files=[a for a in candidates[key] if a['packagetype']==tag
                       and a['upload_time_iso_8601']<cutoff
                       and (kind=='sdist' or a['filename'].endswith('none-any.whl'))]
                asset=min(files,key=lambda a:a['filename']) if files else None
                row[kind]=asset['filename'] if asset else ''
                row[kind+'_sha256']=asset['digests']['sha256'] if asset else ''
            yield row
            previous=label


def audit(rows):
    for name,repo in REPOS.items():
        previous=None
        part=[r for r in rows if r['project']==name]
        for step,(cutoff,r) in enumerate(zip(CUTOFFS,part,strict=True)):
            expected='baseline' if not step else 'same' if previous==r['version'] else 'upgrade'
            if (r['before_utc']!=cutoff or r['uploaded_utc']>=cutoff or r['repo']!=repo or
                int(r['checkpoint'])!=step or expected!=r['status']):
                raise ValueError((name,step))
            for kind in ('sdist','wheel'):
                if not r[kind] or not re.fullmatch('[a-f0-9]{64}',r[kind+'_sha256']):
                    raise ValueError((name,step,kind))
            previous=r['version']
        print(name,' '.join(r['version'] for r in part))
    total=Counter(r['status'] for r in rows)
    if total!=dict(baseline=4,upgrade=17,same=7):
        raise ValueError(total)
    print(dict(total))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--metadata',type=Path,help='Optional local cache. Missing indexes are fetched from PyPI.')
    ap.add_argument('--out',type=Path,help='Save a fresh selection to an unused file.')
    args=ap.parse_args()
    if bool(args.metadata)!=bool(args.out):
        ap.error('Supply --metadata and --out together or neither.')
    if args.metadata:
        if args.out.exists():
            raise FileExistsError(args.out)
        rows=list(generate(args.metadata))
        args.out.parent.mkdir(exist_ok=True,parents=True)
        write_csv(args.out,rows)
    else:
        with (HERE/'frame.csv').open(encoding='utf8',newline='') as f:
            rows=list(csv.DictReader(f))
    audit(rows)
