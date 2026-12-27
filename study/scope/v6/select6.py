"""Keep the first ranked eligible package per GitHub numeric ID, excluding all older frames."""
from registry import HERE,rows,write,ids,get,previous
from pathlib import Path
from collections import Counter
import json,sys,re,time

def identify(cache,names):
    table=ids(cache,sorted(set(names)))
    for x in table:
        if x['repository_id']:continue
        try:
            n=x['repo']
            f=cache/'identity'/n.replace('/','--')
            doc=json.loads(get('https://api.github.com/repos/'+n,f))
            assert re.fullmatch(r'[\w.-]+/[\w.-]+',doc['full_name'])
            x.update(repository_id=doc['id'],canonical=doc['full_name'],fork=int(doc['fork']))
        except OSError as exc:
            print(n,str(exc),flush=True)
            if str(exc)!='HTTP_404':raise
    return table

def select(frame,old,mapping):
    prior={str(x['repository_id']) for x in old if x['repository_id']}
    labels={x[k].casefold() for x in old for k in ('repo','canonical') if x[k]}
    assert {r['repo'] for r in old}==set(previous())
    have=set();n=0
    for r in frame:
        if r['status']!='candidate':continue
        x=next(x for x in mapping if x['repo']==r['repo'])
        i=str(x['repository_id'])
        if x['repo'].casefold() in labels or x['canonical'].casefold() in labels or i in prior:why='prior'
        elif not i:why='no_id'
        elif i in have:why='duplicate'
        elif n>=32:why='cap'
        else:
            why='selected'
            n+=1
        if i:have.add(i)
        yield dict(id=f'N{n:02d}' if why=='selected' else '',index=r['index'],name=r['name'],listed=x['repo'],
                   repo=x['canonical'],repository_id=i,fork=x['fork'],reason=why)

def main(cache,out):
    frame=rows(HERE/'packages.csv')
    mapping=identify(cache,[r['repo'] for r in frame if r['status']=='candidate'])
    write(out/'identities.csv',mapping)
    old=rows(HERE/'excluded.csv')
    assert all(r['repository_id'] for r in old)
    data=list(select(frame,old,mapping))
    write(out/'pool.csv',data)
    write(out/'selected.csv',[r for r in data if r['id']])
    print(Counter(r['reason'] for r in data))

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
