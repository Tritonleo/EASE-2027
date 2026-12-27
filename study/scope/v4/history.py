"""Read fixed historical paths only. Persist opaque public SHAs, not names or messages."""
import sys,subprocess,json,hashlib,base64
from pathlib import Path
from urllib.parse import urlencode,quote
from datetime import datetime,timedelta
from concurrent.futures import ThreadPoolExecutor
from sample import HERE,get,digest,rows,write
from verify_actions import FILES

def time(t):return datetime.fromisoformat(t.replace('Z','+00:00'))
def tasks():
    actions={r['id']:r for r in rows(HERE/'action-frame.csv') if r['id']}
    result=[]
    for e in rows(HERE/'action-endpoints.csv'):
        k=e['id']
        if k not in ('A05','A22'):continue
        r=actions[k]
        for path in FILES[k]:
            result.append((k,r['repo'],path,dict(sha=e['before_commit'])))
    p,=[r for r in rows(HERE/'pairs.csv') if r['id']=='P18']
    until=(time(p['merged_at'])+timedelta(days=365)).strftime('%Y-%m-%dT%H:%M:%SZ')
    for path in ('.prettierrc.json',''):
        result.append(('P18',p['repo'],path,dict(since=p['merged_at'],until=until)))
    return result

def query(cache,repo,fragment):
    url=f'https://api.github.com/repos/{repo}/'+fragment
    return json.loads(get(url,cache/'history'/(digest(url.encode())+'.json')))

def page(cache,t):
    k,repo,path,q=t
    querystring=urlencode({**q,**({'path':path} if path else {}),'per_page':100 if path else 1})
    commits=query(cache,repo,'commits?'+querystring)
    assert isinstance(commits,list)
    items=[]
    for idx,x in enumerate(commits,1):
        items.append(dict(id=k,repo=repo,path=path or '(activity)',rank=idx,sha=x['sha'],
                       committed=x['commit']['committer']['date'],
                       parents='|'.join(a['sha'] for a in x['parents'])))
    return items,dict(id=k,repo=repo,path=path or '(activity)',returned=len(items),
        url=f'https://api.github.com/repos/{repo}/commits?{querystring}')

def collect(cache,out):
    jobs=tasks()
    with ThreadPoolExecutor(max_workers=3) as pool:
        data=list(pool.map(lambda t:page(cache,t),jobs))
    items=[];counts=[]
    for recs,info in data:
        items.extend(recs);counts.append(info)
        print(info['id'],info['path'],len(recs))
    write(out/'path-history.csv',items)
    write(out/'history-queries.csv',counts)

def file_at(cache,repo,sha,path):
    key=digest((repo+sha+path).encode())
    file=cache/'history'/(key+'.raw')
    if (file.with_suffix('.absent')).exists():return None
    try:
        return get(f'https://raw.githubusercontent.com/{repo}/{sha}/'+quote(path,safe='/'),file,500000)
    except (OSError,subprocess.TimeoutExpired) as e:
        try:
            obj=query(cache,repo,'contents/'+quote(path,safe='/')+'?ref='+sha)
        except OSError as api:
            if str(api)=='HTTP_404' and str(e)=='HTTP_404':
                file.with_suffix('.absent').write_bytes(b'')
                return None
            raise
        data=base64.b64decode(obj['content'])
        assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==obj['sha']
        file.write_bytes(data)
        return data

def value(path,b):
    if b is None:return 'absent'
    if path.endswith('package.json'):
        cfg=json.loads(b)
        values={cfg[a]['prettier'] for a in ['dependencies','devDependencies'] if 'prettier' in cfg.get(a,{})}
        return '|'.join(sorted(values)) if values else 'undeclared'
    import yaml
    cfg=yaml.safe_load(b) or {}
    return cfg.get('trailingComma','unset') if isinstance(cfg,dict) else 'unknown'

def trace(cache,out):
    def one(r):
        file=file_at(cache,r['repo'],r['sha'],r['path'])
        return dict(id=r['id'],path=r['path'],sha=r['sha'],committed=r['committed'],
                     setting=value(r['path'],file),file_sha256=digest(file) if file is not None else '')
    records=[r for r in rows(out/'path-history.csv') if r['path']!='(activity)']
    with ThreadPoolExecutor(max_workers=4) as pool:
        table=list(pool.map(one,records))
    write(out/'versions.csv',table)
    prev={}
    for r in table:
        k=r['id'],r['path']
        if prev.get(k)!=r['setting']:print(*k,r['committed'][:10],r['sha'][:9],r['setting'],flush=True)
        prev[k]=r['setting']

if __name__=='__main__':
    cache=Path(sys.argv[1]);out=Path(sys.argv[2]) if len(sys.argv)>2 else HERE
    collect(cache,out)
    trace(cache,out)
