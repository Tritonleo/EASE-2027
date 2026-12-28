"""Run each stage in a separate cache output directory. Never overwrite frozen data."""
from declarations10 import *
from history10 import history10
from observed10 import observed
from evaluate10 import evaluate10

def verify(out,*names):
    for n in names:
        a=rows(out/(n+'.csv'));b=rows(V10/(n+'.csv'))
        assert a==b,(n,len(a),len(b))
        print('verified',n,len(a),flush=True)

def rebuild(cache,stage):
    out=cache/'replication'
    assert out.resolve()!=V10.resolve()
    out.mkdir(parents=True,exist_ok=True)
    assert stage in ('all','before','after')
    if stage in ('all','before'):
        cohort(cache,out,['screen','baseline'])
        verify(out,'selected','screen','baseline','old-uses')
        history10(cache,out)
        verify(out,'history','merges','versions')
        identify(cache,out)
        verify(out,'identity')
        forecast(cache,out)
        verify(out,'counts','forecast')
        restored(cache,out)
        verify(out,'packages','restored')
    if stage in ('all','after'):
        observed(cache,out)
        verify(out,'windows','settings','edits')
        evaluate10(out)
        verify(out,'labels','projects','results')

if __name__=='__main__':rebuild(Path(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else 'all')
