"""Probe the actual downstream-pinned JS module, without loading the application."""
import sys
import tempfile
from pathlib import Path
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run25 import HERE,CORE,EXTRA,observe,sha,put,rows,run_node


def main(work,out):
    base=work/'v21/run'
    src,=[x for x in rows(HERE.parent/'v21/sources.csv') if x['path']=='dist/utils/fetch.js']
    code=(base/'L.cjs').read_bytes()
    assert sha(code)==src['sha256']
    pin,=[x for x in rows(HERE.parent/'v21/versions.csv') if x['pin']==src['commit']]
    assert pin['version']=='2.4.27' and pin['fetch_js']==src['blob']
    meta=json.loads((out/'environment.json').read_bytes())
    runner=(HERE/'observe.mjs').read_bytes()
    assert meta['files']['observe.mjs']==sha(runner)
    with tempfile.TemporaryDirectory(prefix='v25_',dir=base) as folder:
        root=Path(folder)
        assert run_node(root,['--version'])[1].strip()==meta['node']
        # Mark .js as CommonJS, as when loaded from the original package.
        put(root/'dist/package.json',b'{"type":"commonjs"}\n')
        put(root/'dist/utils/fetch.js',code)
        put(root/'observe.mjs',runner)
        job=('L',root,base/'node_modules',None)
        data,seen=[],{}
        for repeat,seq in [(1,CORE+EXTRA),(2,(CORE+EXTRA)[::-1])]:
            for n,trial in enumerate(seq,1):
                rec=observe(job,'fetchJSON',trial)
                if repeat==2:
                    assert seen[trial]==rec,trial
                seen[trial]=rec
                data.append(dict(repeat=repeat,order=n,**rec))
                if repeat==1:
                    print(trial,rec['callback'],rec['out']['name'],rec['out']['sameReason'],flush=True)
        put(out/'later.jsonl',b''.join((json.dumps(r)+'\n').encode() for r in data))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
