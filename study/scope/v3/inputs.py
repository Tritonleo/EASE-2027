"""Black diagnostic. AST only. Do not import, compile to executable bytecode or run fixture code."""
import ast
import re
import warnings
from distfiles import HERE,rows,digest,black_tag,write_csv
from pathlib import Path
import sys
warnings.filterwarnings('ignore',category=SyntaxWarning)

def chains(tree):
    def method(node):
        return isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)
    parts={id(f.func.value) for f in ast.walk(tree) if method(f) and method(f.func.value)}
    found=[]
    for call in ast.walk(tree):
        if id(call) in parts or not method(call): continue
        head=call
        attrs=[head.func.attr]
        while method(head.func.value):
            head=head.func.value
            attrs.append(head.func.attr)
        if len(attrs)<2: continue
        root=head.func.value
        found.append((head.func.lineno,head.func.col_offset,tuple(reversed(attrs)),
                      int(head.func.end_lineno>root.end_lineno)))
    return [(names,b) for _,_,names,b in sorted(found)]

def issue_cases():
    for prefix,root in [('plain','records'),('long','report_configuration')]:
        for count in [3,4,6]:
            methods=''.join(f'    .setdefault("k{i}", {{}})\n' for i in range(count))
            yield f'{prefix}-{count}',f'result = (\n    {root}\n{methods})\n'

def old_files(src):
    return {k:v for k,v in src.items() if k.startswith('tests/data/cases/') and k.endswith('.py')}

def collect(cache):
    r,=rows(HERE/'black-start.csv')
    src=old_files(black_tag(cache,r))
    data={}
    inventory=[]
    pool=[]
    def insert(arm,path,line,text):
        key=digest(text.encode())
        first=key not in data
        tree=ast.parse(text)
        data[key]=text
        pool.append(dict(arm=arm,path=path,line=line,key=key,unique=int(first),
                         length=len(text),eligible=int(bool(chains(tree)))))
    for key,text in issue_cases(): insert('request',key,1,text)
    for path,raw in sorted(src.items()):
        text=raw.decode('utf8').replace('\r\n','\n')
        text=re.split(r'(?m)^# output\s*$',text)[0]
        flags=re.findall(r'--[\w-]+',text.splitlines()[0]) if text.startswith('# flags:') else []
        row=dict(path=path,result='included',nodes=0,skipped=0)
        inventory.append(row)
        if any(flag!='--minimum-version' for flag in flags):
            row['result']='other_flags'
            continue
        try: tree=ast.parse(text)
        except (SyntaxError,ValueError):
            row['result']='parser'
            continue
        lines=text.splitlines()
        for node in tree.body:
            first=min(x.lineno for x in [node,*getattr(node,'decorator_list',[])])
            body='\n'.join(lines[first-1:node.end_lineno])+'\n'
            try: ast.parse(body)
            except (SyntaxError,ValueError):
                row['skipped']+=1
                continue
            insert('old',path,first,body)
            row['nodes']+=1
    return data,pool,inventory

def stratify(pool,changed=(),seed='v3B'):
    by_file={}
    rank=lambda t:digest((seed+'|'+t).encode())
    for r in pool: by_file.setdefault(r['path'],[]).append(r['key'])
    for keys in by_file.values(): keys.sort(key=rank)
    order=[]
    for priority in (True,False):
        paths=sorted([f for f in by_file if (f in changed)==priority],key=rank)
        while any(by_file[f] for f in paths):
            for f in paths:
                if by_file[f]: order.append(by_file[f].pop(0))
    return order

def fixed(pool):
    issue=[r['key'] for r in pool if r['arm']=='request' and int(r['unique'])]
    old=[r for r in pool if r['arm']=='old' and int(r['unique'])]
    eligible=[r for r in old if int(r['eligible'])]
    return issue,old,eligible

if __name__=='__main__':
    cache=Path(sys.argv[1])
    out=Path(sys.argv[2]) if len(sys.argv)>2 else HERE
    data,pool,inventory=collect(cache)
    write_csv(out/'pool.csv',pool)
    write_csv(out/'inventory.csv',inventory)
    issue,old,eligible=fixed(pool)
    print('request, all old, target old, files',len(issue),len(old),len(eligible),
          len({r['path'] for r in eligible}))
    print('size',len(data))
