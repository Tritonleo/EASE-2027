"""Explanatory crossover of two real files and two project contexts. Count as one historical edit."""
from variants14 import *
from declarations10 import types

def measure(cache,ts,files,path,src,point,env):
    def inspect(text):
        state,u,v=compile14(cache,ts,{**files,path:text},path,0,['node'],declaration=True,flow=True)
        assert state=='ok' and len(v['refs'])==1 and v['name']=='e'
        assert len(v['flow']['returns'])==1 and len(v['flow']['assigns'])==int(point=='after')
        return u,v
    unit,a=inspect(src)
    assert a['kind']=='bare' and len(a['assertions'])==1 and a['assertions'][0]['type']=='Error'
    data=[]
    for arm in ARMS+('E' if point=='after' else ''):
        text=transform(src,a,'C' if arm=='E' else arm)
        if arm=='E':
            assert text.count('return [err, null]')==1
            text=text.replace('return [err, null]','return [err as Error, null]')
        u,v=inspect(text) if arm!='A' else (unit,a)
        assert v['type']==('unknown' if arm in 'AD' else 'any')
        assert len(v['assertions'])==int(arm in 'AB')
        data.append(dict(context=env,target=point,ts=ts,arm=arm,binding=v['type'],
            rhs='|'.join(v['flow']['assigns']),returned=v['flow']['returns'][0],codes=packed(v['codes']),
            at=encode(v['reports']),messages=' | '.join(v['flowMessages']),unresolved=u['unresolved'],
            other=u['outside'],other_hash=u['otherHash'],js=u['js'],declaration=u['declaration'],
            same_js=int(u['js']==unit['js']),same_outside=int(u['otherHash']==unit['otherHash']),
            same_dts=int(u['declaration']==unit['declaration'])))
    return data

def mechanism14(cache,out):
    e,=rows(out/'edits.csv')
    r,=[x for x in rows(out/'history.csv') if x['id']==e['id']]
    ts,=[x['version'] for x in rows(out/'locks.csv') if x['sha']==e['sha']]
    assert ts=='4.6.3'
    d=bare(cache,r['id'],'window')
    p,=[x for x in rows(out/'packages.csv') if x['id']==r['id'] and x['state']=='restored']
    assert p['package']=='@types/node'
    extras=types(cache,p['package'],p['version'],p['integrity'])
    versions={}
    path=e['path']
    for point,key in [('before','previous'),('after','sha')]:
        files,omitted=read_files(d,r,tree(d,e[key]))
        assert not omitted
        versions[point]={**files,**extras}
    jobs=[dict(id=env+'-'+point,env=env,point=point) for env in versions for point in versions]
    def one(x):
        env=x['env'];point=x['point']
        return measure(cache,ts,versions[env],path,versions[point][path],point,env)
    groups=checked(jobs,lambda x:guarded(one,x),2)
    write(out/'mechanism.csv',[z for g in groups for z in g])

if __name__=='__main__':mechanism14(Path(sys.argv[1]),V14)
