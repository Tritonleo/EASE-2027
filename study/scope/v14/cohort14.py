"""Screen old roots only. Stop using the number of qualifying repositories, never outcomes."""
from frame14 import *
from cohort11 import screen_one

def candidates(obj):
    return [x for x in flatten(obj) if x['kind']=='bare' and x['assertions']]

def point(x):
    a=x['assertions']
    return dict(path=x['path'],order=x['order'],line=x['line'],signature=x['signature'],
        raw_block=x['rawBlock'],reads=sum(r['kind']!='write' for r in x['refs']),direct=len(a),
        at='|'.join(str(t['at']) for t in a),category='|'.join(t['category'] for t in a),
        syntax_form='|'.join(t['syntax'] for t in a),
        type_digest='|'.join(digest(t['type'].encode()) for t in a))

def scan(cache,r):
    d=bare(cache,r['id'])
    m=tree(d,r['sha'])
    try:files,omitted=read_files(d,r,m)
    except (OSError,subprocess.TimeoutExpired):
        return dict(id=r['id'],repo=r['repo'],sha=r['sha'],version=r['version'],state='unavailable',
                    omitted='',config='',syntax='',compiled='',bare='',sites='',fingerprint=fp(m)),[]
    obj=node(cache,r['version'],files,mode='assert14')
    stats=metrics(obj)
    state=('config' if obj['status']!='ok' or not obj['strict'] or obj['local']!='unset' or stats['config_errors']
           else 'omitted' if omitted else 'syntax' if stats['syntax'] else 'empty' if not stats['compiled']
           else 'candidate' if candidates(obj) else 'no_cast')
    data=[dict(id=r['id'],oid=m[x['path']],**point(x)) for x in candidates(obj)] if state=='candidate' else []
    return dict(id=r['id'],repo=r['repo'],sha=r['sha'],version=r['version'],state=state,
                omitted=len(omitted),config=stats['config_errors'],syntax=stats['syntax'],compiled=stats['compiled'],
                bare=stats['bare'],sites=len(data),fingerprint=fp(m)),data

def phase(cache,out,work,prefix):
    assert len({x['id'] for x in work})==len(work)
    tab=checked(work,lambda x:screen_one(cache,x),8)
    dump(out,prefix+'screen',tab,['id','status'])
    print('screen',prefix,Counter(x['status'] for x in tab),flush=True)
    jobs=[r for r in tab if r['status']=='eligible']
    checks=checked(jobs,lambda r:guarded(lambda x:scan(cache,x),r),4)
    roots=[x for x,sites in checks]
    found=[s for x,sites in checks for s in sites]
    dump(out,prefix+'baseline',roots,['id','state'])
    dump(out,prefix+'casts',found,['id','path','line'])
    print('roots',prefix,Counter(x['state'] for x in roots),len(found),flush=True)
    return roots

def initial(cache,out):
    work=rows(V14/'initial.csv')
    phase(cache,out,work,'initial-')

def reserve(cache,out):
    roots=rows(out/'initial-baseline.csv')
    expand=sum(x['state']=='candidate' for x in roots)<4
    work=[x for x in rows(V14/'frame.csv') if expand and x['status']=='reserve']
    dump(out,'reserve',work,['id','status'])
    phase(cache,out,work,'reserve-')
    for name in ('screen','baseline','casts'):
        data=[x for p in ('initial','reserve') for x in rows(out/(p+'-'+name+'.csv'))]
        dump(out,name,data,['id','status'])
    print('total',len(rows(out/'screen.csv')),len(rows(out/'casts.csv')))

if __name__=='__main__':
    for stage in sys.argv[2:] or ['initial','reserve']:
        {'initial':initial,'reserve':reserve}[stage](Path(sys.argv[1]),V14)
