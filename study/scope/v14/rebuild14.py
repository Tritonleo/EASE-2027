"""Replay the frozen frame with no search. Never write over the reference tables."""
from history14 import *
from controls14 import controls14
from pre14 import pre14
from follow14 import follow14
from late14 import sample,trace_late,parent_late
from sensitivity14 import sensitivity14
from audit14 import audit14
from replay14 import replay14
from mechanism14 import mechanism14
from cli14 import cli14

def verify(out,names,reference=V14):
    for name in names:
        f=name+'.csv'
        assert (reference/f).read_text(encoding='utf8')==(out/f).read_text(encoding='utf8'),f
        print('verified',name,len(rows(out/f)),flush=True)

def frame(cache,out):
    data=rows(V14/'frame.csv')
    assert len(data)==sum(int(q['returned']) for q in rows(V14/'queries.csv'))
    for r in data:
        assert r['rank']==digest(('V14|'+r['repository_id']).encode())
        del r['id'],r['status']
    results=list(selection(data))
    write(out/'frame.csv',results)
    write(out/'initial.csv',[x for x in results if x['status']=='initial'])

def rebuild(cache,stages):
    out=cache/'replication'
    assert out.resolve()!=V14.resolve()
    out.mkdir(parents=True,exist_ok=True)
    groups={'frame':(frame,['frame','initial']),
            'controls':(controls14,['lexical','controls']),
            'initial':(initial,['initial-screen','initial-baseline','initial-casts']),
            'reserve':(reserve,['reserve','reserve-screen','reserve-baseline','reserve-casts','screen','baseline','casts']),
            'history':(history14,['history','versions','merges']),
            'parent':(parent14,['identity','parent-casts','mapping']),
            'pre':(pre14,['packages','forecast','conditions']),
            'sensitivity':(sensitivity14,['root-packages','root-conditions']),
            'follow':(follow14,['windows','edits','settings']),
            'audit':(audit14,['visits','locks']),
            'replay':(replay14,['replay','replay-conditions']),
            'mechanism':(mechanism14,['mechanism']),
            'cli':(cli14,['cli'])}
    extra={'late-sample':(sample,['baseline']),'late-history':(trace_late,groups['history'][1]),
           'late-parent':(parent_late,groups['parent'][1]),'late-pre':groups['pre'],'late-follow':groups['follow']}
    for stage in stages or [*groups,*extra]:
        if stage in extra:
            fn,names=extra[stage]
            (out/'late').mkdir(exist_ok=True)
            fn(cache,out/'late')
            verify(out/'late',names,V14/'late')
        else:
            fn,names=groups[stage]
            fn(cache,out)
            verify(out,names)

if __name__=='__main__':rebuild(Path(sys.argv[1]),sys.argv[2:])
