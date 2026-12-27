"""Resolve upstream versions by upload time. Never install project code in the driver env."""
import io
import json
import re
import sys
import tarfile
from pathlib import Path
from zipfile import ZipFile
from collect import HERE,read,digest,write_csv
import csv

def rows(path):
    with path.open(encoding='utf8',newline='') as fp: return list(csv.DictReader(fp))

def snapshot(cache,p,cutoff,idx):
    jf=cache/(p+'-index.json')
    if not jf.exists(): jf.write_bytes(read('https://pypi.org/pypi/'+p+'/json'))
    choices=[]
    suffix='py3-none-win_amd64.whl' if p=='ruff' else 'py3-none-any.whl'
    for v,files in json.loads(jf.read_bytes())['releases'].items():
        if not re.fullmatch(r'\d+\.\d+\.\d+',v): continue
        active=[f for f in files if not f['yanked'] and f['upload_time_iso_8601'][:10]<cutoff]
        candidates=[f for f in active if f['filename'].endswith(suffix)]
        if candidates:
            choices.append((min(f['upload_time_iso_8601'] for f in active),v,candidates[0]))
    when,v,wh=max(choices)
    assert wh['filename']==p+'-'+v+'-'+suffix
    return dict(project=p,step=idx,before=cutoff,version=v,uploaded=when,
        wheel=wh['filename'],wheel_sha256=wh['digests']['sha256'],url=wh['url'])

def package(cache,r):
    f=cache/r['wheel']
    if not f.exists():
        assert r['url'].startswith('https://files.pythonhosted.org/')
        raw=read(r['url'])
        assert digest(raw)==r['wheel_sha256']
        f.write_bytes(raw)
    assert digest(f.read_bytes())==r['wheel_sha256']
    dest=cache/('wheel-'+r['wheel_sha256'][:16])
    with ZipFile(f) as z:
        for n in z.namelist():
            assert not Path(n).is_absolute() and '..' not in Path(n).parts and not Path(n).drive
        if not dest.exists(): z.extractall(dest)
        for n in z.namelist():
            if not n.endswith('/'): assert (dest/n).read_bytes()==z.read(n)
    return dest.resolve()

def black_tag(cache,r):
    url=f"https://codeload.github.com/psf/black/tar.gz/refs/tags/{r['version']}"
    f=cache/('black-'+r['version']+'-source.tgz')
    if not f.exists(): f.write_bytes(read(url))
    with tarfile.open(f) as t:
        sha=t.pax_headers['comment']
        assert re.fullmatch(r'[a-f0-9]{40}',sha)
        body={m.name.partition('/')[2]:t.extractfile(m).read() for m in t if m.isfile()
              and m.name.partition('/')[2].startswith(('tests/data/','src/black/'))}
    site=package(cache,r)
    assert body['src/black/__init__.py']==(site/'black/__init__.py').read_bytes()
    r.update(tag_url=url,commit=sha,tag_sha256=digest(f.read_bytes()))
    return body

def retrieve(cache,level,out):
    cache.mkdir(exist_ok=True,parents=True)
    out.mkdir(exist_ok=True,parents=True)
    if level=='start':
        r=snapshot(cache,'ruff','2024-07-01',0)
        path=package(cache,r)
        print(r['project'],r['version'],[f.name for f in path.rglob('*.exe')])
        write_csv(out/'ruff.csv',[r])
    cutoff=['2024-01-01','2024-07-01','2025-01-01','2025-07-01','2026-01-01']
    black=[]
    for idx,cut in enumerate(cutoff if level=='full' else cutoff[:1]):
        r=snapshot(cache,'black',cut,idx)
        body=black_tag(cache,r)
        print(r['project'],r['version'],len(body),flush=True)
        black.append(r)
    write_csv(out/('black-start.csv' if level=='start' else 'black.csv'),black)

if __name__=='__main__':
    assert sys.argv[2] in ('start','full')
    retrieve(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]) if len(sys.argv)>3 else HERE)
