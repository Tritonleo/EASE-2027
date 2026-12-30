"""Save the public search page locally. Publish only identifiers and metadata."""
import csv, hashlib, json, re, sys, time, urllib.request, urllib.error
from urllib.parse import urlencode
from pathlib import Path
from collections import defaultdict, Counter

D = Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def write(p, data):
    with p.open('w',encoding='utf8',newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
def digest(b):
    return hashlib.sha256(b).hexdigest()
def get(url,p,limit=8388608):
    if p.exists():
        return p.read_bytes()
    p.parent.mkdir(parents=True,exist_ok=True)
    for i in range(3):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'TypeScript-upgrade-replay/20'})
            with urllib.request.urlopen(req,timeout=24) as res:
                data=res.read(limit+1)
            if len(data)>limit: raise ValueError('limit')
            p.write_bytes(data)
            return data
        except OSError as e:
            if i==2 or getattr(e,'code',0) in (404,410,422): raise
            time.sleep(12 if getattr(e,'code',0) in (403,429) else 2)
def error(e):
    return str(getattr(e,'code', 'limit' if isinstance(e,ValueError) else type(e).__name__))

def pages(root):
    terms=re.findall(r'^\d+\. `([^`]+)`$',(D/'protocol.md').read_text(encoding='utf8'),re.M)
    assert len(terms)==8
    pages=[];records=[]
    for n,term in enumerate(terms,1):
        url='https://api.github.com/search/commits?'+urlencode(dict(q=term+' committer-date:2021-08-26..2022-08-25',sort='committer-date',order='asc',per_page=100,page=1))
        p=root/f'q{n}.json'
        new=not p.exists()
        rec=dict(query=n,url=url,total='',returned=0,incomplete='',sha256='',error='')
        try:
            raw=get(url,p)
            data=json.loads(raw)
            rec.update(total=data['total_count'],returned=len(data['items']),incomplete=int(data['incomplete_results']),sha256=digest(raw))
            for i,x in enumerate(data['items'],1):
                repo=x['repository'];title=x['commit']['message'].split('\n')[0]
                assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo['full_name']) and re.fullmatch('[0-9a-f]{40}',x['sha'])
                records.append(dict(query=n,rank=i,repo=repo['full_name'],repository_id=str(repo['id']),sha=x['sha'],fork=int(repo['fork']),
                   title_hash=digest(title.encode()),auto=int(bool(re.match(r'(?i)^(merge|bump|chore\(deps)',title)))))
        except (OSError,ValueError) as e:
            rec['error']=error(e)
        print(n,rec['returned'],rec['error'],flush=True)
        pages.append(rec)
        if new and n<8:time.sleep(6.2)
    return pages,records

def select(records):
    prior=[];owners=set()
    for i in range(7,15):
        for fname in ('frame','anchors','selected','initial'):
            p=D.parent/f'v{i}'/(fname+'.csv')
            if not p.exists():continue
            for x in read(p):
                if 'repo' not in x: continue
                prior.append(x)
                if i in (10,11,12,14) and fname in ('selected','initial'):
                    owners.add(x['repo'].lower().split('/')[0])
    names={r['repo'].lower() for r in prior}
    ids={r.get('repository_id') for r in prior}
    hashes={r.get('sha') for r in prior}
    copies=defaultdict(set)
    for r in records:copies[r['sha']].add(r['repository_id'])
    seen=set()
    for r in sorted(records,key=lambda x:(int(x['rank']),int(x['query']),x['sha'])):
        name=r['repo'].lower();owner=name.split('/')[0];k=''
        if int(r['fork']):reason='fork'
        elif len(copies[r['sha']])>1:reason='copy'
        elif name in names or r['repository_id'] in ids or r['sha'] in hashes:reason='prior'
        elif owner in owners:reason='prior_owner'
        elif int(r['auto']):reason='auto'
        elif owner in seen:reason='owner'
        elif len(seen)>=160:reason='cap'
        else:
            seen.add(owner);k='D%03d'%len(seen);reason='selected'
        yield dict(r,status=reason,id=k)
if __name__=='__main__':
    meta,records=pages(Path(sys.argv[1]))
    write(D/'queries.csv',meta)
    frame=list(select(records))
    print(Counter(x['status'] for x in frame))
    if frame:write(D/'frame.csv',frame)
    if any(x['id'] for x in frame):write(D/'selected.csv',[x for x in frame if x['id']])
