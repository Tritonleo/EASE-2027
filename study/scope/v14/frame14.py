"""Old metadata only. Do not retain author information or commit text."""
from pathlib import Path
import sys
V14=Path(__file__).resolve().parent
sys.path.insert(0,str(V14.parent/'v13'))
from cohort13 import *
from frame11 import eligible_title
from datetime import date,timedelta
TERMS=['"catch" "as Error"','"catch" "as any"','"catch" "type assertion"','"as AxiosError"','"catch" "typescript" "cast"']
STARTS=['07-03','07-07','07-13','07-17','07-24','07-28','08-03','08-07','08-13','08-17','08-21','08-24']

def windows():
    for term in TERMS:yield 'term',term,'2021-05-26','2021-08-25'
    for s in STARTS:
        t=date.fromisoformat('2021-'+s)
        yield 'version','"typescript" "4.3.5"',str(t),str(t+timedelta(days=1))

def query(cache,i,window):
    group,term,start,end=window
    q=f'{term} committer-date:{start}..{end}'
    url='https://api.github.com/search/commits?'+urlencode(dict(q=q,sort='committer-date',order='asc',per_page=100))
    path=cache/f'frame{i}.json'
    for n in range(3):
        try:
            raw=get(url,path)
            break
        except OSError as e:
            print('retry',i,n,str(e),flush=True)
            if n==2:raise
            time.sleep(65 if str(e) in ('HTTP_403','HTTP_429') else 6)
    j=json.loads(raw)
    meta=dict(window=i,group=group,start=start,end=end,total=j['total_count'],returned=len(j['items']),
              incomplete=int(j['incomplete_results']),digest=digest(raw),url=url)
    result=[]
    for x in j['items']:
        repo=x['repository'];k=str(repo['id']);name=repo['full_name']
        t=datetime.fromisoformat(x['commit']['committer']['date']).astimezone(timezone.utc).isoformat()
        title=x['commit']['message'].partition('\n')[0]
        valid=start<=t[:10]<=end and (group=='term' or eligible_title(title,'4.3.5'))
        assert re.fullmatch(r'[\w.-]+/[\w.-]+',name)
        result.append(dict(window=i,group=group,repo=name,repository_id=k,sha=x['sha'],date=t,fork=int(repo['fork']),
                 title_hash=digest(title.encode()),eligible=int(valid),rank=digest(('V14|'+k).encode())))
    print(group,i,len(result),flush=True)
    return meta,result

def selection(data):
    past=prior()+rows(V8.parent/'v7/anchors.csv')
    for v in [V8.parent/'v7',V8,ROOT,V11]:past+=rows(v/'frame.csv')
    names={r.get(k,'').lower() for r in past for k in ('repo','canonical')}
    ids={str(r.get('repository_id','')) for r in past}
    hashes={r.get('sha','') for r in past}
    copies=defaultdict(set)
    for x in data:copies[x['sha']].add(str(x['repository_id']))
    seen=set();owners=set();totals=Counter();brokers=0
    for r in sorted(sorted(data,key=lambda r:(r['date'],r['sha']),reverse=True),key=lambda r:(r['group'],r['rank'])):
        k=str(r['repository_id']);g=r['group']
        owner,name=r['repo'].lower().split('/')
        broker=name.startswith('iobroker.')
        label=''
        if not int(r['eligible']):state='title_or_date'
        elif int(r['fork']):state='fork'
        elif k in ids or r['repo'].lower() in names or r['sha'] in hashes:state='prior'
        elif len(copies[r['sha']])>1:state='mirror'
        elif k in seen:state='repeat'
        elif owner in owners:state='owner'
        elif broker and brokers>=2:state='ecosystem'
        elif totals[g]>=(90 if g=='term' else 390):state='cap'
        else:
            seen.add(k);owners.add(owner);totals[g]+=1;brokers+=broker
            state='reserve' if g=='version' and totals[g]>210 else 'initial'
            label=f'P{1000+sum(totals.values())}'
        yield dict(r,status=state,id=label)

def build(cache,out):
    data=[]
    for i,w in enumerate(windows()):
        new=not (cache/f'frame{i}.json').exists()
        data.append(query(cache,i,w))
        if new and i<16:time.sleep(7)
    frame=list(selection([x for _,part in data for x in part]))
    write(out/'queries.csv',[a for a,b in data])
    write(out/'frame.csv',frame)
    write(out/'initial.csv',[x for x in frame if x['status']=='initial'])
    print(Counter(x['status'] for x in frame))

if __name__=='__main__':build(Path(sys.argv[1]),V14)
