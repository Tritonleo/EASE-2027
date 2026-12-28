"""Paired descriptive evaluation. No independent-site significance tests."""
from cohort10 import rows,write,Path,sys,V10,defaultdict

RULES=('no_sites','all_sites','read','direct','S','restored','definite')
TIMES=('upgrade','day30')

def key(x):
    return x['id'],x['path'],x['order']

def review(out):
    rules=rows(V10/'review.csv')
    events=defaultdict(list);used=set()
    for x in rows(out/'edits.csv'):
        i,=[i for i,r in enumerate(rules) if all(x[k]==r[k] for k in ('id','path','step'))
            and r['line'] in ('*',x['line'])]
        used.add(i)
        events[key(x)].append(dict(**x,action=rules[i]['action'],judgment=rules[i]['judgment']))
    assert used==set(range(len(rules)))
    return events

def label(events,full):
    if any(x['judgment']=='1' for x in events):return '1'
    if not full or any(x['judgment']=='' for x in events):return ''
    return '0'

def labels(out):
    events=review(out)
    full={r['id']:int(r['full']) for r in rows(out/'windows.csv')}
    extra={key(x):x for x in rows(out/'restored.csv')}
    data=[]
    for x in rows(out/'forecast.csv'):
        j=key(x);changes=events.get(j,[])
        first=next((e for e in changes if e['judgment']=='1'),{})
        data.append(dict(id=j[0],path=j[1],order=j[2],line=x['line'],signature=x['signature'],
            **{k:(x[k] if k in x else extra[j][k]) for k in RULES},
            upgrade=label([e for e in changes if e['step']=='0'],True),day30=label(changes,full[x['id']]),
            step=first.get('step',''),sha=first.get('sha',''),elapsed=first.get('elapsed',''),
            actions='|'.join(e['action'] for e in changes)))
    assert len(data)==len({key(x) for x in data})==len(extra)
    assert set(events)<=set(extra)
    return data

def ratio(a,b):
    return f'{a/b:.6f}' if b else ''

def score(data,target,rule):
    counts=dict(tp=0,fp=0,fn=0,tn=0,unknown=0)
    for x in data:
        cell={('1','1'):'tp',('1','0'):'fp',('0','1'):'fn',('0','0'):'tn'}.get((x[rule],x[target]),'unknown')
        counts[cell]+=1
    tp,fp,fn,tn,_=counts.values()
    return dict(n=len(data),**counts,precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),
                selected=tp+fp,actual=tp+fn)

def collapse(data):
    seen={}
    for x in data:
        cluster=x['id'],x['signature']
        if cluster in seen:
            assert all(x[k]==seen[cluster][k] for k in RULES+TIMES)
        else:seen[cluster]=x
    return list(seen.values())

def aggregate(data,ids):
    projects=[];results=[]
    groups={'sites':data,'no_P355':[x for x in data if x['id']!='P355'],'signatures':collapse(data)}
    for group,sample in groups.items():
        for target in TIMES:
            for rule in RULES:
                line=dict(group=group,target=target,rule=rule)
                parts=[]
                for k in ids:
                    if group=='no_P355' and k=='P355':continue
                    part=dict(**line,id=k,**score([x for x in sample if x['id']==k],target,rule))
                    parts.append(part)
                    if group=='sites':projects.append(part)
                macro={}
                for met,den in [('precision','selected'),('recall','actual')]:
                    values=[x['tp']/x[den] for x in parts if x[den]]
                    macro['macro_'+met]=ratio(sum(values),len(values))
                    macro[met+'_projects']=len(values)
                results.append(dict(**line,**score(sample,target,rule),**macro))
    return projects,results

def evaluate10(out):
    data=labels(out)
    projects,results=aggregate(data,[r['id'] for r in rows(out/'windows.csv')])
    write(out/'labels.csv',data)
    write(out/'projects.csv',projects)
    write(out/'results.csv',results)

if __name__=='__main__':evaluate10(V10)
