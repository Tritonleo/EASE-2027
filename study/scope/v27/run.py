"""Offline caller replay. Does not start the application or execute upstream test programs."""
import json,sys,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
V=Path(__file__).resolve().parent
sys.path.insert(0,str(V))
from build import run_node,put,read,sha
CASES={'X001':'ok empty broken','X009':'ok empty business gateway timeout identified maintenance broken error string null',
       'X016':'ok error string null','C016':'ok ENOENT EIO','X025':'ok error string null','X044':'ok empty broken callback'}
def stage(root,d,k,a):
    src=root/k/a
    put(d/'observe.mjs',(V/'observe.mjs').read_bytes())
    put(d/'package.json',b'{"type":"commonjs"}\n')
    if k=='X009':
        base=src/'build/out/src'
        code=(base/'util/network.js').read_bytes()
        for before,after in [(b'"tslib"',b'"./tslib.mjs"'),(b'"../Exception"',b'"./Exception.mjs"'),
                             (b'"./json-util"',b'"./json-util.mjs"')]:
            assert code.count(before)==1
            code=code.replace(before,after)
        put(d/'network.mjs',code)
        put(d/'tslib.mjs',(root/'node_modules/tslib/tslib.es6.js').read_bytes())
        for name in ['Exception','util/json-util']:
            put(d/(Path(name).name+'.mjs'),(base/(name+'.js')).read_bytes())
    else:
        for name in (['error','config','unit'] if k=='X016' else ['unit']):
            put(d/(name+'.js'),(src/'out'/(name+'.js')).read_bytes())
def main(root):
    builds=read(root/'build.csv')
    assert len(builds)==24
    targets={}
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        base=Path(scratch)
        meta=dict(node=run_node(base,['--version'])[1].strip(),files={n:sha((V/n).read_bytes())
             for n in ('inputs.md','protocol.md','observe.mjs','build.py','run.py')})
        assert meta['node']=='v26.13.1'
        for b in builds:
            k,a=b['site'],b['arm']
            if a=='U':
                assert b['exit']!='0' and ('TS2571' in b['diagnostics'] or 'TS2345' in b['diagnostics'])
                continue
            assert b['exit']=='0' and b['diagnostics']=='[]'
            d=targets[k,a]=base/k/a
            stage(root,d,k,a)
        def sequence(key):
            k,x=key
            seq=[]
            for n,order in enumerate(('AST','TSA'),1):
                for i,a in enumerate(order,1):
                    code,stdout,stderr=run_node(targets[k,a],['observe.mjs',k,x])
                    lines=stdout.splitlines()
                    assert code==0 and lines[-1].startswith('V27 ') and 'ERR_ACCESS_DENIED' not in stdout+stderr
                    res=json.loads(lines[-1][4:])
                    assert (res['site'],res['input'])==(k,x)
                    seq.append(dict(arm=a,repeat=n,order=i,**res,stdout=lines[:-1],stderr=stderr.splitlines()))
            for r,y in zip(seq[:3],seq[3:][::-1],strict=True):
                assert dict(r,repeat=2,order=4-r['order'])==y
            print(k,x,*[r['branch'][0]+':'+r['out']['kind'] for r in seq[:2]],flush=True)
            return seq
        with ThreadPoolExecutor(3) as pool:
            series=pool.map(sequence,[(k,x) for k,s in CASES.items() for x in s.split()])
            records=[r for group in series for r in group]
        put(root/'observations.jsonl',b''.join((json.dumps(r)+'\n').encode() for r in records))
        put(root/'environment.json',(json.dumps(meta,indent=2)+'\n').encode())
        print('observations',len(records))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Do not use -O')
    main(Path(sys.argv[1]).resolve())
