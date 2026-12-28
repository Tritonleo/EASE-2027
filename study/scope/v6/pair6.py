"""Collect paired static settings and parent inputs without using later edits."""
from history6 import HERE,rows,write,directory,digest,read,ensure,parallel
from objects import tree
from cohort import state,metadata,classify,source,allowed
from pathlib import Path
from collections import Counter
import json,sys

ACCEPT=('new_es5','previous_es5','both_unset','other_value')

def chosen():
    h={r['id']:r for r in rows(HERE/'history.csv')}
    return [{**r,**h[r['id']]} for r in rows(HERE/'selected.csv') if h[r['id']]['status']=='verified']

def collect(cache,r,read_state=state,packets=None):
    k=r['id']
    d=directory(cache,k)
    maps=[tree(d,h) for h in (r['parent'],r['selected'])]
    ids={m[n] for m in maps for n in metadata(m)}
    ensure(d,r['repo'],ids)
    blobs=read(d,ids)
    (a,ca),(b,cb)=[read_state(m,blobs) for m in maps]
    group=classify(a,b)
    summary=dict(id=k,group=group,**{'old_'+name:v for name,v in a.items()},
                        **{'new_'+name:v for name,v in b.items()})
    paths=[];inputs=[]
    if group in ACCEPT:
        corpus=sorted(n for n in maps[0] if source(n))
        ids=[maps[0][n] for n in corpus]
        ensure(d,r['repo'],ids)
        text=read(d,ids)
        for n in corpus:
            oid=maps[0][n];raw=text[oid]
            why='size' if not 0<len(raw)<=102400 else 'encoding_or_generated' if not allowed(raw) else 'used'
            paths.append(dict(id=k,path=n,old_oid=oid,merged_oid=maps[1].get(n,''),size=len(raw),
                      sha256=digest(raw),status=why))
            if why=='used':inputs.append([n,raw.decode('utf8')])
        ((packets or cache)/(k+'.json')).write_text(json.dumps(dict(id=k,old=a['version'],new=b['version'],
                 before=ca,after=cb,inputs=inputs)),encoding='utf8')
    summary.update(files=len(inputs),unchanged=sum(x['status']=='used' and x['old_oid']==x['merged_oid'] for x in paths))
    return summary,paths

def main(cache,out):
    jobs=chosen()
    results=parallel(jobs,lambda r:collect(cache,r),workers=3)
    assert len(results)==len(jobs)
    table,ledgers=zip(*results)
    write(out/'cohort.csv',table)
    items=[r for group in ledgers for r in group]
    if items:write(out/'inputs.csv',items)
    versions=sorted({r[n] for r in table if r['files'] for n in ('old_version','new_version')})
    package=dict(name='v6-tools',private=True,dependencies={'fmt-'+v.replace('.','-'):'npm:prettier@'+v for v in versions})
    (out/'package.json').write_bytes((json.dumps(package,indent=2)+'\n').encode())
    print(Counter(x['group'] for x in table),sum(x['files'] for x in table),versions)

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
