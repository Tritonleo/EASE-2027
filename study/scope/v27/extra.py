"""Post hoc: run a real logging path and check the declared callback argument type."""
import json,re,sys,tempfile
from pathlib import Path
V=Path(__file__).resolve().parent
sys.path.insert(0,str(V))
from build import put,run_node,write,read,sha,inputs
from prepare import gitsha,get
from run import stage

def logs(w,folder):
    root=w/'one'
    summary=[]
    for arm in 'AS':
        tmp=folder/arm
        stage(root,tmp,'X009',arm)
        src=root/'X009'/arm/'build/out/src'
        def code(file):return (src/file).read_text(encoding='utf8')
        lg=code('Logger.js').replace('import { loggerContext } from "./platform/logger-context";','const loggerContext={};')
        lg=lg.replace('import { errorToException } from "./util/error-util";','const errorToException=()=>{throw Error("unused")};')
        lg=lg.replace('"./app"','"./app.mjs"').replace('"./Exception"','"./Exception.mjs"')
        put(tmp/'logger.mjs',lg.encode())
        put(tmp/'app.mjs',b'export const app={};\n')
        for file,name in [('index','index'),('SilentOnNetworkConnectionError','silent')]:
            js=code('decorator/'+file+'.js')
            js=re.sub(r'^export \{[^\n]+\n','',js,flags=re.M)
            for old,new in [('../Exception','Exception'),('../app','app'),('../util/json-util','json-util'),('./index','index')]:
                js=js.replace('"'+old+'"','"./'+new+'.mjs"')
            put(tmp/(name+'.mjs'),js.encode())
        put(tmp/'down.mjs',(V/'down.mjs').read_bytes())
    for case in ['ok','gateway','timeout','identified']:
        before={}
        for n,order in enumerate(('AS','SA'),1):
            for arm in order:
                code,out,err=run_node(folder/arm,['down.mjs',case])
                rec=json.loads(out)
                reference,=[r for r in map(json.loads,(root/'observations.jsonl').read_bytes().splitlines())
                            if r['site']=='X009' and r['input']==case and r['repeat']==1 and r['arm']==arm]
                assert not code and err.splitlines()==reference['stderr'] and rec['sample']==case
                if n==1:before[arm]=rec
                else:assert rec==before[arm]
                summary.append(dict(arm=arm,repeat=n,**rec))
        print(case,[(r['result'],r['logs']) for r in before.values()])
    put(w/'down.jsonl',b''.join((json.dumps(r)+'\n').encode() for r in summary))

def callback(w,base):
    row,=[r for r in read(V/'patches.csv') if r['id']=='X044']
    decl=get('https://raw.githubusercontent.com/'+row['repo']+'/'+row['commit']+'/src/database/IDatabase.ts',
             w/'X044-src_database_IDatabase.ts')
    assert gitsha(decl)=='aec2d6430133cd9cd64ebc8b3a81549c4625239e'
    typedef=decl.decode().splitlines()[40]
    assert 'DbLoadCallback<T>' in typedef and 'Error | undefined' in typedef
    data=inputs(w)
    ts=w.parent/'v10/node_modules/next-ts'
    table=[]
    for arm in ['A','U','S']:
        ref='A' if arm=='A' else 'H'
        z=data['X044',ref,'src/database/PostgreSQL.ts'].decode()
        method=z[z.index('  loadCloneableGame('):z.index('  getGame(')]
        if arm=='S':
            assert method.count('catch (exception)')==1
            method=method.replace('catch (exception)','catch (exception: any)')
        # Unmodified method body. Client is an in-memory test double; no database package.
        program=typedef+"""
type GameId=string
type SerializedGame=object
export function check(input:string,fail:boolean){
  const probe=new Subject(input)
  const events:string[]=[]
  const cb:DbLoadCallback<SerializedGame>=(err,data)=>{
    events.push(err===undefined ? 'data' : err instanceof Error ? err.name : typeof err)
    if(fail && events.length===1)throw 'sample'
  }
  probe.loadCloneableGame('fixture',cb)
  return events
}
class Subject{
  constructor(private value:string){}
  client={
    query:(_text:string,_params:string[],cb:(e:Error|undefined,r:{rows:{game:string}[]})=>void)=>
      cb(undefined,{rows:[{game:this.value}]})
  }
"""+method+"}\n"
        root=base/('check'+arm)
        put(root/'probe.ts',program.encode())
        put(root/'tsconfig.json',b'{"compilerOptions":{"strict":true,"target":"es2019","module":"commonjs","types":[],"declaration":true}}')
        code,out,_=run_node(root,[ts/'lib/tsc.js','-p','.','--pretty','false'],ts,True)
        print('X044',arm,code,out[:138])
        assert (code==0)==(arm!='U')
        if arm=='U':assert 'TS2345' in out
        for case in ('ok','broken','callback'):
            events=''
            if code==0:
                line="const r=require('./probe.js').check("+json.dumps('{' if case=='broken' else '{}')+','+json.dumps(case=='callback')+");console.log(JSON.stringify(r))"
                out1=run_node(root,['-e',line])[1].strip()
                out2=run_node(root,['-e',line])[1].strip()
                assert out1==out2
                events=out1
            table.append(dict(arm=arm,case=case,decl=gitsha(decl),method=sha(method.encode()),program=sha(program.encode()),
                              diagnostics=json.dumps(out.strip().splitlines()),events=events))
    write(w/'callback.csv',table)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O')
    w=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(dir=w) as td:
        logs(w,Path(td))
        callback(w,Path(td))
