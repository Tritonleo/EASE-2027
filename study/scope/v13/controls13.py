"""Synthetic probes only. Include both directions and exact multiplicities."""
from paired13 import *

CASES={
    'none':('bare','void err;',0),
    'one':('bare','void err.message;',1),
    'twice':('bare','void err.message; void err.stack;',2),
    'changed_member':('bare','void err.name;',1),
    'guard':('bare','if (typeof err === "string") void err.length;',0),
    'expression_cast':('bare','void (err as any).message;',0),
    'annotated':('any','void err.message;',1),
    'shadow':('bare','const f=(err: any)=>err.message; void f;',0),
}
def fixture(body,kind='bare'):
    decl='err: any' if kind=='any' else 'err'
    return 'export function check(){const tag="🟢";try{throw tag;}catch('+decl+'){'+body+'}}'

def probe(cache,ts):
    base={'tsconfig.json':'{"compilerOptions":{"strict":true,"lib":["es5"]}}'}
    result=[]
    for name,(binding,body,n) in CASES.items():
        files={**base,'check.ts':fixture(body,binding)}
        detail=measure(cache,ts,files,[],'check.ts',0,binding)
        assert detail['status']=='ok' and detail['extra']==packed([2571]*n),(ts,name,detail)
        assert detail['relaxed']==''
        result.append(dict(ts=ts,example=name,binding=binding,**detail))
    return result

def controls(cache,out):
    versions=sorted({r['new_ts'] for r in histories(out).values()})
    def one(r):return probe(cache,r['id'])
    groups=checked([dict(id=v) for v in versions],lambda j:guarded(one,j),2)
    controls=[x for g in groups for x in g]
    write(out/'controls.csv',controls)
    transitions=[]
    for ts in versions:
        samples={x['example']:x for x in controls if x['ts']==ts}
        for a,b,want in [('none','one',1),('one','twice',1),('one','guard',0),('one','one',0),
                         ('one','changed_member',0),('none','annotated',1)]:
            change=classify(samples[a],samples[b])
            assert change['new']==want
            transitions.append(dict(ts=ts,before=a,after=b,**change))
    write(out/'control-transitions.csv',transitions)

if __name__=='__main__':controls(Path(sys.argv[1]),V13)
