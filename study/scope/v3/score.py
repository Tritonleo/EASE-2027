"""Score only observable changes. No user label, no personalization for this diagnostic."""
from pathlib import Path
from collections import Counter
import sys
from distfiles import HERE,write_csv,rows

def score(root):
    versions=rows(root/'black.csv')
    pool=rows(root/'pool.csv')
    picks=rows(root/'picks.csv')
    lookup={r['key']:r for r in pool if int(r['unique'])}
    steps=[]
    details=[]
    for a,b in zip(versions,versions[1:]):
        def load(r):
            path='black-origin.csv' if r['step']=='0' else 'black-'+r['version']+'.csv'
            return {x['key']:x for x in rows(root/path)}
        old,new=load(a),load(b)
        assert lookup.keys()==old.keys()==new.keys()
        events={}
        for k,x in lookup.items():
            o,u=old[k],new[k]
            failed=bool(o['error'] or u['error'])
            fg=int(x['eligible'])
            if not failed:
                assert bool(o['field'])==bool(u['field'])==bool(fg)
            events[k]=dict(error=int(failed),raw=int(not failed and o['output']!=u['output']),
                opportunity=int(fg and not failed),target=int(fg and not failed and o['field']!=u['field']))
            if failed or events[k]['raw']:
                details.append(dict(step=b['step'],source=a['version'],version=b['version'],key=k,
                    path=x['path'],line=x['line'],old_field=o['field'],new_field=u['field'],
                    before_error=o['error'],after_error=u['error'],**events[k]))
        for view in ('chain','all'):
            groups={g:[x['key'] for x in picks if x['step']==b['step'] and x['view']==view and
                       x['arm']==g] for g in ('D','S','C')}
            assert all(len(ks)==len(set(ks))==6 for ks in groups.values())
            combined=set().union(*map(set,groups.values()))
            groups['pool']=[k for k,r in lookup.items() if r['arm']=='old' and
                            (view=='all' or int(r['eligible']))]
            for arm,keys in groups.items():
                counts=Counter()
                for k in keys: counts.update(events[k])
                def first(col):
                    if arm=='pool': return ''
                    return next((i for i,k in enumerate(keys,1) if events[k][col]),'')
                steps.append(dict(step=b['step'],source=a['version'],version=b['version'],view=view,arm=arm,
                    n=len(keys),bytes=sum(int(lookup[k]['length']) for k in keys),
                    complete=len(keys)-counts['error'],raw=counts['raw'],first_raw=first('raw'),
                    eligible=counts['opportunity'],target=counts['target'],first_target=first('target'),
                    shared_SC=len(set(groups['S'])&set(groups['C'])),unique_three=len(combined)))
    return steps,details

def main(cache,out):
    for r in rows(HERE/'black.csv'):
        name=r['version']+'.csv'
        a,b=[(cache/stem/name).read_bytes() for stem in ['b1','b2']]
        assert a==b
        if r['step']=='0': assert a==(HERE/'black-origin.csv').read_bytes()
        else: (out/('black-'+name)).write_bytes(a)
    if out!=HERE:
        for f in ('black.csv','pool.csv','picks.csv','black-origin.csv'):
            assert (HERE/f).read_bytes()==(out/f).read_bytes()
    steps,details=score(out)
    write_csv(out/'scores.csv',steps)
    write_csv(out/'changes.csv',details)
    print('raw change or exception',len(details),'distinct',len({x['key'] for x in details}))
    for r in steps:
        print(*(r[f] for f in ('step','view','arm','complete','raw','eligible','target','shared_SC')))

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
