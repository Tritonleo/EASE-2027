"""Public GitHub repository identifiers. Group searches by qualifier, without reading PRs."""
from pathlib import Path
import sys,json,time,re
from urllib.parse import urlencode
HERE=Path(__file__).resolve().parent
V5=HERE.parent/'v5'
sys.path.insert(0,str(V5))
from frame import V4,rows,get,write,digest

def previous():
    return sorted({r['repo'] for f in (V4/'frame.csv',V4/'action-frame.csv',V5/'frame.csv') for r in rows(f)})

def split(names):
    q=[]
    for n in names:
        assert re.fullmatch(r'[\w.-]+/[\w.-]+',n)
        if len(q)==10 or sum(len(t)+6 for t in q)+len(n)>228:
            yield q
            q=[]
        q.append(n)
    if q:yield q

def search(cache,names):
    q='fork:true '+' '.join('repo:'+k for k in names)
    f=cache/'repo-ids'/(digest(q.encode())+'.json')
    if not f.exists():
        time.sleep(6.5)
    url='https://api.github.com/search/repositories?'+urlencode(dict(q=q,per_page=100))
    for attempt in range(3):
        try:
            doc=json.loads(get(url,f))
            assert not doc['incomplete_results'] and len(doc['items'])==doc['total_count']
            return {x['full_name'].lower():(x['id'],x['full_name'],int(x['fork'])) for x in doc['items']}
        except OSError as ex:
            if '422' in str(ex):return {}
            print('retry',str(ex),flush=True)
            if attempt==2:raise
            time.sleep(65 if str(ex) in ('HTTP_403','HTTP_429') else 8)

def ids(cache,names):
    found={}
    for group in split(names):
        found.update(search(cache,group))
        print(len(found),'/',len(names),flush=True)
    return [dict(repo=n,repository_id=found.get(n.lower(),('','',''))[0],
        canonical=found.get(n.lower(),('','',''))[1],fork=found.get(n.lower(),('','',''))[2]) for n in names]

if __name__=='__main__':
    cache=Path(sys.argv[1])
    out=Path(sys.argv[2]) if len(sys.argv)>2 else HERE
    result=ids(cache,previous())
    write(out/'excluded.csv',result)
    print('missing',sum(not x['repository_id'] for x in result))
