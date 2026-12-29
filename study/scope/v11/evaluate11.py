"""Project summaries and signature sensitivity. Missing decisions are never negatives."""
from cohort11 import *
from evaluate10 import key,label,score,ratio
TIMES=('upgrade','day30')
RULES=('all_sites','read','target','R','D','P','P_complete')

def adjudicate(out,review_file=V11/'review.csv'):
    rules=rows(review_file)
    applied=set()
    events=defaultdict(list)
    for x in rows(out/'edits.csv'):
        choices=[j for j,r in enumerate(rules) if all(r[k] in ('*',x[k]) for k in ('id','step','path','line'))]
        assert len(choices)==1,(x['id'],x['step'],x['path'],x['line'],choices)
        i=choices[0];applied.add(i)
        r=rules[i]
        assert r['judgment'] in ('','0','1') and r['reason']
        assert r['added_any'] in ('','0','1')
        events[key(x)].append(dict(x,judgment=r['judgment'],action=r['action'],added_any=r['added_any']))
    assert applied==set(range(len(rules)))
    return events

def labels(out):
    full={x['id']:int(x['full']) for x in rows(out/'windows.csv')}
    events=adjudicate(out)
    result=[]
    for r in rows(out/'forecast.csv'):
        changes=events.get(key(r),[])
        first=next((x for x in changes if x['judgment']=='1'),{})
        result.append(dict(id=r['id'],path=r['path'],order=r['order'],line=r['line'],signature=r['signature'],
             **{name:r[name] for name in RULES if name in r},P_complete=r['P'] if r['unresolved']=='0' else '',
             upgrade=label([x for x in changes if x['step']=='0'],True),day30=label(changes,full[r['id']]),
             first_step=first.get('step',''),elapsed=first.get('elapsed',''),sha=first.get('sha',''),
             first_any=first.get('added_any',''),
             ever_any=label([{'judgment':c['added_any']} for c in changes],full[r['id']]),
             actions='|'.join(x['action'] for x in changes)))
    assert len({key(x) for x in result})==len(result)
    assert set(events)<={key(x) for x in result}
    return result

def group_sites(data,rules=RULES):
    groups=defaultdict(list)
    for x in data:groups[x['id'],x['signature']].append(x)
    result=[]
    for (k,signature),items in groups.items():
        row=dict(id=k,signature=signature,n=len(items))
        mixed=[]
        for name in rules+TIMES:
            values={x[name] for x in items}
            if len(values)>1:mixed.append(name)
            row[name]=next(iter(values)) if len(values)==1 else ''
        result.append(dict(**row,mixed='|'.join(mixed)))
    return result

def summarize(group,data,ids,rules=RULES):
    projects=[];overall=[]
    for target in TIMES:
        for rule in rules:
            meta=dict(group=group,target=target,rule=rule)
            parts=[dict(**meta,id=k,**score([x for x in data if x['id']==k],target,rule)) for k in ids]
            projects+=parts
            macro={}
            for met,den in [('precision','selected'),('recall','actual')]:
                vals=[x['tp']/x[den] for x in parts if x[den]]
                macro['macro_'+met]=ratio(sum(vals),len(vals))
                macro[met+'_projects']=len(vals)
            overall.append(dict(**meta,**score(data,target,rule),**macro))
    return projects,overall

def aligned(data,rule='P'):
    chosen=[x for x in data if x[rule]=='1']
    hit=[x for x in chosen if x['day30']=='1']
    return dict(sites=len(data),chosen=len(chosen),hit=len(hit),
        changed=sum(x['day30']=='1' for x in data),first_any=sum(x['first_any']=='1' for x in hit),
        first_unknown=sum(x['first_any']=='' for x in hit),ever_any=sum(x['ever_any']=='1' for x in chosen),
        ever_unknown=sum(x['ever_any']=='' for x in chosen))

def evaluate(cache,out):
    data=labels(out);ids=[x['id'] for x in rows(out/'windows.csv')]
    grouped=group_sites(data)
    write(out/'actions.csv',[dict(id=k,**aligned([x for x in data if x['id']==k])) for k in ids]+[dict(id='all',**aligned(data))])
    projects=[];overall=[];sensitivity=[]
    for group,sample in [('sites',data),('signatures',grouped)]:
        p,t=summarize(group,sample,ids)
        projects+=p;overall+=t
        for k in ids:
            _,table=summarize(group,[x for x in sample if x['id']!=k],[i for i in ids if i!=k])
            sensitivity.extend(dict(omitted=k,**x) for x in table if x['target']=='day30' and x['rule'] in ('D','P'))
    for name,table in [('labels',data),('signatures',grouped),('projects',projects),('results',overall),('leave-one-out',sensitivity)]:
        write(out/(name+'.csv'),table)

if __name__=='__main__':evaluate(Path(sys.argv[1]),V11)
