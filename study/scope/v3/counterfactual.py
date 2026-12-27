"""Intervene only on a copy of the old output. Never fetch a new Ruff release."""
import ast
from collections import Counter
import json
from pathlib import Path
import sys
from origin import apply,gap
from distfiles import HERE,write_csv,digest

def perturb(official,n):
    state=gap(official)
    if not state or not state[0]: return official
    doc,start,space=state
    lines=official.splitlines(keepends=True)
    alt=''.join(lines[:start]+['\n']*n+lines[start+space:])
    assert ast.dump(ast.parse(alt))==ast.dump(ast.parse(official))
    return alt

def compute(root):
    data=json.loads((root/'origin.json').read_bytes())
    table=[]
    for name,case in data.items():
        if not name.startswith('R10-'): continue
        o,p,text=case['official'],case['project'],case['input']
        assert p==case['gap_only']
        enabled=name!='R10-off'
        for n in (0,1,2):
            u=perturb(o,n)
            assert o==p or o==u
            inherited=u if o==p else p
            candidates={k:apply(u,text,policy,enabled)
                        for k,policy in [('P','project'),('G','gap_only')]}
            def val(s): return gap(s)[2] if gap(s) else '-'
            for k,output in candidates.items():
                table.append(dict(case=name,artificial_gap=n,intervened=int(o!=u),
                       policy=k,old_default=val(o),old_custom=val(p),new_default=val(u),
                       new_custom=val(output),B3_goal=val(inherited),B3='pass' if output==inherited else 'reject',
                       fits_P=int(output==candidates['P']),fits_G=int(output==candidates['G']),
                       output_sha256=digest(output.encode())))
    return table

if __name__=='__main__':
    target=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    table=compute(HERE)
    write_csv(target/'counterfactual.csv',table)
    print(Counter((x['intervened'],x['policy'],x['B3']) for x in table))
