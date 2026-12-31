"""Check first upgrade diff in old cached cohorts, without fetching missing Git objects."""
import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

V = Path(__file__).resolve().parent
WORK = Path(sys.argv[1]).resolve()


def rows(file):
    with file.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def scan(item):
    n,r = item
    tag = r['id']
    cmd = ['git','--no-lazy-fetch','-C',str(WORK/n/'window'/(tag+'.git')),
           'diff','--no-ext-diff','--no-textconv','--no-renames','-U6',r['parent'],r['upgrade'],
           '--','*.ts','*.tsx',':(exclude)*.d.ts']
    proc = subprocess.run(cmd,capture_output=True,env=dict(os.environ,GIT_ALLOW_PROTOCOL='file'),timeout=35)
    t = proc.stdout.decode('utf-8','replace')
    chunks = []
    for patch in t.split('diff --git ')[1:]:
        for hunk in re.split(r'(?m)^@@ ',patch)[1:]:
            if re.search(r'\bcatch\b',hunk) and re.search(r'(?m)^[+-].*\b(?:catch|return|throw|reject|resolve|if|instanceof|message|err|error|Error)\b',hunk):
                chunks.append(patch.splitlines()[0]+'\n'+hunk)
    if not proc.returncode and chunks:
        (WORK/'v23'/f'{tag}.txt').write_bytes('\n'.join(chunks).encode())
    return dict(id=tag,repo=r['repo'],parent=r['parent'],upgrade=r['upgrade'],ts=r['new_ts'],
                status='missing' if proc.returncode else 'checked',hunks='' if proc.returncode else len(chunks),
                sha256='' if proc.returncode else hashlib.sha256(proc.stdout).hexdigest())


jobs = [(n,r) for n in ('v8','v9') for path in sorted((V.parent/n).glob('*history.csv'))
        for r in rows(path) if r['status']=='ok' and r['before_strict']=='true']
(WORK/'v23').mkdir(exist_ok=True)
with ThreadPoolExecutor(3) as pool:
    data = list(pool.map(scan,jobs))
with (WORK/'v23/local.csv').open('w',encoding='utf-8',newline='') as f:
    w = csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(data)
print([(r['id'],r['hunks']) for r in data])
