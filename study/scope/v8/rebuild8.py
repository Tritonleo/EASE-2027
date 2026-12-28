"""Recreate derived CSVs in cache from the committed frame and fixed commit pointers."""
from verifyuse8 import *
from extra8 import extension
from freeze8 import freeze
from context8 import context
from controls8 import confirm
from watch8 import study

def check(out,names,prefix=''):
    for n in names:
        f=prefix+n+'.csv'
        a,b=rows(out/f),rows(HERE/f)
        assert a==b,(f,'data drift',len(a),len(b))
        print('verified',f,len(a),flush=True)

def rebuild(cache,mode):
    assert mode in ('all','outcomes','scores','checks','context','frame','controls','later')
    out=cache/'rebuild'
    out.mkdir(exist_ok=True,parents=True)
    assert out.resolve()!=HERE.resolve()
    extension(out)
    check(out,['extra-selected'])
    for prefix in ('','extra-'):
        if mode in ('all','frame'):
            collect(cache,out,prefix+'selected',prefix)
            check(out,['screen'],prefix)
            baseline(cache,out,prefix,cap=12 if prefix else 16)
            check(out,['baseline','inventory','bindings'],prefix)
            run(cache,out,prefix)
            check(out,['history','versions'],prefix)
        if mode in ('all','outcomes'):
            run_discovery(cache,out,prefix)
            check(out,['coverage','candidates'],prefix)
            admissions(cache,out,prefix)
            check(out,['admit'],prefix)
            freeze(out,prefix)
            check(out,['frozen'],prefix)
        if mode in ('all','outcomes','scores'):
            replay(cache,out,prefix)
            check(out,['results','positions','runs'],prefix)
    if mode in ('all','checks'):
        audit(cache,out)
        check(out,['actual','uses','assertion'])
    if mode in ('all','checks','context'):
        context(cache,out)
        check(out,['context','fingerprints'])
    if mode in ('all','checks','controls'):
        confirm(cache,out)
        check(out,['controls'])
    if mode in ('all','checks','later'):
        study(cache,out)
        check(out,['later'])

if __name__=='__main__':
    rebuild(Path(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else 'all')
