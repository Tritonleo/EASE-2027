"""Recheck only the real changed module against the common generated declarations."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import run_node,rows,write_csv,sha,put,K,ThreadPoolExecutor
def check(out,row):
    key=row['key']
    vk,goal,arm=key.split('-')[:3]
    ts=out.parent.parent/'v10/node_modules'/vk
    common=out/(vk+'-'+goal+'-A')/'dist'
    base=out/key
    mod=out/'modules'/key
    for p in common.rglob('*.d.ts'):
        if p.name!='constantEvaluate.d.ts':put(mod/'src'/p.relative_to(common),p.read_bytes())
    put(mod/'src/rawParser.d.ts',(base/'src/rawParser.d.ts').read_bytes())
    put(mod/K,(base/K).read_bytes())
    put(mod/'tsconfig.json',(base/'tsconfig.json').read_bytes())
    code,s,err=run_node(mod,[ts/'lib/tsc.js','-p','.','--pretty','false'],ts,True)
    diagnostics=s.strip().splitlines()
    assert diagnostics==[line for line in json.loads(row['diagnostics']) if 'constantEvaluate.ts(' in line],(key,diagnostics[:3])
    assert bool(code)==(arm=='U')
    hashes={}
    for ext in ['js','d.ts']:
        p='dist/evaluator/constantEvaluate.'+ext
        value=(mod/p).read_bytes()
        assert value==(base/p).read_bytes()
        hashes[ext]=sha(value)
    return dict(key=key,exit=code,diagnostics=json.dumps(diagnostics),**hashes)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    out=Path(sys.argv[1]).resolve()
    todo=[r for r in rows(out/'build.csv') if r['ts']=='4.4.2' and r['target'] in ['ES5','ES2015'] and r['unknown']=='1']
    assert len(todo)==10
    with ThreadPoolExecutor(max_workers=2) as pool:
        write_csv(out/'modules.csv',list(pool.map(lambda row: check(out,row),todo)))
    print('OK: recompiled modules agree byte for byte')
