"""Read public default branch histories into a local, bare cache. Never check out or execute them."""
from pathlib import Path
import sys, subprocess, json, re, time, os
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'v20'))
from frame20 import get, write, read, digest
sys.path.insert(0,str(D.parent/'v5'))
from objects import git,tree,read as objects
URL='https://api.github.com/search/repositories?q=org%3AChumsInc&per_page=100'
def catalog(root):
    data=json.loads(get(URL,root/'repos.json'))
    assert not data['incomplete_results'] and data['total_count']==len(data['items'])
    assert not any(x['private'] for x in data['items'])
    rows=[dict(repo=x['full_name'],id=x['id'],branch=x['default_branch'],created=x['created_at'][:10]) for x in data['items']]
    return sorted(rows,key=lambda x:(x['created'],x['repo']))

def bare(root,x):
    return root/'git'/str(x['id'])
def collect(root,x):
    repo=x['repo'];branch=x['branch']
    assert re.fullmatch('ChumsInc/[A-Za-z0-9._-]+',repo) and re.fullmatch('[A-Za-z0-9._/-]+',branch)
    d=bare(root,x);d.mkdir(exist_ok=True,parents=True)
    git(d,'init','--bare','-q')
    ref='refs/study/public'
    result=dict(x,tip='',commits=0,status='missing')
    target=x.get('tip') or 'refs/heads/'+branch
    for i in range(3):
        try:
            if not git(d,'for-each-ref','--format=%(objectname)',ref).strip():
                git(d,'fetch','-q','--no-recurse-submodules','--no-tags','--no-write-fetch-head',
                    'https://github.com/'+repo+'.git',target+':'+ref,limit=120)
            sha=git(d,'rev-parse',ref).decode().strip()
            assert not x.get('tip') or sha==x['tip']
            result.update(tip=sha,commits=int(git(d,'rev-list','--count',sha)),status='ok')
            break
        except (OSError,subprocess.TimeoutExpired) as e:
            if i==2:print(repo,str(e)[:85],flush=True)
            else:time.sleep(2)
    (root/'tips').mkdir(exist_ok=True)
    (root/'tips'/(str(x['id'])+'.json')).write_text(json.dumps(result))
    return result

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    items=read(D/'repos.csv') if (D/'repos.csv').exists() else catalog(root)
    out=[]
    with ThreadPoolExecutor(5) as pool:
        for r in pool.map(lambda x:collect(root,x),items):
            out.append(r)
            if len(out)%10==0:print(len(out),flush=True)
    write(D/'repos.csv',out)
    print(len(out),sum(int(r['commits']) for r in out))
