"""Recreate per-input observations, rule decisions, and denominators from fixed V2 JSON."""
from collections import Counter
import json
from pathlib import Path
import sys
from assets import HERE,rows,write_csv,releases
from cases import CASES,PROJECTS
from screen_tests import build

def equal(a,b):
    return 'pass' if a==b else 'reject'

def merge(o,p,u,c):
    if o==p: return equal(c,u)
    if o==u or p==u: return equal(c,p)
    return 'review'

def combine(votes):
    items=set(votes)
    if 'reject' in items: return 'reject'
    if 'review' in items: return 'review'
    return 'pass' if items else 'na'

def expect(case,up,alt=False):
    exp=up['fields']|case['goal']
    if alt:
        for f,v in (case['alternative'] or {}).items():
            exp[f]=up['fields'][f] if v=='upstream' else v
    return exp

def fits(case,up,custom,alt=False):
    return all(v=='any' or custom['fields'][f]==v for f,v in expect(case,up,alt).items())

def compare(case,o,p,u,c,dual):
    old,prior,new,got=[v['fields'] for v in (o,p,u,c)]
    assert old.keys()==prior.keys()==new.keys()==got.keys()
    changed=[f for f in old if old[f]!=new[f]]
    opportunities=[f for f in changed if old[f]==prior[f]]
    primary=expect(case,u)
    alt=expect(case,u,True)
    fork=[f for f in opportunities if dual and primary[f]!=alt[f] and alt[f]!='any']
    targets={f:merge(old[f],prior[f],new[f],got[f]) for f in old}
    evidence={}
    for f,vote in targets.items():
        if f in fork: evidence[f]='review'
        elif f in case['goal']: evidence[f]=equal(primary[f],got[f])
        else: evidence[f]=vote
    b1=combine([equal(got[f],v) for f,v in case['goal'].items()]+
               ([equal(u,c)] if case['mode'] in ('control','off') else []))
    return dict(raw_change=int(o['raw']!=u['raw']),fields='|'.join(changed),
                common_then_changed='|'.join(opportunities),split='|'.join(fork),
                B1=b1,B2=merge(*(x['raw'] for x in (o,p,u,c))),B3=combine(targets.values()),
                B4=combine(evidence.values()),keep_previous=equal(c,p),follow_new=equal(c,u),
                check_goal=equal(fits(case,u,c) and
                    (case['mode'] not in ('control','off') or u==c),True),
                field_votes='|'.join(f+'='+v for f,v in targets.items() if v!='pass'))

def load(r,arm):
    path=f"{r['project']}-{r['checkpoint']}-{arm}.json"
    folder='official' if arm=='official' else 'personal'
    v=json.loads((HERE/folder/path).read_bytes())
    if r['checkpoint']=='0':
        assert v==json.loads((HERE/'baseline'/path).read_bytes())
    return v

def tally():
    assert build()==rows(HERE/'test-decisions.csv')
    lineage=rows(HERE/'lineage.csv')
    assert len(lineage)==len(releases())
    steps,detail,tasks=[],[],[]
    for k,entries in CASES.items():
        project=PROJECTS[k[0]]
        chain=[r for r in lineage if r['project']==project]
        assert [r['version'] for r in chain]==[r['version'] for r in releases() if r['project']==project]
        visible=[x for x in entries if x['mode']!='held']
        has_alt=any(x['alternative'] for x in visible)
        dual=has_alt
        main=True
        start=len(steps)
        prev=None
        for row in chain:
            o,p,w=[load(row,arm)[k] for arm in ('official','personal','withdrawn')]
            assert set(o)==set(p)==set(w)=={x['name'] for x in entries}
            if prev is None:
                assert all(fits(x,o[x['name']],p[x['name']]) for x in entries)
                assert all(o[x['name']]==p[x['name']] for x in entries if x['mode'] in ('control','off'))
                assert o==w
                opening_diff=sum(o[x['name']]!=p[x['name']] for x in entries)
            else:
                main=main and row['status']=='ahead' and int(row['behind'])==0
                meta=dict(task=k,project=project,group='main' if main else 'cross_branch',
                          source=prev['version'],version=row['version'],checkpoint=row['checkpoint'])
                outcomes=[]
                for case in entries:
                    n=case['name']
                    one=compare(case,old[n],personal[n],o[n],p[n],dual)
                    item=dict(**meta,case=n,mode=case['mode'],**one,withdraw=equal(o[n],w[n]))
                    outcomes.append(item)
                    detail.append(item)
                vis=[r for r in outcomes if r['mode']!='held']
                votes={b:combine(r[b] for r in vis)
                       for b in ('B1','B2','B3','B4','keep_previous','follow_new')}
                held=combine(r['check_goal'] for r in outcomes if r['mode']=='held')
                steps.append(dict(**meta,inputs=len(entries),dual_history=int(dual),
                     raw_changes=sum(r['raw_change'] for r in outcomes),
                     field_changes=sum(bool(r['fields']) for r in outcomes),
                     splits=sum(bool(r['split']) for r in vis),
                     B0_merge='no_patch',B0_tests='unavailable',**votes,S='no_label',
                     held=held,withdraw=equal(o,w)))
            dual=dual and all(fits(x,o[x['name']],p[x['name']],alt)
                              for x in visible for alt in (False,True))
            if prev is None:
                opening='single' if not has_alt else ('compatible_nested' if dual else 'separated_at_start')
            prev,old,personal=row,o,p
        seq=steps[start:]
        first=lambda key:next((r['version'] for r in seq if r[key]),'')
        tasks.append(dict(task=k,project=project,issue=next(r['number'] for r in rows(HERE/'decisions.csv')
              if r['decision']==k),method='configuration' if k in ('I1','I3') else 'adapter',
              explanation=opening,start_differences=opening_diff,n_inputs=len(entries),
              main=sum(r['group']=='main' for r in seq),cross_branch=sum(r['group']!='main' for r in seq),
              unchanged=6-len(seq),first_change=first('field_changes'),first_split=first('splits'),
              B3=combine(r['B3'] for r in seq),B4=combine(r['B4'] for r in seq),
              S='no_label',held=combine(r['held'] for r in seq),withdraw=combine(r['withdraw'] for r in seq),
              unexecuted=0))
    return {'tasks.csv':tasks,'steps.csv':steps,'comparisons.csv':detail}

def main(out):
    for name,data in tally().items():
        write_csv(out/name,data)
        print(name,len(data),Counter(r.get('B3') for r in data))

if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
