"""First-parent dependency selection. Never load project scripts or use merge titles for selection."""
from registry import HERE,rows,write,digest
from objects import git,fetch,parallel,ensure,read
from timeline import stamp,utc
from cohort import LOCKS,resolve
from pathlib import Path
from collections import Counter
import json,sys,re,subprocess

START=stamp('2023-07-05T00:00:00Z')
STOP=stamp('2024-07-05T00:00:00Z')
def directory(cache,k):
    assert re.fullmatch(r'N[0-9]{2}',k)
    return cache/'git'/(k+'.git')

def parent_ids(d,oid):
    header=git(d,'cat-file','commit',oid).split(b'\n\n',1)[0]
    return [x.decode() for x in re.findall(rb'^parent ([0-9a-f]{40})$',header,re.M)]

def heads(d):
    return [(int(t),h) for t,h in (line.split() for line in
        git(d,'rev-list','--first-parent','--timestamp','refs/study/tip').decode().splitlines())]

def get_tip(d,r,pin):
    d.mkdir(parents=True,exist_ok=True)
    if not (d/'HEAD').exists():git(d,'init','--quiet','--bare')
    if pin:assert re.fullmatch('[0-9a-f]{40}',pin)
    ref='refs/study/tip'
    if not (d/ref).exists():
        spec=(pin or 'HEAD')+':'+ref
        try:fetch(d,r['repo'],'--shallow-since=2023-01-01T00:00:00Z',spec)
        except OSError as exc:
            if not any(t in str(exc).lower() for t in ('no commits selected','shallow','remote end hung up','early eof')):raise
            fetch(d,r['repo'],'--depth=1',spec)
            if heads(d)[0][0]>=START:raise RuntimeError('Unexpected truncated tip')
    tip=git(d,'rev-parse',ref).decode().strip()
    if pin:assert pin==tip
    return tip

def root(d,sha):
    if not sha:return {}
    out={}
    for entry in git(d,'ls-tree','-z',sha,'--','package.json',*LOCKS).split(b'\0'):
        if not entry:continue
        raw,n=entry.split(b'\t',1)
        mode,t,h=raw.split()
        if mode in [b'100644',b'100755']:out[n.decode()]=h.decode()
    return out

def changes(d,chain,names):
    pairs=''.join(f'{b} {a}\n' for a,b in zip(chain,chain[1:]))
    if not pairs:return {}
    raw=git(d,'diff-tree','--stdin','-r','--no-renames','--no-abbrev','-z','--raw','--',*names,send=pairs.encode())
    items=iter(raw.split(b'\0'))
    delta={}
    for f in items:
        if not f:continue
        if not f.startswith(b':'):
            h=f.decode()
            assert h in chain
            continue
        before,after,x,y,code=f[1:].split()
        name=next(items).decode()
        assert name in names
        delta.setdefault(h,{})[name]=y.decode() if after in (b'100644',b'100755') else ''
    return delta

def manifest(raw):
    if raw is None:return '','absent'
    try:
        data=json.loads(raw)
        specs=[data[k]['prettier'] for k in ['dependencies','devDependencies'] if 'prettier' in (data.get(k) or {})]
        spec=specs[0] if len(specs)==1 else 'multiple' if specs else 'absent'
        if not isinstance(spec,str) or not re.fullmatch(r'[~^]?\d+\.\d+\.\d+',spec) and spec not in ('absent','multiple'):
            spec='unsupported'
        return data.get('name',''),spec
    except (TypeError,AttributeError,ValueError):return '','invalid'

def snapshot(d,r,seq):
    # A path-limited delta is applied to an explicit first-parent pair, including merge commits.
    chain=[h for t,h in seq]
    delta=changes(d,chain,('package.json',*LOCKS))
    m=root(d,chain[0])
    result=[m.copy()]
    for h in chain[1:]:
        for n,oid in delta.get(h,{}).items():
            if oid:m[n]=oid
            else:m.pop(n,None)
        result.append(m.copy())
    assert result[-1]==root(d,chain[-1])
    ids=sorted({m['package.json'] for m in result if 'package.json' in m})
    ensure(d,r['repo'],ids)
    raw=read(d,ids)
    return [(m,*manifest(raw.get(m.get('package.json')))) for m in result]

def project(cache,r,pin=None):
    k=r['id'];d=directory(cache,k)
    tip=get_tip(d,r,pin)
    rev=list(reversed(heads(d)))
    idx=[i for i,(t,h) in enumerate(rev) if START<=t<STOP]
    base=dict(id=k,tip=tip,tip_time=utc(rev[-1][0]),in_window=len(idx),left='',manifest_changes=0,
              root_match=0,attempts=0,selected='',parent='',time='',status='')
    if not idx:
        return dict(base,status='no_activity'),[],[]
    lo=idx[0];hi=idx[-1]
    seq=rev[max(0,lo-1):hi+1]
    if lo==0:
        parents=parent_ids(d,seq[0][1])
        if parents:
            h=parents[0]
            if not (d/'refs/study/pre').exists():fetch(d,r['repo'],'--depth=1',h+':refs/study/pre')
            when=int(git(d,'log','--no-walk','--format=%ct',h).strip())
            seq.insert(0,(when,h))
            base['left']='extra_parent' if when<START else 'truncated'
        else:base['left']='new_root'
    else:base['left']='covered'
    versions=snapshot(d,r,seq)
    root_match=any(x[1]==r['name'] for x in versions)
    base['root_match']=int(root_match)
    transitions=[];audit=[]
    specs=set()
    for i,((t,h),(m,name,spec)) in enumerate(zip(seq,versions,strict=True)):
        if i and versions[i-1][0].get('package.json')==m.get('package.json'):continue
        specs.add(spec)
        audit.append(dict(id=k,commit=h,time=utc(t),manifest=m.get('package.json',''),same_name=int(name==r['name']),dep=spec))
        if i==0 or not START<=t<STOP:continue
        base['manifest_changes']+=1
        prev,n0,v0=versions[i-1]
        if not (re.fullmatch(r'[~^]?2\.\d+\.\d+',v0) and re.fullmatch(r'[~^]?3\.\d+\.\d+',spec)):continue
        prior=seq[i-1][1];parents=parent_ids(d,h)
        assert parents[0]==prior
        ids=[v for a in (prev,m) for n,v in a.items() if n in LOCKS]
        ensure(d,r['repo'],ids)
        contents=read(d,ids)
        def resolved(a,dep):
            return resolve(dep,{n:contents[oid] for n,oid in a.items() if n in LOCKS})
        old,source0=resolved(prev,v0)
        new,source1=resolved(m,spec)
        state='verified' if old.startswith('2.') and new.startswith('3.') else 'unverified'
        if n0!=r['name'] or name!=r['name']:state='different_root'
        transitions.append(dict(id=k,parent=prior,commit=h,parents=len(parents),time=utc(t),old_dep=v0,new_dep=spec,
             old=old,new=new,old_lock=source0,new_lock=source1,state=state))
        if state=='verified':
            base.update(selected=h,parent=prior,time=utc(t),status=state)
            break
    base['attempts']=len(transitions)
    if not base['status']:
        base['status']=('different_root' if not root_match else
            'unverified' if transitions else 'ambiguous' if specs & {'unsupported','invalid','multiple'} else
            'no_transition')
    return base,transitions,audit

def main(cache,out):
    jobs=rows(HERE/'selected.csv')
    pins={x['id']:x['tip'] for x in rows(HERE/'history.csv')} if (HERE/'history.csv').exists() else {}
    runs=parallel(jobs,lambda r:project(cache,r,pins.get(r['id'])),workers=4)
    if len(runs)!=len(jobs):raise RuntimeError('Incomplete history. Inspect and retry.')
    histories,attempts,states=zip(*runs)
    write(out/'history.csv',histories)
    write(out/'transitions.csv',[row for rs in attempts for row in rs])
    write(out/'manifests.csv',[row for rs in states for row in rs])
    print(Counter(x['status'] for x in histories))

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
