"""Offline V27 construction and compiler checks. Trusted cached tsc only."""
import io,json,re,sys,tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
V=Path(__file__).resolve().parent
sys.path[:0]=[str(V),str(V.parent/'v22')]
from prepare import paths,gitsha
from collect import read,write,sha
from replay import run_node,put

SITES=['X001','X009','X016','C016','X025','X044']
VERS={'X001':'ts442','X009':'ts442','X016':'ts442','C016':'ts442','X025':'ts443','X044':'next-ts'}
# Direct comparison lines in the changed file and parent, inclusive.
RANGES={'X001':(147,155,152),'X009':(80,87,88),'X016':(19,25,21),
        'C016':(38,43,43),'X025':(292,298,293),'X044':(98,106,105)}
def inputs(w):
    data={}
    for r in read(V/'sources.csv'):
        b=(w/'cache'/r['blob']).read_bytes()
        assert sha(b)==r['sha256'] and gitsha(b)==r['blob']
        data[r['id'],r['ref'],r['path']]=b
    return data

def modules(w,base):
    for r in read(V/'deps.csv'):
        name=r['name']
        assert re.fullmatch(r'@?[\w.-]+(/[\w.-]+)?',name) and '..' not in name
        b=(w/'types'/(name.replace('/','_')+'.tgz')).read_bytes()
        assert sha(b)==r['sha256']
        with tarfile.open(mode='r:gz',fileobj=io.BytesIO(b)) as f:
            for m in f:
                rel=m.name.partition('/')[2]
                if not m.isfile() or not (rel.endswith('.d.ts') or rel=='package.json' or
                                          (name=='tslib' and rel=='tslib.es6.js')):continue
                assert m.size<10_000_000 and re.fullmatch(r'[\w.@ /-]+',rel) and '..' not in rel
                dst=base/'node_modules'/name/rel
                assert dst.resolve().is_relative_to(base)
                put(dst,f.extractfile(m).read())
        meta=json.loads((base/'node_modules'/name/'package.json').read_bytes())
        assert meta['name']==name and meta['version']==r['version']

def sources(data,k):
    name=paths[k]
    project='X016' if k=='C016' else k
    a,h=[data[project,ref,name].decode('utf8') for ref in ('A','H')]
    i,j,m=RANGES[k]
    block=a.splitlines(True)[i-1:j]
    before=''.join(h.splitlines(True)[(291 if k=='X025' else i)-1:m])
    new=''.join(block)
    assert new.count('catch (')==before.count('catch (')==1,(k,new,before)
    if k in ('X009','X016','C016'):
        assert a.replace(new,before)==h
    anyblock=re.sub(r'catch \((\w+)\)',r'catch (\1: any)',before)
    assert anyblock!=before
    parts={'A':new,'U':before,'S':anyblock}
    casts={'X001':('e.message','(e as Error).message'),'X009':('e.message','(e as Error).message'),
           'X016':('errors.push(err)','errors.push(err as Error)'),
           'C016':('err.code','(err as NodeJS.ErrnoException).code'),
           'X025':('err.toString()','(err as {toString(): string}).toString()'),
           'X044':('cb(exception,','cb(exception as Error,')}
    x,y=casts[k]
    assert before.count(x)==1,k
    parts['T']=before.replace(x,y)
    if k=='X009':return {key:a.replace(new,value) for key,value in parts.items()}
    if k=='X016':
        # Same function, two local imports. The fake configuration supplies inert tasks.
        pattern=a.replace("from '@dotcom-tool-kit/error'","from './error'")
    if k=='C016':
        body=''.join(a.splitlines(True)[33:47]).replace("fs.readFile(this.circleConfigPath, 'utf8')","this.read()")
        pattern="""declare namespace NodeJS { interface ErrnoException extends Error { code?: string } }
export class Reader {
  private _circleConfigRaw?: string
  constructor(private read: () => Promise<string>) {}
"""+body+"}\n"
    if k=='X001':
        pattern="""export async function readJSON(content:string):Promise<unknown>{
  const filePath='fixture.json';
  let source:unknown;
"""+new+"  return source;\n}\n"
    if k=='X025':
        pattern="""export class Subject{
  response:{error?: string}={};
  async generate(step:()=>Promise<void>):Promise<void>{
    try {
      await step();
"""+new+"  }\n}\n"
    if k=='X044':
        pattern="""export function restore(input:string,cb:(err:Error|undefined, data:unknown)=>void):void{
  const game_id='fixture', res={rows:[{game:input}]};
"""+new+"}\n"
    assert pattern.count(new)==1
    return {key:pattern.replace(new,value) for key,value in parts.items()}

def build(root,tool,k,arm,src,data):
    d=root/k/arm
    full=k=='X009'
    if full:
        for (project,ref,name),b in data.items():
            if project!=k or ref!='A' or name in ('package.json','yarn.lock'):continue
            assert (d/name).resolve().is_relative_to(d)
            put(d/name,b if name!=paths[k] else src.encode())
        config=json.loads((d/'config/tsconfig.json').read_bytes())
        assert config['compilerOptions']['strict'] and not config['compilerOptions'].get('plugins')
        dist=d/'build/out'
    else:
        cfg={'strict':True,'target':'es2019','module':'commonjs','declaration':True,'outDir':'out','types':[]}
        put(d/'tsconfig.json',json.dumps(dict(compilerOptions=cfg,include=['*.ts'])).encode())
        put(d/'unit.ts',src.encode())
        if k=='X016':
            put(d/'error.ts',data['X016','A','packages/error/src/index.ts'])
            put(d/'config.ts',b"""interface Hook {check():Promise<boolean>;install():Promise<void>}
export const hooks:Record<string, new()=>Hook>={}
export async function loadConfig(opts:{checkInstall:false}) {return {hooks}}
""")
        dist=d/'out'
    ts=tool/VERS[k]
    version=json.loads((ts/'package.json').read_bytes())['version']
    assert version=={'ts442':'4.4.2','ts443':'4.4.3','next-ts':'4.4.4'}[VERS[k]]
    args=['--allow-fs-read='+str(root/'node_modules'),ts/'lib/tsc.js','-p','.','--pretty','false']
    code,out,_=run_node(d,args,ts,True)
    diag=out.replace(str(root),'<root>').replace(str(tool),'<ts>').strip().splitlines()
    def bundle(ext):
        files=sorted((p.relative_to(dist).as_posix(),sha(p.read_bytes())) for p in dist.rglob(ext))
        return len(files),sha(json.dumps(files).encode())
    nj,js=bundle('*.js')
    nd,decl=bundle('*.d.ts')
    print(k,arm,code,nj,nd,len(diag),diag[:2],flush=True)
    return dict(site=k,arm=arm,ts=version,tsc=sha((ts/'lib/tsc.js').read_bytes()),exit=code,
                diagnostics=json.dumps(diag),source=sha(src.encode()),js_count=nj,js=js,dts_count=nd,dts=decl)

def main(w,root):
    root.mkdir(parents=True,exist_ok=False)
    data=inputs(w)
    modules(w,root)
    jobs=[(k,arm,src) for k in ['X009']+[x for x in SITES if x!='X009'] for arm,src in sources(data,k).items()]
    tools=w.parent/'v10/node_modules'
    with ThreadPoolExecutor(3) as pool:
        rows=list(pool.map(lambda job:build(root,tools,*job,data),jobs))
    write(root/'build.csv',rows)

if __name__=='__main__':
    assert __debug__
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
