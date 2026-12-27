"""Only archives at frozen public commits. Never extract, import or execute project files."""
import io,tarfile,json,sys,subprocess,re,base64,hashlib
from pathlib import Path,PurePosixPath
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor
from sample import HERE,rows,write,get,digest

CONFIG=['package.json','.prettierrc']+['.prettierrc.'+e for e in
    ['json','json5','yaml','yml','toml','js','cjs','mjs','ts','cts','mts']]+[
    'prettier.config.'+e for e in ['js','cjs','mjs','ts','cts','mts']]
EXCLUDED=set('node_modules vendor vendors dist build coverage out generated .next .git .nuxt target lib-cov bower_components bundles bundle third_party'.split())

def language(name):
    p=PurePosixPath(name.lower())
    if p.name in CONFIG or p.name.endswith(('.min.js','.bundle.js','.generated.js','.d.ts','.min.ts')): return ''
    if set(p.parts[:-1])&EXCLUDED or 'generated' in p.name: return ''
    return {'js':'js','ts':'ts'}.get(p.suffix[1:],'')
def rank(f):return digest(('v4|file|'+f).encode())
def candidate(name,size):
    return 0<size<=100*1024 and (name in CONFIG or bool(language(name)))
def allowed(data):
    if not data or b'\x00' in data: return False
    try: text=data.decode('utf8')
    except UnicodeError: return False
    return not re.search(r'@generated|auto[- ]?generated|do not edit',text[:512],re.I)
def fetch_tree(cache,pair,side):
    repo,rev=pair['repo'],pair[side]
    path=cache/'snapshots'/pair['id']/rev
    assert rev and re.fullmatch('[a-f0-9]{40}',rev)
    try:
        if (path/'tree.json').exists() and not (path/'repo.tgz').exists():
            raise ValueError('limit')
        raw=get(f'https://codeload.github.com/{repo}/tar.gz/{rev}',path/'repo.tgz')
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
            if t.pax_headers.get('comment',rev)!=rev: raise ValueError('commit_mismatch')
            files={}
            names=set()
            total=0
            for m in t:
                name=m.name.partition('/')[2]
                if not m.isfile(): continue
                names.add(name)
                if candidate(name,m.size):
                    total+=m.size
                    if total>40000000: raise ValueError('too_many_files')
                    files[name]=t.extractfile(m).read()
        return 'archive',names,files,digest(raw)
    except (OSError,subprocess.TimeoutExpired,tarfile.TarError,ValueError) as exc:
        reason=brief(exc)
    tree=get(f'https://api.github.com/repos/{repo}/git/trees/{rev}?recursive=1',path/'tree.json')
    meta=json.loads(tree)
    if meta['truncated']: raise ValueError('truncated_tree')
    entries=[x for x in meta['tree'] if x['type']=='blob' and x.get('mode','').startswith('100')]
    names={x['path'] for x in entries}
    files={}
    counts={'js':set(),'ts':set()}
    for item in sorted(entries,key=lambda z:(z['path'] not in CONFIG,rank(z['path']))):
        name=item['path']
        if not candidate(name,int(item.get('size',0))): continue
        if name not in CONFIG and len(counts[language(name)])>=24: continue
        blob=path/(digest(name.encode())+'.blob')
        try:
            data=get(f'https://raw.githubusercontent.com/{repo}/{rev}/'+quote(name,safe='/'),blob,200000)
        except (OSError,subprocess.TimeoutExpired):
            sha=item['sha']
            doc=json.loads(get(f'https://api.github.com/repos/{repo}/git/blobs/{sha}',path/(sha+'.json')))
            data=base64.b64decode(doc['content'])
            blob.write_bytes(data)
        if len(data)!=item['size']: raise ValueError('length')
        assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==item['sha']
        files[name]=data
        if name not in CONFIG and allowed(data): counts[language(name)].add(digest(data))
    return 'tree',names,files,digest(tree)
def brief(exc):
    if isinstance(exc,subprocess.TimeoutExpired):return 'timeout'
    return str(exc)[:80].replace('\n',' ')

def snapshot(cache,pair,side):
    mode,names,files,sha=fetch_tree(cache,pair,side)
    root={n:files.get(n,b'') for n in names if n in CONFIG}
    picked={}
    for lang in ['js','ts']:
        seen=set()
        for n in sorted((n for n in files if language(n)==lang),key=rank):
            b=files[n]
            if not allowed(b) or digest(b) in seen:continue
            seen.add(digest(b))
            picked[n]=b
            if len(seen)>=24: break
    return mode,sha,root,picked

def pull(cache,out,side):
    def one(pair):
        row=dict(id=pair['id'],side=side,state='',archive_or_tree_sha256='',root='',js='',ts='')
        try:
            mode,sha,root,files=snapshot(cache,pair,side)
            row.update(state=mode,archive_or_tree_sha256=sha,root='|'.join(sorted(root)),
                       js=sum(language(n)=='js' for n in files),ts=sum(language(n)=='ts' for n in files))
        except (OSError,subprocess.TimeoutExpired,ValueError,tarfile.TarError) as ex:
            row['state']='missing_'+brief(ex)
        print(row['id'],row['state'],row['root'],row['js'],row['ts'],flush=True)
        return row
    with ThreadPoolExecutor(max_workers=4) as pool:
        records=list(pool.map(one,rows(HERE/'pairs.csv')))
    write(out/(side+'-trees.csv'),records)

if __name__=='__main__':
    assert sys.argv[2] in ('base','merged')
    pull(Path(sys.argv[1]),Path(sys.argv[3]) if len(sys.argv)>3 else HERE,sys.argv[2])
