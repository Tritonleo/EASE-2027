from trail8 import *
from old8 import collect
from base8 import baseline

def extension(out):
    frame=rows(HERE/'frame.csv')
    count=Counter(r['sha'] for r in frame)
    pool=[r for r in frame if r['state']=='cap' and count[r['sha']]==1]
    selected=[dict(r,state='extension',id=f'P{n:03d}') for n,r in enumerate(pool[:40],65)]
    write(out/'extra-selected.csv',selected)

if __name__=='__main__':
    cache=Path(sys.argv[1]);out=Path(sys.argv[3]) if len(sys.argv)>3 else HERE
    mode=sys.argv[2]
    if mode=='assign':extension(out)
    if mode=='screen':collect(cache,out,'extra-selected','extra-')
    if mode=='base':baseline(cache,out,'extra-',cap=12)
    if mode=='history':run(cache,out,'extra-')
