"""Rebuild immutable data from frozen anchors. Never rewrite tracked outputs."""
from validate7 import *
from snap7 import pair, describe
from history7 import run as historical
from replay7 import replay
from mechanism7 import mechanism
from expanded7 import expand

def compare(out,names):
    for n in names:
        name=n+'.csv'
        assert rows(out/name)==rows(HERE/name),f'drift: {name}'
        print('verified',name,flush=True)

def verify(cache,out):
    assert HERE.resolve()!=out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    work=jobs()
    pairs=parallel(work,lambda r:pair(cache,r),3)
    assert len(work)==len(pairs)
    write(out/'pairs.csv',pairs)
    compare(out,['pairs'])
    describe(cache,out)
    compare(out,['versions','configs','files'])
    historical(cache,out)
    compare(out,['events','windows','locks'])
    replay(cache,out)
    compare(out,['controls','diagnostics','summary'])
    run(cache,out)
    compare(out,['local','catches','units'])
    supplements(cache,out)

def supplements(cache,out):
    mechanism(cache,out)
    compare(out,['scope','ablation'])
    expand(cache,out)
    compare(out,['expanded','expanded-sites'])

if __name__=='__main__':
    cache=Path(sys.argv[1])
    verify(cache,cache/'verify')
