"""Retrieve source text and declaration-only dependencies. Does not run any package."""
import base64,csv,hashlib,io,json,re,sys,tarfile,urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collect import V,read,write,get,sha

paths={'X001':'packs/scripts/run-migration.ts','X009':'src/util/network.ts','X016':'packages/cli/src/install.ts',
       'X025':'generator/gapic-generator-typescript/typescript/src/generator.ts','X044':'src/database/PostgreSQL.ts',
       'C016':'packages/circleci/src/circleci-config.ts'}

def gitsha(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def retrieve(w,r):
    k=r['id']
    base='https://api.github.com/repos/'+r['repo']
    cache=w/'cache'
    cache.mkdir(exist_ok=True)
    c=json.loads(get(base+'/commits/'+r['commit'],w/(k+'-c.json')))
    assert c['sha']==r['commit'] and len(c['parents'])==1
    parent=c['parents'][0]['sha']
    assert re.fullmatch('[a-f0-9]{40}',parent)
    records=[]
    if k in ['X009','X016']:
        t=json.loads(get(base+'/git/trees/'+r['commit']+'?recursive=1',w/(k+'-tree.json')))
        assert not t['truncated'] and t['sha'] in (c['sha'],c['commit']['tree']['sha'])
        root=b''.join(x['mode'].lstrip('0').encode()+b' '+x['path'].encode()+b'\0'+bytes.fromhex(x['sha'])
                      for x in t['tree'] if '/' not in x['path'])
        assert hashlib.sha1(b'tree '+str(len(root)).encode()+b'\0'+root).hexdigest()==c['commit']['tree']['sha']
        wanted={x['path']:x['sha'] for x in t['tree'] if x['type']=='blob' and
                (x['path'].endswith(('.ts','.tsx')) or x['path'] in ('yarn.lock','package.json','tsconfig.json','config/tsconfig.json','tsconfig.settings.json'))}
        if any(not (cache/oid).is_file() for oid in wanted.values()):
            url='https://codeload.github.com/'+r['repo']+'/tar.gz/'+r['commit']
            with urllib.request.urlopen(url,timeout=30) as res:
                archive=res.read(8388609)
                assert len(archive)<=8388608
            with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as tar:
                for m in tar:
                    name=m.name.partition('/')[2]
                    if m.isfile() and name in wanted:
                        assert m.size<4194304
                        b=tar.extractfile(m).read()
                        assert gitsha(b)==wanted[name]
                        (cache/wanted[name]).write_bytes(b)
        for name,oid in sorted(wanted.items()):
            b=(cache/oid).read_bytes()
            assert gitsha(b)==oid
            records.append(dict(id=k,ref='A',commit=r['commit'],path=name,blob=oid,sha256=sha(b)))
    for tag in [k]+(['C016'] if k=='X016' else []):
        path=paths[tag]
        patch=(w/(k+'.patch')).read_text(encoding='utf8',errors='replace')
        part=patch.split('diff --git a/'+path+' b/'+path+'\n')[1]
        old,new=re.match(r'index ([0-9a-f]+)\.\.([0-9a-f]+)',part).groups()
        for ref,rev,prefix in [('A',r['commit'],new),('H',parent,old)]:
            if ref=='A' and k in ('X009','X016'):
                oid=next(s['blob'] for s in records if s['path']==path)
                assert oid.startswith(prefix)
                continue
            url='https://raw.githubusercontent.com/'+r['repo']+'/'+rev+'/'+path
            b=get(url,w/(tag+'-'+ref+'.txt'))
            oid=gitsha(b)
            assert oid.startswith(prefix),(tag,ref)
            (cache/oid).write_bytes(b)
            records.append(dict(id=k,ref=ref,commit=rev,path=path,blob=oid,sha256=sha(b)))
    print(k,len(records),flush=True)
    return records

def locked(w):
    rows=read(w/'sources.csv')
    z=(w/'cache'/next(x['blob'] for x in rows if x['id']=='X009' and x['path']=='yarn.lock')).read_text(encoding='utf8')
    names=set(['react','react-redux','redux','redux-saga','immer','csstype','redux-thunk',
      'jest-matcher-utils','jest-diff','pretty-format','@jest/types','@jest/expect-utils','@jest/schemas',
      'expect','jest-message-util','@babel/types','@babel/parser','jest-mock','jest-util','@babel/core',
      'symbol-observable','react-is','@types/react-native','hoist-non-react-statics','tslib'])
    seen={}
    for block in z.split('\n\n'):
        if not block or block[0]=='#':continue
        nm=block.splitlines()[0].strip('"').split('@',1)[0] if not block.startswith('"@') else '@'+block[2:].split('@')[0]
        if not (nm.startswith(('@types/','@redux-saga/')) or nm in names):continue
        v=re.search('version "([^"]+)"',block)[1]
        if nm=='tslib' and v!='2.3.0' or nm in seen:continue
        url='https://registry.npmjs.org/'+nm+'/-/'+nm.split('/')[-1]+'-'+v+'.tgz'
        assert re.fullmatch(r'[@\w./-]+',nm) and '..' not in nm and re.fullmatch(r'\d+(\.\d+){2}',v)
        integ=re.search('integrity (\\S+)',block)[1]
        seen[nm]=(nm,v,url,integ)
    def download(args):
        nm,v,url,integ=args
        path=w/'types'/(nm.replace('/','_')+'.tgz')
        if not path.exists():
            with urllib.request.urlopen(url,timeout=24) as resp:b=resp.read(8388609)
        else:b=path.read_bytes()
        alg,h=integ.split('-',1)
        assert len(b)<=8388608 and alg in ('sha1','sha512') and hashlib.new(alg,b).digest()==base64.b64decode(h)
        if not path.exists():path.write_bytes(b)
        return dict(name=nm,version=v,integrity=integ,sha256=sha(b))
    (w/'types').mkdir(exist_ok=True)
    with ThreadPoolExecutor(5) as pool:deps=list(pool.map(download,seen.values()))
    write(w/'deps.csv',deps)
    print('locked types',len(deps),flush=True)

if __name__=='__main__':
    w=Path(sys.argv[1])
    recs=[x for x in read(w/'patches.csv') if x['id'] in paths]
    with ThreadPoolExecutor(3) as pool:
        rows=[r for part in pool.map(lambda r:retrieve(w,r),recs) for r in part]
    write(w/'sources.csv',rows)
    locked(w)
