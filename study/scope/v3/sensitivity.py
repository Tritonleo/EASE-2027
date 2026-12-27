"""Post-hoc re-ordering of the same inputs. No change to primary selections or outcomes."""
from collections import Counter
from pathlib import Path
import sys
from inputs import fixed,stratify
from distfiles import HERE,rows,write_csv

def simulate(root,override=None):
    scores=rows(root/'scores.csv')
    assert all(x['n']==x['complete'] and x['target']=='0' for x in scores)
    _,old,eligible=fixed(rows(root/'pool.csv'))
    sizes={x['key']:int(x['length']) for x in old}
    edits=rows(root/'edits.csv') if override is None else override
    changes=rows(root/'changes.csv')
    steps=[r['step'] for r in rows(root/'black.csv')[1:]]
    edit={i:{r['path'] for r in edits if r['step']==i and int(r['changed'])} for i in steps}
    effects={i:{r['key'] for r in changes if r['step']==i and int(r['raw'])} for i in steps}
    result=[]
    for seed in range(512):
        token=f'v3B-repeat|{seed:03d}'
        for view,items in [('chain',eligible),('all',old)]:
            stats=Counter()
            base=set(stratify(items,seed=token)[:6])
            for step in steps:
                guided=set(stratify(items,edit[step],token)[:6])
                stats['shared']+=len(guided&base)
                stats['identical']+=guided==base
                for arm,keys in [('S',base),('C',guided)]:
                    count=len(effects[step]&keys)
                    stats[arm+'_raw']+=count
                    stats[arm+'_steps']+=int(count>0)
                    stats[arm+'_bytes']+=sum(sizes[k] for k in keys)
            result.append(dict(seed=seed,view=view,**stats))
    return result

if __name__=='__main__':
    result=simulate(HERE)
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    write_csv(dest/'sensitivity.csv',result)
    for view in ('all','chain'):
        data=[r for r in result if r['view']==view]
        print(view,{k:round(sum(r[k] for r in data)/len(data),4)
                   for k in data[0] if k not in ['view','seed']})
        print(Counter('C' if r['C_raw']>r['S_raw'] else 'S' if r['S_raw']>r['C_raw']
                      else '=' for r in data))
