"""Pre-upgrade commit frame. Only the old commit title is used for eligibility."""
from pathlib import Path
import sys
V11=Path(__file__).resolve().parent
sys.path.insert(0,str(V11.parent/'v10'))
from cohort10 import *
from history10 import trace_one
from fingerprint10 import fp
from pool9 import eligible_title
from objects import os
DATES=[(2,'06-01','06-10'),(3,'06-14','06-23'),(4,'06-21','06-30'),(5,'07-01','07-10'),
       (5,'07-11','07-20'),(5,'07-21','07-31'),(5,'08-01','08-10'),(5,'08-11','08-25')]

def get_window(cache,ix):
    patch,left,right=DATES[ix]
    ver=f'4.3.{patch}';start='2021-'+left;end='2021-'+right
    query=f'"typescript" "{ver}" committer-date:{start}..{end}'
    url='https://api.github.com/search/commits?'+urlencode(dict(q=query,sort='committer-date',order='asc',per_page=100))
    for j in range(3):
        try:
            raw=get(url,cache/f'frame-{ix}.json')
            break
        except OSError as e:
            print('retry window',ix,j,str(e),flush=True)
            if j==2:raise
            time.sleep(65 if str(e) in ('HTTP_403','HTTP_429') else 6)
    result=json.loads(raw)
    info=dict(window=ix,version=ver,start=start,end=end,total=result['total_count'],returned=len(result['items']),
              incomplete=int(result['incomplete_results']),digest=digest(raw),url=url)
    found=[]
    for item in result['items']:
        repo=item['repository'];name=repo['full_name'];key=str(repo['id'])
        assert re.fullmatch(r'[\w.-]+/[\w.-]+',name)
        commit=item['commit']
        t=datetime.fromisoformat(commit['committer']['date']).astimezone(timezone.utc).isoformat()
        title=commit['message'].partition('\n')[0]
        found.append(dict(window=ix,term=ver,repo=name,repository_id=key,sha=item['sha'],date=t,fork=int(repo['fork']),
            title_hash=digest(title.encode()),eligible=int(eligible_title(title,ver) and start<=t[:10]<=end),
            rank=digest(('V11|'+key).encode())))
    print(ix,len(found),flush=True)
    return info,found

def select(items):
    past=prior()+rows(V8.parent/'v7/anchors.csv')+rows(V8.parent/'v7/frame.csv')+rows(V8/'frame.csv')+rows(ROOT/'frame.csv')
    names={x.get(k,'').lower() for x in past for k in ('repo','canonical')}
    ids={x.get('repository_id','') for x in past};sha={x.get('sha','') for x in past}
    mirrors=defaultdict(set)
    for x in items:mirrors[x['sha']].add(x['repository_id'])
    n=0;seen=set()
    order=sorted(items,key=lambda x:(x['date'],x['sha']),reverse=True)
    for x in sorted(order,key=lambda x:x['rank']):
        k=x['repository_id']
        if not int(x['eligible']):state='title'
        elif int(x['fork']):state='fork'
        elif x['repo'].lower() in names or k in ids or x['sha'] in sha:state='prior'
        elif len(mirrors[x['sha']])>1:state='mirror'
        elif k in seen:state='repeat'
        elif n>=160:state='cap'
        else:n+=1;state='selected'
        if state in ('selected','cap'):seen.add(k)
        yield dict(x,status=state,id=f'P{400+n:03d}' if state=='selected' else '')

def build(cache,out):
    data=[]
    for i in range(len(DATES)):
        new=not (cache/f'frame-{i}.json').exists()
        data.append(get_window(cache,i))
        if new and i!=len(DATES)-1:time.sleep(7)
    frame=list(select([x for a,b in data for x in b]))
    write(out/'queries.csv',[a for a,b in data])
    write(out/'frame.csv',frame)
    write(out/'selected.csv',[x for x in frame if x['id']])
    print(Counter(x['status'] for x in frame))

if __name__=='__main__':build(Path(sys.argv[1]),V11)
