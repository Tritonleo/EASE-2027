"""Post-hoc 2x2 replay on the *same* upgrade tree, holding all other edits fixed."""
from misses10 import *

def restore_casts(new,old,path):
    transforms={
        'yup/src/yup.ts':[
            ("import Yup from 'yup';","import Yup, { ValidationError } from 'yup';"),
            ('\n            e,\n','\n            e as ValidationError,\n')],
        'zod/src/zod.ts':[
            ("import { z } from 'zod';","import { z, ZodError } from 'zod';"),
            ('error.isEmpty','(error as ZodError).isEmpty'),
            ('error.errors','(error as ZodError).errors')]
    }
    for a,b in transforms[path]:
        assert new.count(a)==1 and b in old,(path,a)
        new=new.replace(a,b)
    return new

def casts(cache,out):
    r=next(r for r in projects(out) if r['id']=='P348')
    d=bare(cache,'P348','window')
    files=[]
    for stage in ('parent','upgrade'):
        source,omit=read_files(d,r,tree(d,r[stage]))
        assert not omit
        files.append(source)
    parent,upgrade=files
    cases={'yup/src/yup.ts':62,'zod/src/zod.ts':70}
    def run(job):
        lock,has_any,has_casts=job
        inputs=upgrade.copy()
        for x in rows(out/'probe-packages.csv'):
            if x['id']=='P348' and x['stage']==lock:
                inputs.update(types(cache,x['package'],x['version'],x['integrity']))
        inputs['dist/index.d.ts']="export * from '../src/index';\n"
        for n,line in cases.items():
            if has_casts:inputs[n]=restore_casts(inputs[n],parent[n],n)
            if not has_any:inputs=unannotate(inputs,n,line)
        obj=compile9(cache,r['new_ts'],inputs,'D',focus=list(cases),mode='forecast')
        result=[]
        for n,line in cases.items():
            unit=obj['files'][n]
            clause,=[x for x in unit['items'] if x['line']==line]
            assert not unit['syntax'] and not unit['unresolved']
            assert clause['kind']==('any' if has_any else 'bare')
            result.append(dict(id='P348',sha=r['upgrade'],ts=r['new_ts'],path=n,line=line,
                lock=lock,annotation=has_any,casts=has_casts,codes='|'.join(map(str,clause['codes'])),
                unresolved=unit['unresolved'],in_file=unit['all']))
        return result
    with ThreadPoolExecutor(max_workers=2) as pool:
        data=list(pool.map(run,[(lock,a,b) for lock in ('parent','upgrade') for a in (0,1) for b in (0,1)]))
    write(out/'casts.csv',[x for cases0 in data for x in cases0])

if __name__=='__main__':casts(Path(sys.argv[1]),V10)
