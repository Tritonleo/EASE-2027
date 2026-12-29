"""Compare frozen rules on exactly the same sites. Unknown outcomes stay missing."""
from cohort12 import *
from evaluate11 import adjudicate,group_sites,summarize,aligned,key,label,score,TIMES

RULES=('all_sites','read','target','R','D','N')
FIELDS=('entry','scope','direct_return','explicit','buffer','node','flip','N')

def labels(out):
    full={x['id']:int(x['full']) for x in rows(out/'windows.csv')}
    events=adjudicate(out,V12/'review.csv')
    context={key(x):x for x in rows(out/'context.csv')}
    result=[]
    for r in rows(out/'forecast.csv'):
        k=key(r)
        assert r['D']==context[k]['D']
        changes=events.get(k,[])
        first=next((x for x in changes if x['judgment']!='0'),{})
        if first.get('judgment')!='1':first={}
        result.append(dict(**{n:r[n] for n in ('id','path','order','line','signature')+RULES[:-1]},
            **{n:context[k][n] for n in FIELDS},
            upgrade=label([x for x in changes if x['step']=='0'],True),day30=label(changes,full[r['id']]),
            first_step=first.get('step',''),elapsed=first.get('elapsed',''),sha=first.get('sha',''),
            first_any=first.get('added_any',''),
            ever_any=label([{'judgment':c['added_any']} for c in changes],full[r['id']]),
            actions='|'.join(x['action'] for x in changes)))
    assert len({key(x) for x in result})==len(result)==len(context)
    assert set(events)<=set(context)
    return result

def cross_project(data):
    groups=defaultdict(list)
    for x in data:groups[x['signature']].append(x)
    table=[]
    for sig,items in groups.items():
        if len({x['id'] for x in items})<2:continue
        mixed=any(x['id']!=y['id'] and {x['day30'],y['day30']}=={'0','1'} for x in items for y in items)
        for x in items:
            table.append(dict(signature=sig,mixed=int(mixed),
                **{n:x[n] for n in ('id','path','line','order','N','upgrade','day30','first_any')}))
    return table

def subgroups(data):
    result=[]
    for group,values in [('scope',('in','out','unknown')),('entry',('root','other','multiple','no_tsc','unresolved')),
           ('node',('restored','undeclared','unresolved_pin')),('direct_return',('1','0')),
           ('explicit',('1',)),('buffer',('1',)),('flip',('0','1'))]:
        for value in values:
            sample=[x for x in data if x[group]==value]
            for rule in ('D','N'):
                result.append(dict(group=group,value=value,rule=rule,projects=len({x['id'] for x in sample}),
                    restored=sum(x['node']=='restored' for x in sample),
                    flips=sum(x['flip']=='1' for x in sample),**score(sample,'day30',rule)))
    return result

def robustness(data,out):
    # Post-hoc bounds and concentration checks. Preserve original outcomes in labels.csv.
    named={r['id'] for r in projects(out) if r['repo'].split('/')[-1].lower().startswith('iobroker.')}
    for name,sample in [('all',data),('ioBroker',[x for x in data if x['id'] in named]),
                        ('outside_ioBroker',[x for x in data if x['id'] not in named])]:
        for missing in ('keep','adverse','favorable'):
            imputed=[]
            for x in sample:
                y=x['day30']
                if not y and missing!='keep':
                    y=x['N'] if missing=='favorable' else str(1-int(x['N']))
                imputed.append(dict(x,day30=y))
            yield dict(sample=name,missing=missing,projects=len({x['id'] for x in sample}),
                       **score(imputed,'day30','N'))

def evaluate12(cache,out):
    data=labels(out)
    ids=[x['id'] for x in rows(out/'windows.csv')]
    grouped=group_sites(data,RULES)
    for x in grouped:x['sites']=x.pop('n')  # distinct from N in case-insensitive CSV readers
    counts=Counter(x['id'] for x in data if x['flip']=='1')
    actions=[]
    for k in ids+['all']:
        part=[x for x in data if x['id']==k or k=='all']
        actions.append(dict(id=k,flips=sum(counts.values()) if k=='all' else counts[k],**aligned(part,'N')))
    tables=[];overall=[];sensitivity=[]
    for group,sample in [('sites',data),('signatures',grouped)]:
        p,t=summarize(group,sample,ids,RULES)
        tables+=p;overall+=t
        for k in ids:
            _,t=summarize(group,[x for x in sample if x['id']!=k],[i for i in ids if i!=k],('D','N'))
            sensitivity.extend(dict(omitted=k,**x) for x in t if x['target']=='day30')
    dump(out,'cross-project',cross_project(data),
         ['signature','mixed','id','path','line','order','N','upgrade','day30','first_any'])
    write(out/'robustness.csv',list(robustness(data,out)))
    for name,table in [('labels',data),('signatures',grouped),('projects',tables),('results',overall),
            ('leave-one-out',sensitivity),('actions',actions),('subgroups',subgroups(data))]:
        write(out/(name+'.csv'),table)

if __name__=='__main__':evaluate12(Path(sys.argv[1]),V12)
