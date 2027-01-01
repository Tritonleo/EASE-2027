"""Offline D033. Pass the v28 work directory, then a fresh run name."""
from pathlib import Path
import csv,hashlib,json,os,re,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
V=Path(__file__).resolve().parent
sys.path.insert(0,str(V.parent/'v22'))
from replay import run_node,sha,put,write_csv,NODE,rows
C='30294f20497c49ed447499c7812c5e970759842b'
H='8276b6f4899ee95724056eeb1fdd69741af40c28'
K='src/evaluator/constantEvaluate.ts'
ARMS='UASTG'
def blob(x):
    return hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()
def load(w):
    repo=w.parent/'v20/git/D033'
    def git(*args):
        return subprocess.check_output(['git','-C',repo,*args],env=dict(os.environ,GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1',GIT_TERMINAL_PROMPT='0'))
    assert git('diff','--name-only',H,C).decode().splitlines()==[K]
    meta=[]
    cache=w/'blobs'
    src={}
    for rev in (C,H):
        for line in git('ls-tree','-r',rev).decode().splitlines():
            head,name=line.split('\t')
            if rev==H and name!=K:continue
            if not (name.startswith('src/') or name in ['tsconfig.json','README.md','API.md','vite.config.js','package.json']):continue
            assert re.fullmatch(r'[\w./-]+',name) and '..' not in name and head.startswith('100644 blob ')
            oid=head.split()[2]
            file=cache/oid
            x=file.read_bytes() if file.exists() else git('cat-file','blob',oid)
            assert blob(x)==oid
            meta.append(dict(commit=rev,path=name,blob=oid,sha256=sha(x)))
            if rev==C:src[name]=x
            else:old=x
    a=src[K].decode()
    u=old.decode()
    test="err.name === 'ConstantEvaluateError'"
    assert u.count(test)==1 and a==u.replace(test,"err instanceof ConstantEvaluateError")
    assert 'strict' in json.loads(src['tsconfig.json'])['compilerOptions']
    arms={'U':u,'A':a,'S':u.replace('catch (err)','catch (err: any)'),
          'T':u.replace('err.name','(err as Error).name'),
          'G':u.replace(test,'err instanceof Error && '+test)}
    return src,arms,meta
def digest(base,ending):
    paths=sorted(p.relative_to(base).as_posix() for p in base.rglob('*'+ending))
    return len(paths),sha(json.dumps([(n,sha((base/n).read_bytes())) for n in paths]).encode())
def compile_one(w,out,src,arms,version,target,arm,unknown=True):
    ts=w.parent/'v10/node_modules'/version
    ver=json.loads((ts/'package.json').read_bytes())['version']
    key=version+'-'+target+'-'+arm+('' if unknown else '-off')
    base=out/key
    for p,x in src.items():
        if p.startswith('src/'):put(base/p,arms[arm].encode() if p==K else x)
    options=dict(strict=True,esModuleInterop=True,lib=['ES2020','DOM'],module='commonjs',types=[],
                 downlevelIteration=True,declaration=True,outDir='dist',rootDir='src')
    if target!='default':options['target']=target
    if not unknown:options['useUnknownInCatchVariables']=False
    put(base/'tsconfig.json',json.dumps(dict(compilerOptions=options,include=['src/**/*.ts'])).encode())
    code,stdout,_=run_node(base,[ts/'lib/tsc.js','-p','.','--pretty','false'],ts,True)
    diagnostics=stdout.strip().splitlines()
    if any(not re.search(r'constantEvaluate.ts\(47,\d+\): error TS(2571|18046):|evaluate.ts\(51,7\): error TS2741: Property .Selector. is missing',s) for s in diagnostics):
        raise ValueError((key,diagnostics[:8]))
    put(base/'dist/rawParser.js',src['src/rawParser.js'])
    put(base/'probe.cjs',(V/'probe.cjs').read_bytes())
    nj,j=digest(base/'dist','.js')
    nd,d=digest(base/'dist','.d.ts')
    return dict(key=key,ts=ver,target=target,arm=arm,unknown=int(unknown),exit=code,
                diagnostics=json.dumps(diagnostics),js_count=nj,js=j,dts_count=nd,dts=d,
                source=sha(arms[arm].encode()),compiler=sha((ts/'lib/tsc.js').read_bytes()))
def main(w,out):
    out.mkdir()
    src,arms,meta=load(w)
    write_csv(out/'sources.csv',meta)
    specs=[(ts,target,k,True) for ts in ('ts442','ts474') for target in ('ES5','ES2015','ES2019') for k in ARMS]
    specs+=[('ts442','default',k,True) for k in ARMS]
    specs+=[('ts442',target,'U',False) for target in ('ES5','ES2015')]
    specs+=[('ts434',target,'U',True) for target in ('ES5','ES2015')]
    with ThreadPoolExecutor(max_workers=3) as pool:
        builds=list(pool.map(lambda args:compile_one(w,out,src,arms,*args),specs))
    write_csv(out/'build.csv',builds)
    obs=[]
    for n,seq in enumerate((builds,builds[::-1]),1):
        for b in seq:
            if 'constantEvaluate.ts(' in b['diagnostics']:continue
            _,result,err=run_node(out/b['key'],['probe.cjs'])
            assert not err,err[:300]
            obs.append(dict(key=b['key'],repeat=n,**json.loads(result)))
    mid=len(obs)//2
    assert all(dict(x,repeat=2)==y for x,y in zip(obs[:mid],reversed(obs[mid:]),strict=True))
    put(out/'visible.jsonl',b''.join((json.dumps(x)+'\n').encode() for x in obs))
    put(out/'environment.json',json.dumps(dict(node=subprocess.check_output([NODE,'--version']).decode().strip(),
        files={p:sha((V/p).read_bytes()) for p in ['protocol.md','visible.md','build.py','probe.cjs']}),indent=2).encode()+b'\n')
    print('OK',len(builds),len(obs))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('requires assertions')
    w=Path(sys.argv[1]).resolve()
    main(w,w/sys.argv[2])
