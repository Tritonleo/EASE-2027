"""Offline npm entry-point check. Pass a directory containing both pinned tarballs."""
import base64,hashlib,io,json,sys,tarfile,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import V,put,run_node,rows,sha
from predict import dump
def main(w):
    data=[]
    for ver in ['1.0.0','1.0.1']:
        index={r['path']:r for r in rows(V/'packages.csv') if r['version']==ver}
        archive=(w/(ver+'.tgz')).read_bytes()
        integrity='sha512-'+base64.b64encode(hashlib.sha512(archive).digest()).decode()
        assert {p['integrity'] for p in index.values()}=={integrity}
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder).resolve()
            with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as tar:
                for name in ['package.json','dist/1.esm.mjs','dist/1.umd.cjs']:
                    source=tar.extractfile('package/'+name).read()
                    assert sha(source)==index[name]['sha256']
                    put(base/'node_modules/groq-js'/name,source)
            for which in ['import','require']:
                # Same range fixture as test/evaluate.test.ts, no generated test data or loader.
                code="""const assert=require('node:assert/strict')
for(const op of ['net','fs.write','child','worker','addons','ffi'])assert(!process.permission.has(op))
async function main(){
  const {parse,evaluate}=LOAD
  const dataset=[{_id:'a',val:1},{_id:'b',val:5},{_id:'c',val:3}]
  let tree
  try {tree=parse('*[val in 1..3]._id')}
  catch(e){console.log(JSON.stringify({error:e.name,message:e.message}));return}
  const value=await evaluate(tree,{dataset})
  console.log(JSON.stringify({result:await value.get()}))
}
main()
""".replace('LOAD',"await import('groq-js')" if which=='import' else "require('groq-js')")
                put(base/'app.cjs',code.encode())
                _,out,err=run_node(base,['app.cjs'])
                actual=json.loads(out)
                assert not err
                assert actual==({'result':['a','c']} if ver=='1.0.1' else
                     {'error':'ConstantEvaluateError','message':'cannot constant evaluate'})
                print(ver,which,actual)
                data.append(dict(version=ver,loader=which,case='e03',observed=json.dumps(actual)))
    return dump(data)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    w=Path(sys.argv[1]).resolve()
    result=main(w)
    if sys.argv[2:]==['--export']:put(w/'smoke.csv',result)
    else:assert (V/'smoke.csv').read_bytes()==result
