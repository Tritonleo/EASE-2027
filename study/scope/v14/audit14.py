"""Verify each target blob on the first-parent chain and the compiler pins at replay endpoints."""
from variants14 import *
from locks13 import sri,locked,tracked

def check_version(d,r,h):
    m=tracked(tree(d,h))
    ensure(d,r['repo'],m.values())
    blobs=read(d,m.values())
    ts,state=locked(m,blobs)
    assert state=='ok'
    name,=set(LOCKS)&set(m)
    expected=sri(name,blobs[m[name]].decode('utf-8-sig').replace('\r\n','\n'),ts)
    installed=json.loads((V13/'package-lock.json').read_text(encoding='utf8'))['packages']
    hashes={p['integrity'] for n,p in installed.items() if n and p['version']==ts}
    assert len(hashes)==1 and hashes==expected
    return dict(id=r['id'],sha=h,version=ts,lock=name,oid=m[name],integrity=hashes.pop())

def audit14(cache,out):
    histories={r['id']:r for r in rows(out/'history.csv')}
    visits=[];pins=[]
    for x in rows(out/'parent-casts.csv'):
        k=x['id'];r=histories[k];path=x['path']
        d=bare(cache,k,'window');seq=times(d)
        window,=[v for v in rows(out/'windows.csv') if v['id']==k]
        start=[h for t,h in seq].index(r['upgrade'])
        seq=seq[start:start+int(window['followup'])+1]
        assert seq[-1][1]==window['final']
        changes=[e for e in rows(out/'edits.csv') if e['id']==k]
        revisions=[r['parent'],r['upgrade']]+[e[f] for e in changes for f in ('previous','sha')]
        versions=[check_version(d,r,h) for h in revisions]
        assert versions[0]['version']==r['old_ts'] and versions[1]['version']==r['new_ts']
        pins.extend(versions)
        old=x['oid']
        for i,(stamp,h) in enumerate(seq):
            obj=tree(d,h)[path]
            if obj!=old:
                e,=[e for e in changes if int(e['step'])==i]
                assert obj==e['new_oid'] and old==e['old_oid'] and e['sha']==h
            visits.append(dict(id=k,step=i,elapsed=stamp-seq[0][0],sha=h,path=path,oid=obj,changed=int(obj!=old)))
            old=obj
    write(out/'visits.csv',visits)
    write(out/'locks.csv',pins)

if __name__=='__main__':audit14(Path(sys.argv[1]),V14)
