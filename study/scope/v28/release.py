"""Replay both npm formats verbatim, one-condition interventions, and tsc builds."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import sha,put,write_csv,run_node,rows,digest,V,blob
from fixtures import extract,FILES
RFILES={'test/parse.test.ts':'252dd6fb967e73769421db2a5368e983fbe4c1ec',
        'test/evaluate.test.ts':'2043c1cb8b7e1800cc257e4088edc97b39f4fc0d',
        'test/functions.test.ts':'8e2c49b280d63aa1741adb44d2d55c67288cfea0',
        'test/testUtils.ts':'c9f27a5c17d3e89dee3eb7ff28ee273a876a9dc5',
        'tsconfig.json':'98c476c564401cc0ffde7bb500288c31ce6b32b7',
        'rollup.config.js':'0608d77f21a5dda0eb0af6be74b35295b8140183'}
def main(w,out):
    _,cases=extract(w)
    code={}
    for file,oid in RFILES.items():
        x=(w/'blobs'/oid).read_bytes()
        assert blob(x)==oid
        code[file]=x.decode()
    repeats=[]
    for r in cases:
        file='test/'+r['file']+'.test.ts'
        source=code[file]
        title=r['title'] if r['id']!='p06' else 'when querying with a syntax error'
        line=source[:source.index("t.test('"+title+"'")].count('\n')+1
        assert r['query'] in source
        repeats.append(dict(id=r['id'],file=file,blob=RFILES[file],line=line))
    write_csv(out/'retained.csv',repeats)
    pinned=rows(V/'packages.csv')
    for p in pinned:
        assert sha((w/'packages'/p['version']/p['path']).read_bytes())==p['sha256']
    jobs=[]
    for fmt in ['umd.cjs','esm.mjs']:
        for ver,arm in [('1.0.0','A'),('1.0.0','ST'),('1.0.0','G'),('1.0.1','published')]:
            entry='1.'+fmt
            x=(w/'packages'/ver/'dist'/entry).read_bytes()
            key=ver+'-'+fmt[:3]+'-'+arm
            base=out/key
            old=b'err instanceof ConstantEvaluateError'
            if arm in ['ST','G']:
                assert x.count(old)==1
                x=x.replace(old,(b'err instanceof Error && ' if arm=='G' else b'')+b"err.name === 'ConstantEvaluateError'")
            put(base/entry,x)
            jobs.append((base,entry,sha(x)))
    for b in rows(out/'rebuild.csv'):
        if b['exit']!='0':continue
        base=out/b['key']
        assert digest(base/'dist','.js')[1]==b['js']
        jobs.append((base,'dist/1.js',b['js']))
    obs=[]
    for n,seq in enumerate((jobs,jobs[::-1]),1):
        for base,entry,js in seq:
            put(base/'inputs.json',json.dumps(cases).encode())
            for name in ['probe','check']:
                s=(V/(name+'.cjs')).read_text(encoding='utf8').replace('./dist/index.js','./'+entry)
                if name=='probe':
                    s='\n'.join(line for line in s.split('  // Independent')[0].splitlines()
                             if 'tryConstantEvaluate' not in line)+'\n  console.log(JSON.stringify(rows))\n}\nmain()\n'
                put(base/(name+'.cjs'),s.encode())
            def execute(file):
                _,out,err=run_node(base,[file,'forward' if n==1 else 'reverse'])
                assert not err,err[:240]
                return json.loads(out)
            visible=execute('probe.cjs')
            tests=execute('check.cjs')
            if n==2:tests.reverse()
            assert [r['id'] for r in tests]==[r['id'] for r in cases] and not any(r.get('unchecked') for r in tests)
            failures=[r for r in tests if not r['pass']]
            if n==1:print(base.name,len(failures),visible[0]['phase'],flush=True)
            obs.append(dict(key=base.name,repeat=n,js=js,visible=visible,total=len(tests),
                    failures=failures,summary=sha(json.dumps(tests,sort_keys=True,separators=(',',':')).encode())))
    mid=len(obs)//2
    assert all(dict(x,repeat=2)==y for x,y in zip(obs[:mid],reversed(obs[mid:]),strict=True))
    put(out/'release.jsonl',b''.join(json.dumps(x,separators=(',',':')).encode()+b'\n' for x in obs))
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    out=Path(sys.argv[1]).resolve()
    main(out.parent,out)
