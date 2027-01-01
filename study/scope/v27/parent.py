"""Restore the X009 parent tree and type inputs. Separate download from compilation."""
from pathlib import Path
import sys,json,shutil
V=Path(__file__).resolve().parent
sys.path.insert(0,str(V))
from prepare import gitsha,locked,read,write,sha,get

def prepare(w):
    p=w/'parent'
    (p/'cache').mkdir(exist_ok=True,parents=True)
    r=next(r for r in read(V/'patches.csv') if r['id']=='X009')
    c=json.loads((w/'X009-c.json').read_bytes())
    rev=c['parents'][0]['sha']
    tree=json.loads(get('https://api.github.com/repos/'+r['repo']+'/git/trees/'+rev+'?recursive=1',w/'parent-tree.json'))
    assert not tree['truncated']
    rows=[]
    for x in tree['tree']:
        path=x['path']
        if x['type']!='blob' or not (path.endswith(('.ts','.tsx')) or path in
            ['package.json','yarn.lock','tsconfig.json','config/tsconfig.json']):continue
        oid=x['sha']
        src=w/'cache'/oid
        if src.exists():b=src.read_bytes()
        else:b=get('https://raw.githubusercontent.com/'+r['repo']+'/'+rev+'/'+path,w/('X009-'+path.replace('/','_')))
        assert gitsha(b)==oid
        (p/'cache'/oid).write_bytes(b)
        rows.append(dict(id='X009',ref='H',commit=rev,path=path,blob=oid,sha256=sha(b)))
    assert len(rows)==33
    write(p/'sources.csv',rows)
    locked(p)

def test(w):
    import build
    from build import put,run_node
    from unittest.mock import patch
    from tempfile import TemporaryDirectory
    p=w/'parent'
    assert read(p/'sources.csv')==read(V/'historical.csv') and read(p/'deps.csv')==read(V/'parent-types.csv')
    report=[]
    with TemporaryDirectory(dir=p) as tmp:
        d=Path(tmp)
        # Pin extraction to the parent lock and manifest, not the target's.
        with patch.object(build,'V',p):
            build.modules(p,d)
        for r in read(p/'sources.csv'):
            b=(p/'cache'/r['blob']).read_bytes()
            assert sha(b)==r['sha256'] and (d/r['path']).resolve().is_relative_to(d)
            if r['path'] not in ('package.json','yarn.lock'):put(d/r['path'],b)
        for label,root,compiler,args in [('H',d,'ts434',[]),('Uoff',w/'one/X009/U','ts442',['--useUnknownInCatchVariables','false','--noEmit']),
            ('Uon',w/'one/X009/U','ts442',['--useUnknownInCatchVariables','true','--noEmit'])]:
            ts=w.parent/'v10/node_modules'/compiler
            version=json.loads((ts/'package.json').read_bytes())['version']
            assert version==('4.3.4' if label=='H' else '4.4.2')
            prefix=[] if label=='H' else ['--allow-fs-read='+str(w/'one/node_modules')]
            code,out,_=run_node(root,[*prefix,ts/'lib/tsc.js','-p','.','--pretty','false',*args],ts,
                                compiling=label=='H',no_emit=label!='H')
            print(label,code,out[:290],flush=True)
            assert code==(2 if label=='Uon' else 0)
            digest=''
            if label=='H':
                actual=d/'build/out/src'
                u=w/'one/X009/U/build/out/src'
                names=['util/network.js','util/json-util.js','Exception.js']
                for name in names:
                    assert (actual/name).read_bytes()==(u/name).read_bytes(),name
                digest=sha((actual/names[0]).read_bytes())
            report.append(dict(arm=label,ts=version,exit=code,diagnostics=json.dumps(out.strip().splitlines()),target=digest))
        write(w/'switch.csv',report)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Use without -O')
    (prepare if sys.argv[2]=='prepare' else test)(Path(sys.argv[1]).resolve())
