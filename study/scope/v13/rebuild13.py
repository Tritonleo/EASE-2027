"""Replay frozen traces into a separate directory and compare all derived CSV files."""
from paired13 import *
from controls13 import controls
from locks13 import locks
from score13 import score13
from sensitivity13 import sensitivity
from case13 import case13
from counts13 import compare13

def verify(out,names):
    for name in names:
        f=name+'.csv'
        assert (V13/f).read_text(encoding='utf8')==(out/f).read_text(encoding='utf8'),f
        print('verified',name,len(rows(out/f)),flush=True)

def rebuild(cache,stages):
    out=cache/'replication'
    assert out.resolve()!=V13.resolve()
    out.mkdir(parents=True,exist_ok=True)
    groups={'trace':(gather,['anchors','windows','starts','visits','events']),
            'controls':(controls,['controls','control-transitions']),
            'compare':(paired,['packages','measurements','pairs']),
            'score':(score13,['sites','results','projects']),
            'locks':(locks,['locks']),
            'sensitivity':(sensitivity,['sensitivity-checks','sensitivity']),
            'case':(case13,['case-lock','case']),
            'counts':(compare13,['count-rule'])}
    for stage in stages or groups:
        fn,names=groups[stage]
        fn(cache,out)
        verify(out,names)

if __name__=='__main__':rebuild(Path(sys.argv[1]),sys.argv[2:])
