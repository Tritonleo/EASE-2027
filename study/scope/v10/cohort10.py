"""Old-anchor screen. No post-upgrade client code or diagnostics."""
from pathlib import Path
import sys
V10=Path(__file__).resolve().parent
sys.path.insert(0,str(V10.parent/'v9'))
from old9 import *
from history9 import rescue
from experiment9 import compile9,keyed,issue_count,match
from datetime import timedelta

def candidates():
    return [dict(r,id=f'P{n:03d}') for n,r in enumerate(
        (x for x in rows(ROOT/'frame.csv') if x['status']=='cap'),301)]

def checked(work,func,workers):
    done=parallel(work,func,workers)
    assert len(done)==len(work),(len(done),len(work))
    return done

def cohort(cache,out,tasks):
    work=candidates()
    assert len(work)==90
    if 'screen' in tasks:
        write(out/'selected.csv',work)
        table=checked(work,lambda r:fetch_old(cache,r,VERSIONS),6)
        write(out/'screen.csv',table)
        print(Counter(r['status'] for r in table))
    if 'baseline' in tasks:
        jobs=[x for x in rows(out/'screen.csv') if x['status']=='eligible']
        data=checked(jobs,lambda r:classify_old(cache,r),3)
        write(out/'baseline.csv',[a for a,_,_ in data])
        dump(out,'old-uses',[x for a,b,c in data for x in c],['id','path','order'])
        print(Counter(a['group'] for a,b,c in data))

if __name__=='__main__':
    cohort(Path(sys.argv[1]),V10,sys.argv[2:] or ['screen','baseline'])
