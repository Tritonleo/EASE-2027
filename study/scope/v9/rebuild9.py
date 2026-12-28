"""Reproduce V9 in a separate cache subtree. Never rewrite tracked study tables."""
from checks9 import *
from lock9 import record
from old9 import old,screen
from history9 import history
from freeze9 import decide,identify
from local9 import check_later,dependency,repair
from factorial9 import subsets
from emit9 import compare
from selective9 import selective

def verify(out,files,p=''):
    for name in files:
        f=p+name+'.csv'
        a,b=rows(out/f),rows(ROOT/f)
        assert a==b,(f,len(a),len(b))
        print('verified',f,len(a),flush=True)

def run_checks(cache,mode):
    assert mode in ('frame','selection','scores','main','recovered','controls','delayed','subsets','emit','selective','all')
    out=cache/'replication'
    out.mkdir(exist_ok=True,parents=True)
    assert out.resolve()!=ROOT.resolve()
    if mode in ('all','frame'):
        screen(cache,out)
        verify(out,['screen'])
        old(cache,out)
        verify(out,['baseline','inventory','old-uses'])
    for p in ('','recovered-'):
        if mode in ('all','frame'):
            history(cache,out,bool(p))
            verify(out,['history','versions'],p)
            if p:verify(out,['merges'])
        if mode in ('all','selection'):
            prepare(cache,p)
            detect_all(cache,out,p)
            verify(out,['events','coverage'],p)
            record(cache,out,p)
            verify(out,['locks'],p)
            check_positions(cache,out,p)
            verify(out,['admission'],p)
    if mode in ('all','selection'):
        decide(out)
        identify(cache,out)
        verify(out,['fingerprints','frozen','recovered-frozen'])
    for p in ('','recovered-'):
        if mode in ('all','scores',('recovered' if p else 'main')):
            analyze(cache,out,p)
            verify(out,['results','arms','outcomes','old-comparison'],p)
    if mode in ('all','controls','scores'):
        check(cache,out,'all')
        verify(out,['controls','arguments'])
    if mode in ('all','delayed'):
        check_later(cache,out)
        verify(out,['later','entries'])
        dependency(cache,out)
        repair(cache,out)
        verify(out,['dependency','annotations','repair'])
    if mode in ('all','subsets'):
        subsets(cache,out)
        verify(out,['subsets'])
    if mode in ('all','emit'):
        compare(cache,out)
        verify(out,['emit','javascript'])
    if mode in ('all','selective'):
        selective(cache,out)
        verify(out,['selective','selective-arms','omissions'])

if __name__=='__main__':run_checks(Path(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else 'all')
