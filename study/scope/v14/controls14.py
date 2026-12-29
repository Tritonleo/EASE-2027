"""Synthetic controls for lexical capture and the four arms. Not client outcomes."""
from variants14 import *
CASES={
    'plain':('void err.message;',[]),
    'nested':('const f = (err: any) => (err as Error).message;',[]),
    'indirect':('const e=err; void (e as Error).message;',[]),
    'compound':('void ((err || {}) as Error).message;',[]),
    'parentheses':('void (((err)) as Error).message;',['specific']),
    'angle':('void (<Error>err).message;',['specific']),
    'any':('void (err as any).message;',['any']),
    'unknown':('void (err as unknown);',['unknown']),
    'adjacent':('return(err as Error).message;',['specific']),
    'multiple':('void (err as Error).message; void (<any>(err)).stack;',['specific','any']),
    'second_read':('void (err as Error).message; void err.stack;',['specific']),
    'unrelated':('function f(){return (err as Error).message;}',['specific']),
    'comment':('void err; /* err as Error */',[]),
}
def inputs():
    doc={'tsconfig.json':'{"compilerOptions":{"strict":true,"target":"es2017","lib":["es2017"]}}'}
    for name,(body,_) in CASES.items():
        doc[name+'.ts']='export function f(){try { throw "🟢"; } catch(err) { '+body+' } }'
    return doc

def lexical(cache,ts):
    obj=node(cache,ts,inputs(),mode='assert14')
    assert obj['status']=='ok' and not metrics(obj)['syntax']
    result=[]
    for name,(_,expected) in CASES.items():
        x,=obj['files'][name+'.ts']['items']
        actual=[a['category'] for a in x['assertions']]
        assert actual==expected,(name,actual,expected)
        result.append(dict(ts=ts,example=name,refs=len(x['refs']),casts=len(actual),category='|'.join(actual)))
    return result

def test_arm(cache,name,ts='4.4.3'):
    state,data=comparison(cache,ts,inputs(),name+'.ts',0,None)
    assert state=='ok'
    assert equivalent(data)==int(name!='second_read'),(name,[(x['codes'],x['same_js']) for x in data])
    assert bool(data[3]['codes'])==(name!='unknown')
    assert all(x['same_js'] and x['same_outside'] for x in data)
    return [dict(ts=ts,example=name,comparable=equivalent(data),**x) for x in data]

def controls14(cache,out):
    v=[dict(id=t) for t in VERSIONS+('4.4.3',)]
    t=checked(v,lambda r:guarded(lambda x:lexical(cache,x['id']),r),3)
    write(out/'lexical.csv',[x for g in t for x in g])
    j=[dict(id=n) for n in ('multiple','unknown','second_read','parentheses','angle','any','adjacent')]
    c=checked(j,lambda r:guarded(lambda x:test_arm(cache,x['id']),r),2)
    write(out/'controls.csv',[x for g in c for x in g])

if __name__=='__main__':controls14(Path(sys.argv[1]),V14)
