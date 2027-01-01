"""Compile 1.0.0 production sources under both targets without running package scripts."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import load,K,ARMS,ThreadPoolExecutor,write_csv,put,sha,digest,run_node
def main(w,out):
    out.mkdir()
    base=w/'packages/1.0.0'
    src={p.relative_to(base).as_posix():p.read_bytes() for p in (base/'src').rglob('*') if p.is_file()}
    first,arms,_=load(w)
    assert first[K]==src[K]
    assert {k for k in src if src[k]!=first.get(k)}=={'src/1.ts','src/rawParser.js','src/evaluator/functions.ts','src/evaluator/evaluate.ts'}
    def work(spec):
        ver,target,arm=spec
        ts=w.parent/'v10/node_modules'/ver
        key=ver+'-'+target+'-'+arm
        root=out/key
        for p,x in src.items():put(root/p,arms[arm].encode() if p==K else x)
        options=dict(strict=True,esModuleInterop=True,allowJs=True,moduleResolution='node',
             target=target,lib=['ES2020','DOM'],module='commonjs',types=[],declaration=True,
             rootDir='src',outDir='dist',downlevelIteration=True)
        put(root/'tsconfig.json',json.dumps(dict(compilerOptions=options,include=['src/**/*.ts'])).encode())
        code,stdout,err=run_node(root,[ts/'lib/tsc.js','-p','.','--pretty','false'],ts,True)
        errors=stdout.strip().splitlines()
        assert bool(code)==(arm=='U') and (not errors or (len(errors)==1 and 'TS2571' in errors[0])),(key,errors[:5])
        if not (root/'dist/rawParser.js').exists():put(root/'dist/rawParser.js',src['src/rawParser.js'])
        n,js=digest(root/'dist','.js')
        m,dts=digest(root/'dist','.d.ts')
        return dict(key=key,exit=code,diagnostics=json.dumps(errors),js_count=n,js=js,dts_count=m,dts=dts,
                    compiler=sha((ts/'lib/tsc.js').read_bytes()),source=sha(arms[arm].encode()))
    specs=[(v,t,k) for v in ('ts442','ts474') for t in ('ES5','ES2015') for k in ARMS]
    with ThreadPoolExecutor(max_workers=3) as pool:
        write_csv(out/'rebuild.csv',list(pool.map(work,specs)))
    print('OK: 20 source builds')
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    w=Path(sys.argv[1]).resolve()
    main(w,w/sys.argv[2])
