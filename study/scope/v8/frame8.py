"""Freeze pre-release commits. Never rank using post-anchor activity or discussions."""
from pathlib import Path
import sys, re, json, time, subprocess, posixpath
from collections import Counter
from urllib.parse import urlencode
from datetime import datetime, timezone
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'v7'))
from sample7 import rows, write, get, digest, prior, parallel, git, fetch, ensure, read, tree
from snap7 import isconfig, source, parse, config_state, version, LIMIT
from follow import diffs
from history7 import lockinfo
from objects import missing
WINDOWS=('07-01..2021-07-15','07-16..2021-07-31','08-01..2021-08-15','08-16..2021-08-25')

def matches(title):
    return bool(re.search(r'\btypescript\b',title,re.I) and
        re.search(r'(?<![\w.])v?4\.3\.5(?![\w.]|-[a-z0-9])',title,re.I))

def assign(candidates,offset=0,cap=64):
    known=prior()+rows(HERE.parent/'v7/anchors.csv')
    names={r.get(k,'').lower() for r in known+rows(HERE.parent/'v7/frame.csv') for k in ['repo','canonical']}
    ids={str(r['repository_id']) for r in known}
    seen=set()
    i=offset
    records=sorted(candidates,key=lambda r:(r['date'],r['sha']),reverse=True)
    for r in sorted(records,key=lambda r:r['rank']):
        key=str(r['repository_id'])
        if not int(r['eligible']):state='title'
        elif int(r['fork']):state='fork'
        elif key in ids or r['repo'].lower() in names:state='prior'
        elif key in seen:state='repeat'
        elif i>=cap:state='cap'
        else:state='selected';i+=1
        if state in ('selected','cap'):seen.add(key)
        yield dict(**r,state=state,id=f'P{i:03d}' if state=='selected' else '')

def build(cache,out):
    records=[];queries=[]
    for j,window in enumerate(WINDOWS):
        q='"typescript" "4.3.5" committer-date:2021-'+window
        url='https://api.github.com/search/commits?'+urlencode(dict(q=q,sort='committer-date',order='desc',per_page=100))
        raw=get(url,cache/f'search{j}.json')
        data=json.loads(raw)
        queries.append(dict(window=window,url=url,total=data['total_count'],incomplete=int(data['incomplete_results']),
                            items=len(data['items']),hash=digest(raw)))
        for x in data['items']:
            r=x['repository'];k=r['id']
            title=x['commit']['message'].partition('\n')[0]
            assert re.fullmatch(r'[\w.-]+/[\w.-]+',r['full_name'])
            t=datetime.fromisoformat(x['commit']['committer']['date']).astimezone(timezone.utc).isoformat()
            records.append(dict(window=window,repo=r['full_name'],repository_id=k,fork=int(r['fork']),
                sha=x['sha'],date=t,title_hash=digest(title.encode()),eligible=int(matches(title) and t<'2021-08-26'),
                rank=digest(f'V8|{k}'.encode())))
        print(window,len(records),flush=True)
    table=list(assign(records))
    write(out/'queries.csv',queries)
    write(out/'frame.csv',table)
    write(out/'selected.csv',[r for r in table if r['id']])
    print(Counter(r['state'] for r in table))

if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
