"""Eligibility and typing of old roots only. The program used for later outcomes is not queried."""
from pool9 import *
VERSIONS=('4.3.2','4.3.3','4.3.4','4.3.5')

def screen(cache,out):
    work=rows(ROOT/'selected.csv')
    table=parallel(work,lambda r:fetch_old(cache,r,VERSIONS),5)
    if table:write(out/'screen.csv',table)
    print(Counter(r['status'] for r in table))
    assert len(table)==len(work)

def classify_old(cache,r):
    d=bare(cache,r['id'])
    m=tree(d,r['sha'])
    files,omitted=read_files(d,r,m)
    res=node(cache,r['version'],files,mode='references')
    stats=metrics(res)
    items=[x for x in flatten(res) if x['kind']=='bare']
    reads=sum(x['uses']>0 for x in items)
    if res['status']!='ok' or not res['strict'] or res['local']!='unset':group='config'
    elif stats['config_errors']:group='config_errors'
    elif any(source8(n) for n in omitted):group='incomplete'
    elif stats['syntax']:group='syntax'
    elif not stats['compiled']:group='empty'
    elif reads:group='read'
    elif stats['bare']:group='unused'
    else:group='none'
    return (dict(id=r['id'],repo=r['repo'],sha=r['sha'],version=r['version'],files=r['files'],omitted=len(omitted),
                 **stats,with_reads=reads,group=group),
        [dict(id=r['id'],path=n,oid=m[n],compiled=int(n in res.get('files',{})),omitted=int(n in omitted)) for n in sorted(m) if allowed(n)],
        [dict(id=r['id'],path=a['path'],order=a['order'],line=a['line'],signature=a['signature'],uses=a['uses'],
              usage='|'.join(a['usage']) or 'unused') for a in items])

def old(cache,out):
    work=unique(rows(ROOT/'screen.csv'))
    table=parallel(work,lambda r:classify_old(cache,r),2)
    assert len(table)==len(work)
    write(out/'baseline.csv',[a for a,b,c in table])
    write(out/'inventory.csv',[x for a,b,c in table for x in b])
    dump(out,'old-uses',[x for a,b,c in table for x in c],['id','path','order','line','signature','uses','usage'])
    print(Counter(a['group'] for a,b,c in table))

if __name__=='__main__':
    {'screen':screen,'old':old}[sys.argv[2]](Path(sys.argv[1]),ROOT)
