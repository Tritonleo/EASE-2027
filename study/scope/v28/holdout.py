"""Run the independent checks. Only the generated JSON goes to the harness."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import sha,put,write_csv,rows,run_node,V,digest
from fixtures import extract
def test(out):
    assert sha((out/'predictions.csv').read_bytes())=='c79f14657b20431e306e4be9897af0e1fe6137cf22147e6fa668cd5160ed0d54'
    meta,fixtures=extract(out.parent)
    write_csv(out/'tests.csv',meta)
    def encode(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
    write_csv(out/'cases.csv',[dict({k:r[k] for k in ('id','file','line','title','check','close','same_type')},
                        query_sha=sha(r['query'].encode()),fixture_sha=sha(encode(r))) for r in fixtures])
    raw=encode(fixtures)
    builds=[r for r in rows(out/'build.csv') if 'constantEvaluate.ts(' not in r['diagnostics']]
    runs=[]
    for n,seq in enumerate((builds,builds[::-1]),1):
        for row in seq:
            key=row['key']
            base=out/key
            assert digest(base/'dist','.js')[1]==row['js']
            put(base/'inputs.json',raw)
            put(base/'check.cjs',(V/'check.cjs').read_bytes())
            code,stdout,stderr=run_node(base,['check.cjs','forward' if n==1 else 'reverse'])
            assert not code and not stderr
            results=json.loads(stdout)
            assert not any(x.get('unchecked') for x in results)
            if n==2:results.reverse()
            assert [x['id'] for x in results]==[r['id'] for r in fixtures]
            failures=[x for x in results if not x['pass']]
            if n==1: print(key,len(failures),[x['id'] for x in failures])
            runs.append(dict(key=key,repeat=n,total=len(results),failures=failures,
                 expected_errors=[x for x in results if x['pass'] and 'error' in x],
                 phases=[x['phase'] for x in results],summary=sha(encode(results))))
    mid=len(runs)//2
    assert all(dict(x,repeat=2)==y for x,y in zip(runs[:mid],reversed(runs[mid:]),strict=True))
    put(out/'holdout.jsonl',b''.join(encode(x)+b'\n' for x in runs))
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    test(Path(sys.argv[1]).resolve())
