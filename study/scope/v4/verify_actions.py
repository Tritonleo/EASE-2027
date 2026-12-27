"""Reconcile selected static config changes with both public commits, without executing any project."""
import json,sys,re,tarfile,io
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from sample import HERE,rows,write,digest,get
from actions import diff

FILES={'A05':('apps/dashboard/.prettierrc.yaml','apps/dashboard/package.json'),
       'A22':('.prettierrc.yml','package.json'),
       'A23':('prettierrc.json','package.json')}

def inspect(cache,out):
    frame={r['id']:r for r in rows(HERE/'action-frame.csv') if r['id']}
    coding=rows(HERE/'action-coding.csv')
    chosen=[r['id'] for r in coding if r['mentions_v3_default']=='yes'
                  and r['action'] in ['add_es5','remove_es5']][:3]
    assert chosen==['A05','A22']
    def verify(k):
        import yaml
        r=frame[k]
        root=cache/'evidence'/k
        repo=r['repo']
        url=f"https://api.github.com/repos/{repo}/pulls/{r['number']}"
        pr=json.loads(get(url,root/'pr.json'))
        assert pr['merged_at'] and pr['base']['repo']['full_name'].lower()==repo.lower()
        files=diff(cache,r)[1]
        setting,manifest=FILES[k]
        assert setting in files
        record=dict(id=k,sample='v3_named' if k in chosen else 'additional_unspecified_version',path=setting)
        for side,commit in [('before',pr['base']['sha']),('after',pr['merge_commit_sha'])]:
            assert re.fullmatch('[0-9a-f]{40}',commit)
            record[side+'_commit']=commit
            def read_file(f):
                archive=root/commit/'source.tgz'
                try:
                    if archive.exists():raise OSError('cached_archive')
                    return get(f'https://raw.githubusercontent.com/{repo}/{commit}/{f}',root/commit/f,300000)
                except OSError:
                    raw=get(f'https://codeload.github.com/{repo}/tar.gz/{commit}',archive)
                    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                        assert t.pax_headers.get('comment',commit)==commit
                        for m in t:
                            if m.isfile() and m.name.partition('/')[2]==f:
                                return t.extractfile(m).read()
                    return None
            raw=read_file(setting)
            config=(yaml.safe_load(raw) or {}) if raw is not None else {}
            record[side+'_sha256']=digest(raw) if raw is not None else ''
            record[side+'_setting']=config.get('trailingComma','unset') if raw is not None else 'file_missing'
            pkg=read_file(manifest)
            package=json.loads(pkg) if pkg else {}
            specs=[d+':'+str(package[d]['prettier']) for d in
                     ('dependencies','devDependencies','peerDependencies') if 'prettier' in package.get(d,{})]
            record[side+'_declaration']='|'.join(specs) if specs else 'unavailable'
        return record
    with ThreadPoolExecutor(max_workers=3) as pool:
        result=list(pool.map(verify,chosen+['A23']))
    for r in result:print(r['id'],r['before_setting'],r['after_setting'],r['before_declaration'],r['after_declaration'])
    write(out/'action-endpoints.csv',result)

if __name__=='__main__':inspect(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
