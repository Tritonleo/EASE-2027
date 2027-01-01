"""Replay the archived V21 caller using offline data URLs in Node."""
import json
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run25 import HERE,rows,sha,put,run_node,build,candidates,write_csv

ARMS=['A','S1','T1','F1','H','L']
INPUTS=['default','string','object','null','success','empty']


def run(work,out):
    caller=work/'v21/run'
    dest=HERE.parent/'v21'
    previous={r['arm']:r for r in rows(out/'build.csv')}
    with ExitStack() as stack, ThreadPoolExecutor(2) as pool:
        def temp(parent):
            return Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='v25_',dir=parent)))
        scratch=temp(caller)
        assert run_node(scratch,['--version'])[1].strip()==json.loads((out/'environment.json').read_bytes())['node']
        put(scratch/'package.json',b'{"type":"module"}\n')
        for r in rows(dest/'emit.csv'):
            code=(caller/r['path']).read_bytes()
            assert sha(code)==r['sha256']
            for old,new in [(b'"chums-ducks"',b'"../../adapter.mjs"'),(b'"../utils"',b'"../utils.js"'),
                            (b'"../../api/item-searchAPI"',b'"../../api/item-searchAPI.js"')]:
                code=code.replace(old,new)
            put(scratch/r['path'],code)
        for name in ['adapter.mjs','state.mjs']:
            put(scratch/name,(HERE/name).read_bytes())
        locked=(caller/'L.cjs').read_bytes()
        assert sha(locked)==next(r['sha256'] for r in rows(dest/'sources.csv') if r['path']=='dist/utils/fetch.js')
        put(scratch/'L.cjs',locked)
        libs={'L':(scratch/'L.cjs',[])}
        jobs=[]
        for label,files in candidates(work,scratch).items():
            if label in ARMS:
                root=work/'v20/full'/('H' if label=='H' else 'A')
                jobs.append((label,temp(root),root/'node_modules',files))
        for job,b in zip(jobs,pool.map(build,jobs),strict=True):
            label,folder,mods,_=job
            assert all(previous[label][k]==str(v) for k,v in b.items())
            libs[label]=(folder/'dist/utils/fetch.js',['--allow-fs-read='+str(p) for p in (folder/'dist',mods)])
        assert set(libs)==set(ARMS)
        def scenario(case):
            records=[]
            for n,order in enumerate((ARMS,ARMS[::-1]),1):
                for arm in order:
                    target,extra=libs[arm]
                    code,stdout,stderr=run_node(scratch,extra+['state.mjs',target,case],caller/'node_modules')
                    assert code==0 and 'ERR_ACCESS_DENIED' not in stdout+stderr
                    last=stdout.splitlines()[-1]
                    assert last.startswith('V25 ')
                    row=json.loads(last[4:])
                    assert row['input']==case
                    records.append(dict(repeat=n,arm=arm,**row))
            for l,r in zip(records[:6],records[6:][::-1],strict=True):
                assert dict(l,repeat=2)==r
            print(case,[r['after'] or '(empty)' for r in records[:6]],flush=True)
            return records
        data=[r for result in pool.map(scenario,INPUTS) for r in result]
        write_csv(out/'state.csv',data)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
