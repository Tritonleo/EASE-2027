"""Recover the downstream slice and exact locked package files without install scripts."""
from collect21 import *
import io,base64,hashlib,tarfile,shutil
from pathlib import PurePosixPath
APP='43da01f16d57559818f15fe431d56046b730e5bf'
LIB='c87ace00e010a2730508a968672613e41c046e9b'
API='src/api/item-searchAPI.ts'
SLICE='src/ducks/item-search/index.ts'
UTIL='src/ducks/utils.ts'
FILES=[API,SLICE,UTIL,'src/ducks/item-search/ItemDataList.tsx','src/app/configureStore.ts',
       'src/ducks/products/components/ProductItemCodeInput.tsx','src/ducks/products/components/ProductMixComponents.tsx',
       'tsconfig.json','package.json','package-lock.json']
def save(dest,buf):
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_bytes(buf)
def sources(root,repo,ref,names,report):
    x,=[x for x in read(D/'repos.csv') if x['repo']=='ChumsInc/'+repo]
    d=bare(root,x)
    if not (d/'HEAD').exists():
        d.mkdir(parents=True,exist_ok=True)
        git(d,'init','--bare','-q')
    if git(d,'rev-list','--all','--count').strip()==b'0':
        git(d,'fetch','--no-tags','--no-recurse-submodules','--depth=1','https://github.com/'+x['repo']+'.git',ref+':refs/study/entry')
    m=tree(d,ref)
    data=objects(d,[m[p] for p in names])
    for p in names:
        report.append(dict(repo=x['repo'],commit=ref,path=p,blob=m[p],sha256=digest(data[m[p]])))
    return {p:data[m[p]] for p in names}
def install(root,pair):
    k,item=pair
    url=item['resolved'];v=item['version']
    assert re.fullmatch(r'(?:@[\w.-]+/)?[\w.-]+',k) and '..' not in k
    assert url=='https://registry.npmjs.org/'+k+'/-/'+k.split('/')[-1]+'-'+v+'.tgz'
    buf=get(url,root/'npm'/(digest(url.encode())+'.tgz'),limit=30*1024*1024)
    alg,hash64=item['integrity'].split('-',1)
    assert alg in ('sha1','sha512') and base64.b64encode(hashlib.new(alg,buf).digest()).decode()==hash64
    dest=root/'run/node_modules'/k
    with tarfile.open(fileobj=io.BytesIO(buf),mode='r:gz') as archive:
        for f in archive:
            if not f.isfile() or not f.name.endswith(('.js','.json','.cjs','.mjs')):continue
            parts=PurePosixPath(f.name).parts[1:]
            assert parts and all(re.fullmatch(r'[\w@.+-]+',q) and q!='..' for q in parts)
            path=dest.joinpath(*parts)
            assert path.resolve().is_relative_to(dest)
            save(path,archive.extractfile(f).read())
    meta=json.loads((dest/'package.json').read_bytes())
    assert meta['version']==v and meta['name']==k
    return dict(name=k,version=v,sha256=digest(buf),integrity=item['integrity'])

def prepare(root,v20):
    base=root/'run';report=[]
    files=sources(root,'b2b-products',APP,FILES,report)
    lib=sources(root,'chums-ducks',LIB,['package.json','dist/index.js','dist/utils/index.js','dist/utils/fetch.js','src/utils/fetch.ts'],report)
    lock=json.loads(files['package-lock.json'])['packages']
    item=lock['node_modules/chums-ducks']
    assert item['resolved'].endswith('chums-ducks.git#'+LIB) and item['version']=='2.4.27'
    assert b'utils' in lib['dist/index.js'] and b'fetch' in lib['dist/utils/index.js']
    write(D/'sources.csv',report)
    for name in (API,SLICE,UTIL,'tsconfig.json'):save(base/name,files[name])
    save(base/'L.cjs',lib['dist/utils/fetch.js'])
    pkgs={};todo=['redux','redux-thunk','typescript','path-to-regexp','isomorphic-fetch']
    while todo:
        name=todo.pop()
        if name in pkgs:continue
        path='node_modules/'+name;spec=pkgs[name]=lock[path]
        for child in spec.get('dependencies',{}):
            assert path+'/node_modules/'+child not in lock
            todo.append(child)
    with ThreadPoolExecutor(5) as pool:
        write(D/'packages.csv',list(pool.map(lambda pair:install(root,pair),sorted(pkgs.items()))))
    env={k:v for k,v in os.environ.items() if k.upper()=='SYSTEMROOT'}
    subprocess.run([shutil.which('node'),'--no-global-search-paths',str(D/'emit21.cjs'),API,SLICE,UTIL],cwd=base,env=env,check=True)
    checks=[]
    for name in (API,SLICE,UTIL):
        p=base/(name[:-3]+'.js')
        checks.append(dict(path=p.relative_to(base).as_posix(),sha256=digest(p.read_bytes())))
    write(D/'emit.csv',checks)
    for arm in ('L','A','S1','H'):
        target=base/'L.cjs'
        if arm!='L':
            folder='H' if arm=='H' else 'A'
            target=v20/'full'/folder/('compile-'+arm)/'dist/utils/fetch.js'
            row,=[x for x in read(D.parent/'v20/build.csv') if x['arm']==arm]
            assert digest(target.read_bytes())==row['target_js']
        maps={'chums-ducks':target.as_uri(),'./src/ducks/utils':'./src/ducks/utils.js',
             './src/api/item-searchAPI':'./src/api/item-searchAPI.js'}
        save(base/(arm+'.json'),json.dumps(dict(imports=maps)).encode())
    print('verified',len(report),'sources',len(pkgs),'packages')
if __name__=='__main__':prepare(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
