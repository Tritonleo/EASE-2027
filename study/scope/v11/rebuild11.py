"""Recreate derived tables, starting from the archived sample and pinned graph tips."""
from controls11 import *
from observed10 import observed
from evaluate11 import evaluate
from ambient11 import ambient11
from later11 import later11
from node11 import node11
from return11 import output_types

def verify(out,*names):
    for name in names:
        f=name+'.csv'
        a=rows(out/f);b=rows(V11/f)
        assert a==b,(f,len(a),len(b))
        print('verified',name,len(a),flush=True)

def rebuild(cache,stage):
    out=cache/'replication'
    assert out.resolve()!=V11.resolve()
    out.mkdir(parents=True,exist_ok=True)
    groups={
        'old':[(screen,['screen']),(baseline11,['baseline','old-uses'])],
        'history':[(trace11,['history','versions','merges']),(identity,['identity'])],
        'predict':[(forecast11,['counts','forecast','details','calls','packages'])],
        'control':[(controls,['controls']),(development,['development'])],
        'observe':[(observed,['windows','settings','edits'])],
        'ambient':[(ambient11,['ambient-packages','ambient'])],
        'node':[(node11,['node-roots','node-sites'])],
        'returns':[(output_types,['return-types'])],
        'score':[(evaluate,['labels','signatures','projects','results','leave-one-out','actions'])],
        'later':[(later11,['long-windows','long-edits','long-settings','cross-version'])]}
    assert stage=='all' or stage in groups
    for group,tasks in groups.items():
        if stage!='all' and stage!=group:continue
        for fn,files in tasks:
            fn(cache,out)
            verify(out,*files)

if __name__=='__main__':rebuild(Path(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else 'all')
