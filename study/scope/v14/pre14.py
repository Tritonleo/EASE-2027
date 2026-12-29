"""Evaluate old implementations with the locked upgrade compiler. Never read later source here."""
from variants14 import *

def evaluate_parent(cache,r,items):
    d=bare(cache,r['id'],'window');m=tree(d,r['parent'])
    files,missing=read_files(d,r,m)
    assert not missing
    packages,libs,ambient=recover(cache,r,d,m,files,items)
    outcomes=[];detail=[]
    for x in items:
        path=x['path'];index=int(x['order'])
        assert x['oid']==m[path]
        for env in ('local','restored'):
            if env=='local' or libs:
                state,data=comparison(cache,r['new_ts'],files if env=='local' else {**files,**libs},
                    path,index,x['signature'],() if env=='local' else ambient)
            meta=dict(id=r['id'],path=path,order=index,line=x['line'],ts=r['new_ts'],env=env)
            outcomes.append(dict(**meta,state=state,comparable=equivalent(data),
                diagnostic_if_removed=data[3]['codes'] if data else '',direct=x['direct'],category=x['category']))
            detail.extend(dict(**meta,**v) for v in data)
    return packages,outcomes,detail

def pre14(cache,out):
    sites=rows(out/'parent-casts.csv')
    work=[x for x in rows(out/'history.csv') if x['id'] in {a['id'] for a in sites}]
    def one(r):return evaluate_parent(cache,r,[x for x in sites if x['id']==r['id']])
    data=checked(work,lambda r:guarded(one,r),2)
    for i,n in enumerate(('packages','forecast','conditions')):
        dump(out,n,[v for job in data for v in job[i]],['id','arm'] if not i else ['id','path','order','line','env'])
    print('predictions',Counter(x['comparable'] for _,items,_ in data for x in items if x['env']=='restored'))

if __name__=='__main__':pre14(Path(sys.argv[1]),V14)
