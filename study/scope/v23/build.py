"""Local only. Reconstruct P076 from verified source and dependency caches."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import V, REFS, cached, unpack, sources, packages, sha, write_csv
sys.path.insert(0, str(V.parent/'v22'))
from replay import run_node, put, rows, SAFE
import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor

TARGET='src/environment.ts'
ARMS=['A','S','T','H']
MODES=['A','S','T','U','H','Hnew']


def restore(work,root):
    tree={}
    refrows=[]
    pkg=[]
    for ref in REFS:
        tree[ref],info=sources(work,ref)
        refrows.extend(info)
        for item in packages(tree[ref]):
            buf=cached(work,item)
            pkg.append(dict(ref=ref,**item,sha256=sha(buf)))
            unpack(root/ref,item,buf)
    assert refrows == rows(work/'v23/sources.csv')
    assert pkg == rows(work/'v23/packages.csv')
    a,h=tree['A'][TARGET],tree['H'][TARGET]
    assert a.count(b'catch (error)')==h.count(b'catch (error)')==1
    pos=a.index(b'catch (error)')
    original=h[h.index(b'catch (error)'):]
    assert original.strip()==b'catch (error) {\n    core.warning(error)\n    return error.status\n  }\n}'
    u=a[:pos]+original
    s=u.replace(b'catch (error)',b'catch (error: any)')
    t=u.replace(b'core.warning(error)',b'core.warning(error as Error)').replace(
        b'return error.status',b'return (error as RequestError).status')
    assert t.count(b' as Error)')==t.count(b' as RequestError)')==1
    assert a.count(b'...github.context.repo')==h.count(b'...github.context.repo')==1
    tree.update({arm:{**tree['A'],TARGET:src} for arm,src in [('U',u),('S',s),('T',t)]})
    tree['Hnew']=tree['H']
    return tree


def directory(root,arm):
    return root/('H' if arm.startswith('H') else 'A')/arm


def compile_one(root,tree,arm):
    cwd=directory(root,arm)
    modules=cwd.parent/'node_modules'
    compiler=root/('H' if arm=='H' else 'A')/'node_modules/typescript'
    version=json.loads((compiler/'package.json').read_bytes())['version']
    assert version==('4.3.5' if arm=='H' else '4.5.2')
    for name,data in tree[arm].items():
        if name!='package-lock.json':
            put(cwd/name,data)
    def tsc(args):
        # Hnew reuses H sources and declarations but the newer compiler.
        dep=modules if arm!='Hnew' else root
        code,text,_=run_node(cwd,[compiler/'lib/tsc.js','--pretty','false',*args],dep,True)
        return code,text.replace(str(root),'<work>').strip().splitlines()
    def digest(pat):
        files=sorted((p.name if p.parent==cwd/'lib' else p.relative_to(cwd/'lib').as_posix(),
                      sha(p.read_bytes())) for p in (cwd/'lib').rglob(pat))
        assert len(files)==8,files
        return sha(json.dumps(files).encode())
    exit,msg=tsc(['-p','.'])
    js=digest('*.js')
    assert not list((cwd/'lib').rglob('*.d.ts'))
    tar=(cwd/'lib/environment.js').read_bytes()
    assert tar.count(b'github.context.repo')==1
    assert tar.count(b'.deleteAnEnvironment(')==1
    assert re.search(rb'\.deleteAnEnvironment\(Object\.assign\(\{ environment_name: [^;\n]+?, github\.context\.repo\)\)',tar)
    declarations=caller=decl=''
    if not exit and not msg:
        status,lines=tsc(['-p','.','--declaration','--emitDeclarationOnly'])
        assert not status and not lines,lines
        assert js==digest('*.js')
        declarations=digest('*.d.ts')
        decl=(cwd/'lib/environment.d.ts').read_text(encoding='utf8').strip()
        if arm in ARMS:
            put(cwd/'caller.ts',(V/'caller.ts').read_bytes())
            caller=compile_caller(root,arm)
    print(arm,version,exit,len(msg),msg[:3],flush=True)
    return dict(arm=arm,ts=version,exit=exit,diagnostics=json.dumps(msg),src=sha(tree[arm][TARGET]),
                js=js,target_js=sha(tar),declarations=declarations,signature=decl,caller=caller)


def compile_caller(root,arm):
    cwd=directory(root,arm)
    compiler=root/'A/node_modules/typescript'
    assert json.loads((compiler/'package.json').read_bytes())['version']=='4.5.2'
    assert (cwd/'caller.ts').read_bytes()==(V/'caller.ts').read_bytes()
    code,errs,_=run_node(cwd,[compiler/'lib/tsc.js','--pretty','false','--strict','--target','es6',
                        '--module','commonjs','--esModuleInterop','caller.ts'],root,True)
    assert not code and not errs,errs[:250]
    return sha((cwd/'caller.js').read_bytes())


def build(work,root):
    root.mkdir(parents=True,exist_ok=False)
    tree=restore(work,root)
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda arm:compile_one(root,tree,arm),MODES))
    write_csv(root/'build.csv',results)
    print('build done',flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    ap=argparse.ArgumentParser()
    ap.add_argument('work',type=Path)
    ap.add_argument('root',type=Path)
    a=ap.parse_args()
    build(a.work.resolve(),a.root.resolve())
