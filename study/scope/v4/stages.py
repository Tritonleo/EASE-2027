"""Trace the parent of the 2->3 transition and the later policy change."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from history import query,time,file_at,value
from sample import HERE,write,rows,get,digest
from verify_actions import FILES
import re,sys,json,tarfile,io

def points(root):
    projects={r['id']:r for r in rows(root/'action-frame.csv') if r['id'] in ['A05','A22']}
    timeline=rows(root/'path-history.csv')
    for r in rows(root/'action-endpoints.csv'):
        k=r['id']
        if k not in projects:continue
        x,=[t for t in timeline if t['id']==k and t['path'].endswith('package.json') and t['rank']=='1']
        assert '|' not in x['parents']
        yield k,x['repo'],[x['parents'],x['sha'],r['before_commit'],r['after_commit']],x['committed'],projects[k]['merged']

def snapshot_path(cache,k,sha):
    return cache/'evidence'/k/sha/'source.tgz'

def fetch(cache,root):
    jobs=set()
    for k,repo,shas,_,_ in points(root):
        jobs.update((k,repo,sha) for sha in shas)
    def one(item):
        k,repo,sha=item
        data=get(f'https://codeload.github.com/{repo}/tar.gz/{sha}',snapshot_path(cache,k,sha))
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            assert t.pax_headers.get('comment')==sha
        print(k,sha[:8],len(data),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(one,sorted(jobs)))

def inspect(cache,k,sha):
    path=snapshot_path(cache,k,sha)
    setting,manifest=FILES[k]
    with tarfile.open(path) as t:
        assert t.pax_headers['comment']==sha
        lookup={x.name.partition('/')[2]:x for x in t if x.isfile()}
        def read(name):
            return t.extractfile(lookup[name]).read() if name in lookup else None
        dep=value(manifest,read(manifest))
        opt=value(setting,read(setting))
        if k=='A22':
            lock=json.loads(read('package-lock.json'))
            version=(lock.get('packages',{}).get('node_modules/prettier') or lock['dependencies']['prettier'])['version']
        else:
            version=dep
            lock=read('apps/dashboard/yarn.lock').decode('utf8')
            assert re.search('^prettier@'+re.escape(dep)+':$',lock,re.M)
            assert '/prettier/-/prettier-'+dep+'.tgz' in lock
        assert re.fullmatch(r'\d+\.\d+\.\d+',version)
        meta=dict(sha=sha,manifest=manifest,declaration=dep,resolved=version,config=setting,value=opt,
                  config_sha256=digest(read(setting)) if read(setting)!=None else '',
                  manifest_sha256=digest(read(manifest)),archive_sha256=digest(path.read_bytes()))
        return meta

def verify_link(cache,repo,a,b):
    if a==b:return 'same',0
    comp=query(cache,repo,f'compare/{a}...{b}?per_page=1')
    assert comp['merge_base_commit']['sha']==a and comp['behind_by']==0
    return 'ahead',comp['ahead_by']

def verify(cache,root):
    milestones=[];intervals=[]
    for k,repo,shas,dt,merged in points(root):
        commit=query(cache,repo,'commits/'+shas[1])
        assert shas[0]==commit['parents'][0]['sha'] and len(commit['parents'])==1
        assert commit['commit']['committer']['date']==dt
        assert set(FILES[k])<={f['filename'] for f in commit['files']}
        num='78' if k=='A05' else '18'
        pr=query(cache,repo,'pulls/'+num)
        assert pr['merge_commit_sha']==shas[1] and pr['merged_at']==dt
        for i,sha in enumerate(shas):
            m=inspect(cache,k,sha)
            relation,steps=[('start',0),('direct',1)][i] if i<2 else verify_link(cache,repo,shas[i-1],sha)
            milestones.append(dict(id=k,step=i,repo=repo,relation=relation,commits=steps,**m))
            print(k,i,m['declaration'],m['resolved'],m['value'],relation,steps,flush=True)
        link='https://github.com/'+repo+'/pull/'
        intervals.append(dict(id=k,upgrade=link+num,action=link+('79' if k=='A05' else '22'),
                    from_utc=dt,to_utc=merged,seconds=int((time(merged)-time(dt)).total_seconds())))
    write(root/'milestones.csv',milestones)
    write(root/'intervals.csv',intervals)
    p,=[x for x in rows(HERE/'pairs.csv') if x['id']=='P18']
    end,=[x for x in rows(root/'path-history.csv') if x['id']=='P18' and x['path']=='(activity)']
    relation,steps=verify_link(cache,p['repo'],p['merged'],end['sha'])
    path='.prettierrc.json'
    raw=file_at(cache,p['repo'],end['sha'],path)
    entry=dict(id='P18',start=p['merged'],end=end['sha'],last_activity=end['committed'],
            relation=relation,commits=steps,config=path,setting=value(path,raw),
            file_sha256=digest(raw) if raw else '')
    write(root/'follow-365.csv',[entry])
    print('P18',entry['last_activity'],entry['setting'],steps,flush=True)

if __name__=='__main__':
    cache=Path(sys.argv[1]);root=Path(sys.argv[2]) if len(sys.argv)>2 else HERE
    fetch(cache,root)
    verify(cache,root)
