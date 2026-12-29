"""Do not count inactive, lost or unedited sites as tested edits."""
from paired13 import *

def rate(n,d):
    return f'{n/d:.6f}' if d else ''

def summarize(out):
    events=reviews(out)
    starts={x['site']:x for x in rows(out/'starts.csv')}
    visits=rows(out/'visits.csv')
    pairs=rows(out/'pairs.csv')
    result=[]
    for x in rows(out/'anchors.csv'):
        i=x['site'];z=starts[i]
        for horizon in ('year','year_after30','tip'):
            def include(v):
                return (v['site']==i and (horizon=='tip' or v['year']=='1') and
                        (horizon!='year_after30' or v['after30']=='1'))
            part=[e for e in events if include(e)]
            stop=[e for e in part if e['decision'] not in ('edit','same')]
            assert len(stop)<=1 and (not stop or part[-1]==stop[0])
            edits=[e for e in part if e['decision']=='edit']
            touched=sum(include(v) for v in visits)
            if stop:state=stop[0]['decision']
            elif horizon=='tip':state='tip'
            elif z['full']=='0':state='short'
            else:state='full'
            for env in ('restored','local'):
                subset=[p for p in pairs if include(p) and p['env']==env]
                assert [e['step'] for e in edits]==[p['step'] for p in subset]
                tested=[p for p in subset if p['comparable']=='1']
                plus=[p for p in tested if p['new']=='1']
                result.append(dict(horizon=horizon,env=env,site=i,id=x['id'],batch=x['batch'],binding=x['binding'],
                    action=x['action'],signature=z['signature'],state=state,visits=touched,events=len(part),
                    edits=len(edits),tested=len(tested),failed=len(edits)-len(tested),
                    any_delta=sum(p['any_delta']=='1' for p in tested),new=len(plus),
                    first_edit_age=edits[0]['age'] if edits else '',first_new_age=plus[0]['age'] if plus else ''))
    return result

def aggregate(items):
    sums={k:sum(int(x[k]) for x in items) for k in ('visits','edits','tested','failed','any_delta','new')}
    states=Counter(x['state'] for x in items)
    involved=lambda k:len({x['id'] for x in items if int(x[k])})
    positions=lambda k:sum(int(x[k])>0 for x in items)
    return dict(projects=len({x['id'] for x in items}),sites=len(items),
        signatures=len({(x['id'],x['signature']) for x in items}),full=states['full'],short=states['short'],
        to_tip=states['tip'],removed=states['removed'],unknown=states['unknown'],changed_binding=states['changed_binding'],
        touched_sites=positions('visits'),edited_sites=positions('edits'),tested_sites=positions('tested'),
        new_sites=positions('new'),edited_projects=involved('edits'),tested_projects=involved('tested'),
        new_projects=involved('new'),**sums,rate=rate(sums['new'],sums['tested']))

def tabulate(data):
    summary=[];per_repo=[]
    for horizon in ('year','year_after30','tip'):
        for env in ('restored','local'):
            for kind in ('bare','any'):
                base=dict(horizon=horizon,env=env,binding=kind)
                sample=[x for x in data if all(x[k]==v for k,v in base.items())]
                for tag in ('v12','v11','v10','all'):
                    batch=[x for x in sample if tag=='all' or x['batch']==tag]
                    summary.append(dict(**base,batch=tag,**aggregate(batch)))
                for k in sorted({x['id'] for x in sample}):
                    vals=[x for x in sample if x['id']==k]
                    per_repo.append(dict(**base,batch=vals[0]['batch'],id=k,**aggregate(vals)))
    return summary,per_repo

def score13(cache,out):
    data=summarize(out)
    write(out/'sites.csv',data)
    a,b=tabulate(data)
    write(out/'results.csv',a)
    write(out/'projects.csv',b)

if __name__=='__main__':score13(Path(sys.argv[1]),V13)
