"""Build an outcome-independent frame from the published May 2023 npm list."""
from registry import HERE,get,rows,write,digest
from pathlib import Path
import base64,hashlib,json,tarfile,sys,re,ast,io,os,time
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor
from collections import Counter

URL='https://registry.npmjs.org/npm-high-impact/-/npm-high-impact-1.3.0.tgz'
SRI='g8zruvTQcRPZBYx9C2eAgWfcVePqHri9S1AyaeQ2mLgzDWgXZBJjWqM9ZixpeokCIonWvgAAM/Z5CVNTGWL72w=='
CUT='2023-07-05T00:00:00'
def rank(n):return digest(('v6|npm|'+n).encode())

def population(cache):
    body=get(URL,cache/'high.tgz')
    assert base64.b64encode(hashlib.sha512(body).digest()).decode()==SRI
    with tarfile.open(fileobj=io.BytesIO(body)) as t:
        text=t.extractfile('package/lib/top.js').read().decode()
    names=ast.literal_eval(text.split('=',1)[1].strip())
    assert len(names)==6588 and len(set(names))==6587 and names.count('zlib')==2
    return sorted(set(names),key=rank)

def repo(item):
    entry=item.get('repository') or {}
    if isinstance(entry,dict) and (entry.get('directory') or '').strip('/') not in ('','.'):return 'subdir',''
    url=entry if isinstance(entry,str) else entry.get('url','') if isinstance(entry,dict) else ''
    m=re.fullmatch(r'(?:(?:git\+)?(?:https?|ssh|git)://(?:git@)?github\.com/|git@github\.com:|github:)?([\w.-]+/[\w.-]+?)(?:\.git)?/?',(url or '').strip(),re.I)
    if not m:return 'not_github',''
    return 'candidate',m[1]

def category(d):
    dates=d.get('time',{})
    eligible=[(ts,v) for v,ts in dates.items() if re.fullmatch(r'\d+\.\d+\.\d+',v) and ts<CUT]
    if not eligible:return dict(status='no_stable')
    ts,v=max(eligible)
    meta=d.get('versions',{}).get(v)
    result=dict(version=v,date=ts)
    if not meta:return dict(result,status='version_missing')
    deps=[m['prettier'] for m in (meta.get(x) or {} for x in ('dependencies','devDependencies')) if 'prettier' in m]
    if not deps:return dict(result,status='no_prettier')
    if len(deps)!=1 or not re.fullmatch(r'[~^]?2\.\d+\.\d+',str(deps[0])):
        return dict(result,status='other_declaration')
    state,name=repo(meta)
    return dict(result,status=state,repo=name,dep=deps[0])

def inspect(cache,task):
    i,n=task
    k=rank(n)
    url='https://registry.npmjs.org/'+quote(n,safe='@')
    result=dict(index=i,name=n,rank=k,version='',date='',dep='',repo='',status='')
    try:
        data=json.loads(get(url,cache/'npm'/(k+'.json'),96*1024*1024))
        assert data['name']==n
        result.update(category(data))
    except OSError as e:result.update(status=str(e))
    except (ValueError,KeyError,TypeError,AttributeError):result.update(status='invalid_metadata')
    return result

def main(cache,out):
    names=population(cache)
    print('Population',len(names),flush=True)
    table=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for i,r in enumerate(pool.map(lambda t:inspect(cache,t),enumerate(names[:512],1)),1):
            table.append(r)
            if not i%64:print(i,Counter(x['status'] for x in table),flush=True)
    write(out/'packages.csv',table)

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
