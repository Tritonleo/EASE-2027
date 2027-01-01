"""Type-check only. Never execute the consumer fixture."""
import json
import re
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run25 import HERE,rows,sha,put,run_node,write_csv


def main(work,out):
    sample=(HERE/'consumer.ts').read_bytes()
    marks={i:x.split('// ')[1] for i,x in enumerate(sample.decode().splitlines(),1) if '// ' in x}
    results=[]
    for ref in ['H','A']:
        prev,=[r for r in rows(HERE.parent/'v20/build.csv') if r['arm']==ref]
        base=work/'v20/full'/ref
        root=base/('compile-'+ref)
        mods=base/'node_modules'
        compiler=mods/'typescript'
        assert json.loads((compiler/'package.json').read_bytes())['version']==prev['ts']
        decl=(root/'dist/utils/fetch.d.ts').read_bytes()
        assert sha(decl)==prev['target_dts']
        opts=(root/'tsconfig.json').read_bytes()
        assert sha(opts)==next(r['sha256'] for r in rows(HERE.parent/'v20/sources.csv')
                              if r['ref']==ref and r['path']=='tsconfig.json')
        config=dict(compilerOptions=json.loads(opts)['compilerOptions'],files=['consumer.ts'])
        assert config['compilerOptions']['strict']
        with tempfile.TemporaryDirectory(prefix='v25_',dir=base) as folder:
            tmp=Path(folder)
            put(tmp/'fetch.d.ts',decl)
            put(tmp/'consumer.ts',sample)
            put(tmp/'tsconfig.json',json.dumps(config).encode())
            code,text,_=run_node(tmp,[compiler/'lib/tsc.js','-p','.','--pretty','false','--noEmit'],mods,no_emit=True)
            assert code in [0,1,2]
            diag={}
            for line in text.splitlines():
                m=re.fullmatch(r'consumer.ts\((\d+),\d+\): error (TS\d+): (.+)',line)
                assert m,line
                pos=int(m[1])
                assert pos in marks and pos not in diag
                diag[pos]=(m[2],m[3])
            assert bool(code)==bool(diag)
            print(ref,prev['ts'],[(name,diag.get(i,('pass',))[0]) for i,name in marks.items()])
            for i,name in marks.items():
                result,message=diag.get(i,('pass',''))
                results.append(dict(arm=ref,ts=prev['ts'],line=i,trial=name,result=result,message=message,
                                   sample=sha(sample),declaration=sha(decl),
                                   dom=sha((compiler/'lib/lib.dom.d.ts').read_bytes())))
    write_csv(out/'consumer.csv',results)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
