"""Synthetic checks of selection, binding, return types and file coverage."""
from context12 import *
from predict11 import predict,codes

EXAMPLES={
    'direct':('Buffer','return (err)',1,1,'2322'),
    'permissive':('unknown','return err',1,0,''),
    'concrete':('Uint8Array','return err',1,0,'2322'),
    'cast':('Buffer','return err as Buffer',0,0,''),
    'shadow':('Buffer','function g(err: Buffer) { return err } throw err',0,0,''),
    'alias':('Buffer','const e=err; return e',0,0,'2322'),
    'nested':('void','async function g(): Promise<Buffer | Error> { return err }',1,1,'2322'),
    'literal':('"Buffer"','return err',1,0,'2322'),
}
def control(cache,version):
    files={'tsconfig.json':'{"compilerOptions":{"strict":true,"types":[],"target":"es2017"}}',
           'tsconfig.build.json':'{"extends":"./tsconfig.json","include":["src"]}',
           'ignored.ts':'export const x = 1'}
    for name,(ret,stmt,*_) in EXAMPLES.items():
        files[f'src/{name}.ts']='export function f(): '+ret+' { try { throw 0 } catch(err) { '+stmt+' } }'
    fake={'node_modules/@types/node/index.d.ts':'interface Buffer { tag: string }'}
    check=inspect_config(cache,version,files)
    build=inspect_config(cache,version,files,'tsconfig.build.json')
    assert quality(check)==quality(build)=='ok' and check['types']==[]
    assert set(check['files'])-set(build['files'])=={'ignored.ts'}
    _,raw=predict(cache,version,files)
    _,aug=predict(cache,version,{**files,**fake},['node'])
    result=[]
    for name,(ret,stmt,direct,buffer,expected) in EXAMPLES.items():
        k=f'src/{name}.ts',0
        a=keyed(check)[k]['returns']
        assert len(a)==direct and int(any(x['buffer'] for x in a))==buffer
        before,off=map(codes,raw[k])
        after,off2=map(codes,aug[k])
        assert not off2 and after==expected,(name,after,off2)
        # An unresolved Buffer inside an assertion or inner function can occur in both arms.
        assert (before!=off)==(name in ('concrete','literal')),(name,before,off)
        result.append(dict(ts=version,example=name,direct=direct,buffer=buffer,
            raw_strict=before,raw_global=off,aug_strict=after,aug_global=off2))
    return result

def controls12(cache,out):
    versions=sorted({r['new_ts'] for r in projects(out)})
    data=checked([{'id':v} for v in versions],lambda r:control(cache,r['id']),2)
    write(out/'controls.csv',[x for job in data for x in job])

if __name__=='__main__':controls12(Path(sys.argv[1]),V12)
