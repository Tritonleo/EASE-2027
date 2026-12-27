"""Ruff: run only the frozen release. All input snippets are authored here and never executed."""
import ast
import json
import os
import sys
import tempfile
import subprocess
from pathlib import Path
from distfiles import HERE,rows,write_csv,package,digest

def invoke(exe,tmp,src,lint=False):
    args=(['check','--select','T201','--output-format','json'] if lint else ['format'])
    env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP')}
    env.update(HOME=tmp,USERPROFILE=tmp,APPDATA=tmp,LOCALAPPDATA=tmp,NO_COLOR='1',RAYON_NUM_THREADS='1')
    proc=subprocess.run([str(exe),*args,'--isolated','--no-cache','-'],cwd=tmp,env=env,
                        input=src.encode(),capture_output=True,timeout=20)
    if proc.returncode not in ([0,1] if lint else [0]): raise RuntimeError(proc.stderr[-280:])
    return proc.stdout.decode().replace('\r\n','\n')

def gap(code):
    c=ast.parse(code).body[0]
    if not isinstance(c,ast.ClassDef): return None
    method=c.body[-1]
    assert isinstance(method,ast.FunctionDef)
    doc=ast.get_docstring(c) is not None
    first=c.body[0].end_lineno if doc else c.lineno
    return doc,first,method.lineno-first-1

def apply(raw,text,policy,enabled):
    info=gap(raw)
    if not enabled or not info: return raw
    doc,first,space=info
    if policy=='gap_only' and doc: return raw
    if policy=='preserve' and (doc or not gap(text)[2]): return raw
    lines=raw.splitlines(keepends=True)
    assert all(not x.strip() for x in lines[first:first+space])
    result=''.join(lines[:first]+['\n']+lines[first+space:])
    assert ast.dump(ast.parse(raw))==ast.dump(ast.parse(result))
    return result

def format_cases():
    for idx,(name,method) in enumerate([('Item','cost'),('Entry(object)','price')]):
        for doc in [0,1]:
            for count in [0,1,2]:
                src=f'class {name}:\n'+('    """Unit."""\n' if doc else '')+'\n'*count
                src+=f'    def {method}(self):\n        return 4\n'
                yield f'{idx}-doc{doc}-gap{count}',src,True
    yield 'off','class Counter:\n    def inc(self):\n        return 1\n',False
    yield 'outside','def unrelated( x ):\n    return x\n',True

def lint_cases():
    top='print("info")\n'
    main='if __name__ == "__main__":\n    print("ok")\n'
    return dict(top=top,main=main,together=top+main,other='if ready:\n    print("other")\n',off=top+main)

def exempt_lines(code):
    guard=ast.dump(ast.parse('__name__ == "__main__"',mode='eval').body)
    return {child.lineno for node in ast.parse(code).body
            if isinstance(node,ast.If) and ast.dump(node.test)==guard for child in node.body
            if isinstance(child,ast.Expr) and isinstance(child.value,ast.Call)}

def run(cache):
    r,=rows(HERE/'ruff.csv')
    assert r['version']=='0.5.0' and r['before']=='2024-07-01'
    exe,=package(cache,r).rglob('ruff.exe')
    assert subprocess.check_output([str(exe),'--version']).decode().strip()=='ruff '+r['version']
    data,table={},[]
    with tempfile.TemporaryDirectory() as tmp:
        for name,text,on in format_cases():
            raw=invoke(exe,tmp,text)
            outputs={pol:apply(raw,text,pol,on) for pol in ['project','gap_only','preserve']}
            undo=invoke(exe,tmp,text)
            data['R10-'+name]=dict(input=text,official=raw,**outputs,withdrawn=undo)
            def field(v): return gap(v)[2] if gap(v) else '-'
            table.append(dict(task='R10',case=name,up=field(raw),P=field(outputs['project']),
                G=field(outputs['gap_only']),H=field(outputs['preserve']),
                P_G_equal=int(outputs['project']==outputs['gap_only']),
                P_H_equal=int(outputs['project']==outputs['preserve']),undo=int(raw==undo)))
        for name,text in lint_cases().items():
            raw=json.loads(invoke(exe,tmp,text,True))
            lines=[d['location']['row'] for d in raw if d['code']=='T201']
            assert len(raw)==len(lines)
            skip=exempt_lines(text)
            scoped=lines if name=='off' else [i for i in lines if i not in skip]
            global_off=lines if name=='off' else []
            undo=json.loads(invoke(exe,tmp,text,True))
            data['R38-'+name]=dict(input=text,official=raw,scoped=scoped,global_off=global_off,withdrawn=undo)
            table.append(dict(task='R38',case=name,up=lines,P=scoped,G=global_off,H='',
                P_G_equal=int(scoped==global_off),P_H_equal='',undo=int(raw==undo)))
    return data,table

def main(cache,out):
    a,table=run(cache)
    b,again=run(cache)
    assert a==b and table==again
    (out/'origin.json').write_bytes((json.dumps(a,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
    write_csv(out/'origin.csv',table)
    print('replayed twice',len(table))

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
