"""Additional localization only. Instrument private copies of the 1.0.0 bundles."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import sha,run_node,put,V,write_csv,rows
from fixtures import extract
def main(w):
    tests=extract(w)[1]
    case,=[c for c in tests if c['id']=='e03']
    observations=[]
    for entry in ['1.umd.cjs','1.esm.mjs']:
        pack=w/'packages/1.0.0/dist'/entry
        source=pack.read_bytes()
        ref,=[r for r in rows(V/'packages.csv') if r['path']=='dist/'+entry and r['version']=='1.0.0']
        assert sha(source)==ref['sha256']
        cond=b'if (err instanceof ConstantEvaluateError)'
        assert source.count(cond)==1
        log=b'console.log(JSON.stringify({name:err.name,constructorName:err.constructor.name,base:err instanceof Error,sub:err instanceof ConstantEvaluateError}));\n'
        root=w/'trace'/entry
        put(root/entry,source.replace(cond,log+cond))
        body="""
const assert=require('node:assert/strict')
for(const op of ['net','fs.write','child','worker','addons','ffi'])assert(!process.permission.has(op))
const {parse}=require('./'+process.argv[2])
try{parse(process.argv[3]);assert.fail()}
catch(e){assert.equal(e.name,'ConstantEvaluateError')}
"""
        put(root/'trace.cjs',body.encode())
        outputs=[]
        for _ in range(2):
            ret,out,err=run_node(root,['trace.cjs',entry,case['query']])
            assert not ret and not err
            outputs.append(json.loads(out))
        assert outputs[0]==outputs[1]
        observations.append(dict(entry=entry,case=case['id'],source=sha(source),copy=sha((root/entry).read_bytes()),**outputs[0]))
    write_csv(w/'trace.csv',observations)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    main(Path(sys.argv[1]).resolve())
