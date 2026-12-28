"""Freeze searchable PR frames separately from metadata and outcomes."""
from pathlib import Path
import sys, json, re, csv
from urllib.parse import urlencode
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'v5'))
from frame import rows, write, digest, get
from objects import parallel, git, fetch, tree, ensure, read

SEARCH = dict(U='"typescript" "4.4" in:title merged:2021-08-26..2021-12-31',
              D='"useUnknownInCatchVariables" in:title merged:2021-08-26..2023-12-31')
SEARCH['E']='"typescript" "4.3.5" "4.4.2" in:title merged:2021-08-26..2021-12-31'
CAP = dict(U=8,D=10,E=8)
KEY = 'useUnknownInCatchVariables'

def prior():
    return [r for name in ('excluded','identities') for r in rows(HERE.parent/'v6'/(name+'.csv'))]

def matches(arm,title):
    if arm=='D':
        return KEY.lower() in title.lower()
    def ver(k):
        return rf'(?<![\w.])v?4\.{k}\.\d+(?![\w.]|-[a-z\d])'
    return bool(re.search(r'\btypescript\b',title,re.I) and
                re.search(ver(3)+'.*?'+ver(4),title,re.I|re.S))

def select(candidates):
    exclude={r[k].lower() for r in prior() for k in ('repo','canonical')}
    used=set()
    for arm in SEARCH:
        n=0
        for r in sorted((r for r in candidates if r['arm']==arm),key=lambda x:x['rank']):
            key=r['repo'].lower()
            if not int(r['eligible']):state='title'
            elif key in exclude:state='prior'
            elif key in used:state='repeat'
            elif n>=CAP[arm]:state='cap'
            else:
                n+=1
                state='selected'
                used.add(key)
            yield dict(**r,status=state,id=f'{arm}{n:02d}' if state=='selected' else '')

def sample(cache,out):
    candidates=[]
    queries=[]
    for arm,q in SEARCH.items():
        url='https://api.github.com/search/issues?'+urlencode(dict(
            q='is:pr is:merged '+q,sort='created',order='asc',per_page=100))
        data=get(url,cache/(arm+'.json'))
        obj=json.loads(data)
        assert not obj['incomplete_results'] and len(obj['items'])==min(100,obj['total_count'])
        queries.append(dict(arm=arm,url=url,total=obj['total_count'],page=len(obj['items']),sha256=digest(data)))
        for x in obj['items']:
            repo=x['repository_url'].split('/repos/')[-1]
            assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo)
            n=x['number']
            rank=digest(f'V7|{repo.lower()}|{n}'.encode())
            candidates.append(dict(arm=arm,repo=repo,number=n,merged=x['pull_request']['merged_at'],
                rank=rank,eligible=int(matches(arm,x['title'])),title_hash=digest(x['title'].encode())))
    table=list(select(candidates))
    write(out/'queries.csv',queries)
    write(out/'frame.csv',table)
    write(out/'selected.csv',[r for r in table if r['id']])
    for q in queries:
        print(q['arm'],q['total'],sum(r['arm']==q['arm'] and bool(r['id']) for r in table))

def url(r):
    return f"https://api.github.com/repos/{r['repo']}/pulls/{r['number']}"

def anchors(cache,out):
    used={r['repository_id'] for r in prior()}
    result=[]
    for r in rows(HERE/'selected.csv'):
        x=json.loads(get(url(r),cache/(r['id']+'.json')))
        repo=x['base']['repo']
        key=str(repo['id'])
        assert x['merged_at']==r['merged'] and x['number']==int(r['number'])
        state='prior_or_repeat' if key in used else 'fork' if repo['fork'] else 'ok'
        used.add(key)
        result.append(dict(id=r['id'],repo=repo['full_name'],repository_id=key,number=r['number'],
             merged=r['merged'],branch=x['base']['ref'],sha=x['merge_commit_sha'],
             base_hint=x['base']['sha'],author_type=x['user']['type'],issue=x['comments'],
             inline=x['review_comments'],state=state,link=x['html_url']))
        print(r['id'],state)
    write(out/'anchors.csv',result)

def jobs():
    return [r for r in rows(HERE/'anchors.csv') if r['state']=='ok']

if __name__=='__main__':
    cache=Path(sys.argv[1])
    out=Path(sys.argv[3]) if len(sys.argv)>3 else HERE
    out.mkdir(exist_ok=True,parents=True)
    {'sample':sample,'anchors':anchors}[sys.argv[2]](cache,out)
