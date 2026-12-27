"""Bind each search result to its target repository, target branch and merge SHA."""
from frame import HERE,get,rows,write,prior,digest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,sys,re

def pull(cache,r):
    k=r['id']
    d=dict(id=k,repo=r['repo'],number=r['number'],repository_id='',branch='',merged=r['merged'],
           sha='',base_hint='',state='ok')
    try:
        data=json.loads(get(f"https://api.github.com/repos/{r['repo']}/pulls/{r['number']}",cache/'pulls'/f'{k}.json'))
    except OSError as e:
        return dict(d,state=str(e))
    assert data['merged_at']==r['merged'] and data['merged']
    assert digest(data['title'].encode())==r['title_sha256']
    target=data['base']
    repo=target['repo']
    assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo['full_name'])
    assert re.fullmatch('[0-9a-f]{40}',data['merge_commit_sha'])
    d.update(repository_id=repo['id'],branch=target['ref'],sha=data['merge_commit_sha'],
             base_hint=target['sha'],repo=repo['full_name'])
    return d

def main(cache,out):
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(pull,cache,r) for r in rows(HERE/'selected.csv')]
        found=set()
        data=[]
        for j in jobs:
            r=j.result()
            if r['state']=='ok':
                if r['repo'].lower() in prior():r['state']='alias_v4'
                elif r['repository_id'] in found:r['state']='alias'
                found.add(r['repository_id'])
            print(r['id'],r['state'],r['sha'][:8],flush=True)
            data.append(r)
    write(out/'anchors.csv',data)

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
