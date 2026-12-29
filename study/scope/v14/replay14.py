"""Replay only the reviewed single-use edit, never assign its cast to a newly added read."""
from variants14 import *
from paired13 import difference
from declarations10 import types

def replay14(cache,out):
    e,=rows(out/'edits.csv')
    assert e['id']=='P1012' and e['step']=='51' and e['method']=='weak'
    r,=[x for x in rows(out/'history.csv') if x['id']==e['id']]
    d=bare(cache,r['id'],'window')
    locks={p['sha']:p['version'] for p in rows(out/'locks.csv') if p['id']==r['id']}
    libs={}
    for p in rows(out/'packages.csv'):
        if p['id']==r['id'] and p['state']=='restored':
            libs.update(types(cache,p['package'],p['version'],p['integrity']))
    assert 'node_modules/@types/node/package.json' in libs
    tasks=[];inputs={}
    for phase,sha,prefix in [('before',e['previous'],'old'),('after',e['sha'],'new')]:
        m=tree(d,sha)
        files,omitted=read_files(d,r,m)
        assert not omitted
        path=e[prefix+'_path'];line=int(e[prefix+'_line'])
        assert m[path]==e[prefix+'_oid']
        inputs[phase]=files
        for compiler,ts in [('upgrade',r['new_ts']),('locked',locks[sha])]:
            for env in ('restored','local','isolated'):
                tasks.append(dict(id=f'{phase}-{compiler}-{env}',phase=phase,sha=sha,path=path,line=line,
                                  compiler=compiler,ts=ts,env=env))
    def one(t):
        files=inputs[t['phase']]
        env=t['env'];path=t['path']
        if env=='restored':files={**files,**libs}
        if env=='isolated':
            files={path:files[path],'tsconfig.json':json.dumps({'compilerOptions':{
                'strict':True,'target':'es2019','module':'commonjs'}})}
        state,data=comparison(cache,t['ts'],files,path,0,None,['node'] if env=='restored' else [],review_line=t['line'])
        a,b,c,f=[x['codes'] for x in data] if data else ['']*4
        summary=dict(**t,state=state,A=a,B=b,C=c,D=f,comparable=equivalent(data),
                     more_A=difference(a,c),more_C=difference(c,a),count_delta=(a.count('|')+bool(a))-(c.count('|')+bool(c)) if data else '')
        return summary,[dict(id=t['id'],**x) for x in data]
    results=checked(tasks,lambda r:guarded(one,r),3)
    write(out/'replay.csv',[x for x,b in results])
    write(out/'replay-conditions.csv',[y for x,b in results for y in b])

if __name__=='__main__':replay14(Path(sys.argv[1]),V14)
