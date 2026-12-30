"""Restore D015 git blobs and dependencies with scripts disabled, in a fresh local directory."""
import shutil,subprocess
from frame20 import *
sys.path.insert(0,str(D.parent/'v5'))
import objects as git

TARGET='src/utils/fetch.ts'
def snapshot(root,k='D015'):
    rec,=[x for x in read(D/'selected.csv') if x['id']==k]
    repo,ref=rec['repo'],rec['sha']
    d=root/'git'/k
    if not (d/'HEAD').exists():
        d.mkdir(exist_ok=True,parents=True)
        git.git(d,'init','--bare','-q')
    if git.missing(d,[ref]):
        git.fetch(d,repo,'--depth=3',ref+':refs/study/v20')
    refs=git.git(d,'log','--first-parent','--format=%H %ct','-2',ref).decode().splitlines()
    manifest=[];data={}
    for key,record in zip(('A','H'),refs):
        sha,when=record.split()
        tree=git.tree(d,sha)
        names=sorted(p for p in tree if p in ('package.json','package-lock.json','tsconfig.json',
              'dist/utils/fetch.js','dist/utils/fetch.d.ts') or p.startswith('src/'))
        oids=[tree[p] for p in names]
        git.ensure(d,repo,oids)
        blobs=git.read(d,oids)
        files=data[key]={}
        for p in names:
            assert re.fullmatch(r'[\w./-]+',p) and '..' not in p
            buf=files[p]=blobs[tree[p]]
            manifest.append(dict(id=k,ref=key,repo=repo,commit=sha,timestamp=when,path=p,blob=tree[p],sha256=digest(buf)))
    assert data['A']['tsconfig.json']==data['H']['tsconfig.json']
    write(D/'sources.csv',manifest)
    return data

def install(root,data,key):
    dest=root/'full'/key
    dest.mkdir(exist_ok=True,parents=True)
    files=data[key]
    for name in ('package.json','package-lock.json'):(dest/name).write_bytes(files[name])
    lock=json.loads(files['package-lock.json'])['packages']
    assert all(v['resolved'].startswith('https://registry.npmjs.org/') and v['integrity'].startswith(('sha512-','sha1-')) for p,v in lock.items() if p)
    version=lock['node_modules/typescript']['version']
    assert version=={'A':'4.4.2','H':'4.3.5'}[key]
    print(key,version,len(lock)-1,flush=True)
    # Run npm's CLI via node on Windows, without a shell.
    node=Path(shutil.which('node'))
    cli=node.parent/'node_modules/npm/bin/npm-cli.js'
    assert cli.is_file()
    args=[str(node),str(cli),'ci','--ignore-scripts','--no-audit','--no-fund',
          '--no-bin-links','--prefer-offline','--fetch-retries=2','--fetch-timeout=30000',
          '--registry=https://registry.npmjs.org/','--loglevel=error']
    if not (dest/'.ready').is_file():
        if (dest/'node_modules').exists():raise ValueError('Select a fresh directory for dependency recovery')
        subprocess.run(args,cwd=dest,check=True,timeout=700)
        (dest/'.ready').write_text(digest(files['package-lock.json']))
    assert (dest/'.ready').read_text()==digest(files['package-lock.json'])
    report=[]
    for p,item in sorted(lock.items()):
        if not p:continue
        f=dest/p/'package.json'
        actual=json.loads(f.read_bytes())['version'] if f.exists() else ''
        if not actual:assert item.get('optional'),p
        else:assert actual==item['version'],p
        report.append(dict(ref=key,path=p,version=item['version'],installed=int(bool(actual)),integrity=item['integrity']))
    return report
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    data=snapshot(root)
    write(D/'packages.csv',install(root,data,'A')+install(root,data,'H'))
