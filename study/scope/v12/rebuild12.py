"""Replay in a sibling directory. Check every row including ordering and headers."""
from cohort12 import *
from predict11 import forecast11
from node11 import node11
from observed10 import observed
from context12 import context12
from controls12 import controls12
from evaluate12 import evaluate12
from alternatives12 import alternatives12

def compare(out,name):
    a=(out/(name+'.csv')).read_text(encoding='utf-8-sig')
    b=(V12/(name+'.csv')).read_text(encoding='utf-8-sig')
    assert a==b,name
    print('verified',name,len(rows(out/(name+'.csv'))),flush=True)

def rebuild(cache,stages):
    out=cache/'replication'
    assert out.resolve()!=V12.resolve()
    out.mkdir(parents=True,exist_ok=True)
    groups={
       'old':[(screen12,['selected','screen']),(baseline11,['baseline','old-uses'])],
       'history':[(history12,['history','versions','merges']),(identity12,['identity'])],
       'predict':[(forecast11,['counts','forecast','details','calls','packages']),
                  (node11,['node-roots','node-sites'])],
       'context':[(context12,['entries','scripts','configs','inclusion','context','returns'])],
       'controls':[(controls12,['controls'])],
       'observe':[(observed,['windows','settings','edits'])],
       'score':[(evaluate12,['labels','signatures','projects','results','leave-one-out','actions','subgroups','cross-project','robustness'])],
       'replay':[(alternatives12,['replay-groups','replay-sites','replay-js'])]}
    for stage in stages or groups:
        for fn,names in groups[stage]:
            fn(cache,out)
            for name in names:compare(out,name)

if __name__=='__main__':rebuild(Path(sys.argv[1]),sys.argv[2:])
