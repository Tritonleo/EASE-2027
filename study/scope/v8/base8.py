"""Validate old program boundaries and classify exposure before any future fetch."""
from old8 import *
from collections import defaultdict

def node(cache,version,files,arm='',insert=None,mode='program'):
    payload=dict(version=version,files=files,arm=arm,insert=insert,mode=mode)
    p=subprocess.run(['node',str(HERE/'compiler.cjs'),str(cache.resolve())],
        input=json.dumps(payload).encode(),stdout=subprocess.PIPE,check=True,timeout=250)
    return json.loads(p.stdout)

def allowed(n):
    return source8(n) or isconfig(n) or n=='package.json' or (n.endswith('.d.ts') and source8(n[:-5]+'.ts'))

def read_files(d,r,m):
    selected={n:h for n,h in m.items() if allowed(n)}
    ensure(d,r['repo'],selected.values())
    raw=read(d,selected.values())
    files={};omitted=[]
    for n,h in sorted(selected.items()):
        try:
            if len(raw[h])>LIMIT:omitted.append(n)
            else:files[n]=raw[h].decode('utf-8-sig')
        except UnicodeDecodeError:omitted.append(n)
    return files,omitted

def flatten(result):
    for n,unit in sorted(result.get('files',{}).items()):
        for a in unit['items']:
            yield dict(path=n,**a)

def metrics(res):
    files=res.get('files',{})
    items=list(flatten(res))
    return dict(compiled=len(files),syntax=sum(x['syntax'] for x in files.values()),
        unresolved=sum(x['unresolved'] for x in files.values()),config_errors=res.get('configErrors',''),
        **{s:sum(a['kind']==s for a in items) for s in ('bare','none','any','unknown','other')})

def classify(cache,r):
    d=bare(cache,r['id'])
    m=tree(d,r['sha'])
    files,omitted=read_files(d,r,m)
    res=node(cache,'4.3.5',files)
    stats=metrics(res)
    if res['status']!='ok' or not res['strict'] or res['local']!='unset':group='config'
    elif stats['config_errors']:group='config_errors'
    elif any(source8(n) for n in omitted):group='incomplete'
    elif stats['syntax']:group='syntax'
    elif not stats['compiled']:group='empty'
    elif stats['bare']:group='exposed'
    else:group='unexposed'
    return (dict(id=r['id'],repo=r['repo'],sha=r['sha'],files=r['files'],omitted=len(omitted),**stats,group=group),
        [dict(id=r['id'],path=n,oid=m[n],compiled=int(n in res.get('files',{})),omitted=int(n in omitted)) for n in sorted(m) if allowed(n)],
        [dict(id=r['id'],path=a['path'],order=a['order'],line=a['line'],kind=a['kind'],signature=a['signature'],
              binding=a['type']) for a in flatten(res)])

def unique(screen,used=(),cap=16):
    have=set(used);work=[]
    for r in sorted(screen,key=lambda r:(-int(r['files']),r['id'])):
        if r['status']!='eligible' or r['sha'] in have:continue
        have.add(r['sha']);work.append(r)
    return work[:cap]

def dump(out,name,data,columns):
    with (out/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        import csv
        writer=csv.DictWriter(f,list(data[0]) if data else columns)
        writer.writeheader()
        writer.writerows(data)

def baseline(cache,out,prefix='',used=(),cap=16):
    work=unique(rows(HERE/(prefix+'screen.csv')),used,cap)
    print('Analyzing',len(work))
    result=parallel(work,lambda r:classify(cache,r),2)
    assert len(result)==len(work)
    dump(out,prefix+'baseline',[a[0] for a in result],['id','group'])
    dump(out,prefix+'inventory',[r for a in result for r in a[1]],['id','path','oid','compiled','omitted'])
    dump(out,prefix+'bindings',[r for a in result for r in a[2]],['id','path','order','line','kind','signature','binding'])
    print(Counter(a[0]['group'] for a in result))

if __name__=='__main__':
    baseline(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
