"""Post hoc: distinguish a passing throws assertion from the error actually thrown."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import sha,put,rows,write_csv,run_node,V
from fixtures import extract
def main(out):
    cases={r['id']:r for r in extract(out.parent)[1]}
    results=[]
    for key in ('1.0.0-umd-A','1.0.0-umd-ST','1.0.0-umd-G','1.0.1-umd-published',
                '1.0.0-esm-A','1.0.0-esm-ST','1.0.0-esm-G','1.0.1-esm-published'):
        j=key.split('-')[1]
        fname='1.umd.cjs' if j=='umd' else '1.esm.mjs'
        base=out/key
        ref=next(t for t in map(json.loads,(V/'release.jsonl').read_bytes().splitlines()) if t['key']==key)
        assert sha((base/fname).read_bytes())==ref['js']
        code="""const assert=require('node:assert/strict')
for(const op of ['net','fs.write','child','worker','addons','ffi'])assert(!process.permission.has(op))
const {parse}=require('./'+process.argv[2])
for(const row of JSON.parse(process.argv[3])){
 let status='tree',name='',message=''
 try{if(row.mode)parse(row.query,{mode:row.mode});else parse(row.query)}
 catch(e){status='throw';name=e.name;message=e.message}
 console.log(JSON.stringify({id:row.id,status,name,message}))
}
"""
        put(base/'modes.cjs',code.encode())
        for n,order in enumerate([['p27','p28','p29','p30'],['p30','p29','p28','p27']],1):
            _,s,e=run_node(base,['modes.cjs',fname,json.dumps([cases[i] for i in order])])
            assert not e
            data=list(map(json.loads,s.splitlines()))
            assert [r['id'] for r in data]==order
            for row in data:results.append(dict(key=key,repeat=n,**row))
    write_csv(out/'modes.csv',results)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    main(Path(sys.argv[1]).resolve())
