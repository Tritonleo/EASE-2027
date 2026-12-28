"""New historical frame. All ranking variables are from before TypeScript 4.4."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
V8=ROOT.parent/'v8'
sys.path.insert(0,str(V8))
from score8 import *
from frame8 import prior
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

def eligible_title(title,v):
    return bool(re.search(r'\btypescript\b',title,re.I) and
        re.search(r'(?<![\w.])v?'+re.escape(v)+r'(?![\w.]|-[a-z0-9])',title,re.I))

def selection(items):
    past=prior()+rows(V8.parent/'v7/anchors.csv')+rows(V8.parent/'v7/frame.csv')+rows(V8/'frame.csv')
    names={x.get(k,'').lower() for x in past for k in ('repo','canonical')}
    ids={str(x.get('repository_id','')) for x in past}
    hashes={x['sha'] for x in rows(V8/'frame.csv')}
    repos=defaultdict(set);versions=defaultdict(set);commits=defaultdict(set)
    for r in items:
        k=str(r['repository_id'])
        repos[r['sha']].add(k)
        if int(r['eligible']):
            versions[k].add(r['term']);commits[k].add(r['sha'])
    seen=set();n=0
    order=sorted(items,key=lambda r:(r['date'],r['sha']),reverse=True)
    for r in sorted(order,key=lambda x:(-len(versions[str(x['repository_id'])]),-len(commits[str(x['repository_id'])]),x['rank'])):
        k=str(r['repository_id'])
        if not int(r['eligible']):status='title'
        elif int(r['fork']):status='fork'
        elif k in ids or r['repo'].lower() in names or r['sha'] in hashes:status='prior'
        elif len(repos[r['sha']])>1:status='mirror'
        elif k in seen:status='repeat'
        elif n>=60:status='cap'
        else:n+=1;status='selected'
        if status in ('selected','cap'):seen.add(k)
        yield dict(**r,terms=len(versions[k]),commits=len(commits[k]),status=status,
                   id=f'P{200+n:03d}' if status=='selected' else '')

def query(cache,version):
    records=[];queries=[]
    for page in (1,2):
        q=f'"typescript" "{version}" committer-date:2021-05-26..2021-08-25'
        url='https://api.github.com/search/commits?'+urlencode(dict(q=q,sort='committer-date',order='desc',per_page=100,page=page))
        f=cache/f'{version}-{page}.json'
        for i in range(3):
            try:
                raw=get(url,f)
                break
            except OSError as e:
                if i==2:raise
                time.sleep(65 if str(e) in ['HTTP_403','HTTP_429'] else 5)
        doc=json.loads(raw)
        queries.append(dict(term=version,page=page,url=url,total=doc['total_count'],returned=len(doc['items']),
            incomplete=int(doc['incomplete_results']),sha256=digest(raw)))
        for x in doc['items']:
            r=x['repository'];k=r['id'];title=x['commit']['message'].partition('\n')[0]
            assert re.fullmatch(r'[\w.-]+/[\w.-]+',r['full_name'])
            t=datetime.fromisoformat(x['commit']['committer']['date']).astimezone(timezone.utc).isoformat()
            records.append(dict(term=version,page=page,repo=r['full_name'],repository_id=k,sha=x['sha'],date=t,
                fork=int(r['fork']),eligible=int(eligible_title(title,version) and '2021-05-26'<=t<'2021-08-26'),
                rank=digest(f'V9|{k}'.encode()),title_hash=digest(title.encode())))
        print(version,page,len(records),flush=True)
        if doc['total_count']<=100 and not doc['incomplete_results']:break
    return records,queries

def build(cache,out):
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda v:query(cache,v),[f'4.3.{i}' for i in range(2,6)]))
    frame=list(selection([r for records,_ in results for r in records]))
    write(out/'queries.csv',[x for _,q in results for x in q])
    write(out/'frame.csv',frame)
    write(out/'selected.csv',[r for r in frame if r['id']])
    print(Counter(x['status'] for x in frame))

if __name__=='__main__':build(Path(sys.argv[1]),ROOT)
