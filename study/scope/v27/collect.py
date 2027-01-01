"""Fetch public commit patches only. Cache in a separate working directory, never import them."""
from pathlib import Path
import csv,sys,re,hashlib,urllib.request,urllib.error
from concurrent.futures import ThreadPoolExecutor
V=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def sha(b):return hashlib.sha256(b).hexdigest()
def frames():
    groups={}
    for r in read(V.parent/'v23/frame.csv'):
        if r['status']=='selected':
            assert re.fullmatch('[0-9a-f]{40}',r['sha']) and re.fullmatch(r'[\w.-]+/[\w.-]+',r['repo'])
            groups.setdefault(r['sha'],[]).append(r)
    return groups
def get(url,p,limit=4194304):
    if p.is_file():b=p.read_bytes()
    else:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Research-replay-27'}),timeout=18) as res:
            assert res.url.startswith(('https://github.com/','https://raw.githubusercontent.com/','https://api.github.com/'))
            b=res.read(limit+1)
        if len(b)<=limit:p.write_bytes(b)
    if len(b)>limit:raise ValueError('size')
    return b
def collect(w,group):
    tag=group[0]['id']
    for r in group:
        try:
            raw=get(f"https://github.com/{r['repo']}/commit/{r['sha']}.patch",w/(tag+'.patch'))
            commits=re.findall(rb'^From ([a-f0-9]{40}) Mon Sep ',raw,re.M)
            status='ok' if commits==[r['sha'].encode()] else 'unverified'
            break
        except (OSError,ValueError) as e:
            status=str(getattr(e,'code',type(e).__name__))
            raw=b''
            if isinstance(e,ValueError):break
    print(tag,status,len(raw),flush=True)
    return dict(id=tag,source=r['id'],repo=r['repo'],commit=r['sha'],aliases='|'.join(x['id'] for x in group),
                status=status,size=len(raw),digest=sha(raw) if raw else '')
if __name__=='__main__':
    work=Path(sys.argv[1])
    work.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(4) as pool:
        records=list(pool.map(lambda group:collect(work,group),frames().values()))
    write(work/'patches.csv',records)
