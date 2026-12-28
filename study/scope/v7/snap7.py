"""Fetch only selected trees/blobs. Do not checkout any client files."""
from sample7 import *
import subprocess, posixpath

LIMIT = 256 * 1024

def store(cache,k):
    assert re.fullmatch(r'[UDE]\d\d',k)
    return cache/'git'/(k+'.git')

def isconfig(n):
    return re.fullmatch(r'tsconfig[^/]*\.json',posixpath.basename(n),re.I) is not None

def source(n):
    return n.endswith(('.ts','.tsx')) and not n.endswith('.d.ts') and not (
        set(n.split('/')[:-1]) & {'node_modules','vendor','dist','build','coverage'})

def shortlist(a,b):
    files=[n for n in a if source(n)]
    return sorted(files,key=lambda n:(a[n]==b.get(n),digest(n.encode())))[:40]

def pair(cache,r):
    d=store(cache,r['id'])
    d.mkdir(parents=True,exist_ok=True)
    if not (d/'HEAD').exists():git(d,'init','--quiet','--bare')
    sha=r['sha']
    assert re.fullmatch('[a-f0-9]{40}',sha)
    if not (d/'refs/study/upgrade').exists():
        fetch(d,r['repo'],'--depth=2',sha+':refs/study/upgrade')
    assert git(d,'rev-parse','refs/study/upgrade').decode().strip()==sha
    header=git(d,'cat-file','commit',sha).split(b'\n\n',1)[0]
    parents=[x.decode() for x in re.findall(rb'^parent ([0-9a-f]{40})$',header,re.M)]
    parent=parents[0]
    a,b=[tree(d,h) for h in (parent,sha)]
    names=set(a)|set(b)
    configs={n for n in names if isconfig(n)}
    files=shortlist(a,b)
    targets=configs|set(files)|{'package.json'}
    ensure(d,r['repo'],[m[n] for m in (a,b) for n in targets if n in m])
    return dict(id=r['id'],parent=parent,merge=sha,parents=len(parents),
                base_matches=int(parent==r['base_hint']),configs=len(configs),
                edited_configs=sum(a.get(n)!=b.get(n) for n in configs),
                sources=sum(source(n) for n in a),sample=len(files),
                edited_sources=sum(source(n) and a.get(n)!=b.get(n) for n in names))

def load_pair(cache,r):
    d=store(cache,r['id'])
    a,b=(tree(d,r[k]) for k in ('parent','merge'))
    files=shortlist(a,b)
    configs=sorted(n for n in set(a)|set(b) if isconfig(n))
    targets=configs+files+['package.json']
    blobs=read(d,[m[n] for m in (a,b) for n in targets if n in m])
    return a,b,files,configs,blobs

def node(cache,mode,data):
    p=subprocess.run(['node',str(HERE/'probe.cjs'),str(cache.resolve()),mode],
        input=json.dumps(data,ensure_ascii=True).encode(),stdout=subprocess.PIPE,check=True,timeout=240)
    return json.loads(p.stdout)

def parse(cache,blobs):
    inputs={oid:v.decode('utf-8-sig','replace') for oid,v in blobs.items()}
    parsed=node(cache,'parse',inputs)
    assert set(parsed)==set(inputs)
    return parsed

def version(m,blobs):
    if 'package.json' not in m:return 'missing'
    try:
        p=json.loads(blobs[m['package.json']].decode('utf-8-sig'))
        return next((p[k]['typescript'] for k in ('devDependencies','dependencies')
                     if 'typescript' in p.get(k,{})),'absent')
    except (ValueError,TypeError,KeyError):return 'unreadable'

def effective(n,m,parsed,key,seen=()):
    if n not in m:return 'missing'
    if n in seen:return 'cycle'
    c=parsed[m[n]]
    if 'error' in c:return 'unreadable'
    if key in c:return c[key]
    if 'extends' not in c:return 'unset'
    base=c['extends']
    if not isinstance(base,str) or not base.startswith(('./','../')):return 'external'
    p=posixpath.normpath(posixpath.join(posixpath.dirname(n),base))
    path=next((k for k in (p,p+'.json') if k in m and m[k] in parsed),None)
    if not path:return 'unresolved'
    return effective(path,m,parsed,key,seen+(n,))

def config_state(n,m,parsed):
    if n not in m:return ['missing']*4
    c=parsed[m[n]]
    local='unreadable' if 'error' in c else c.get(KEY,'unset')
    strict=effective(n,m,parsed,'strict')
    value=effective(n,m,parsed,KEY)
    resolved=strict if value=='unset' else value
    if resolved=='unset':resolved='false'
    return [local,strict,value,resolved]

def describe(cache,out):
    summary=[];configs=[];sources=[]
    for r in rows(HERE/'pairs.csv'):
        a,b,files,ns,blobs=load_pair(cache,r)
        parsed=parse(cache,{m[n]:blobs[m[n]] for m in (a,b) for n in ns if n in m})
        summary.append(dict(id=r['id'],old_spec=version(a,blobs),new_spec=version(b,blobs)))
        for n in ns:
            row=dict(id=r['id'],path=n,touched=int(a.get(n)!=b.get(n)))
            for t,m in [('old',a),('new',b)]:
                row[t+'_oid']=m.get(n,'')
                st=config_state(n,m,parsed)
                row.update({t+'_'+key:v for key,v in zip(['local','strict','inherited_or_local','under44'],st)})
            configs.append(row)
        for n in files:
            row=dict(id=r['id'],path=n,touched=int(a[n]!=b.get(n)))
            for t,m in [('old',a),('new',b)]:
                oid=m.get(n,'')
                row[t+'_oid']=oid
                row[t+'_bytes']=len(blobs[oid]) if oid else ''
            sources.append(row)
    for name,data in [('versions',summary),('configs',configs),('files',sources)]:
        write(out/(name+'.csv'),data)
        print(name,len(data))

if __name__=='__main__':
    cache=Path(sys.argv[1])
    out=Path(sys.argv[3]) if len(sys.argv)>3 else HERE
    if sys.argv[2]=='fetch':
        work=jobs()
        result=parallel(work,lambda r:pair(cache,r),3)
        if result:write(out/'pairs.csv',result)
        assert len(result)==len(work)
    elif sys.argv[2]=='describe':
        describe(cache,out)
