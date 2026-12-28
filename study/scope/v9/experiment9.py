"""Run only after candidate selection and identity checks. Source comparisons are within a snapshot."""
from freeze9 import *

def compile9(cache,ver,files,arm,ins=None,focus=None,mode='measure',ambient=None):
    req=dict(version=ver,files=files,arm=arm,insert=ins,focus=focus,mode=mode)
    if ambient:req['ambient']=ambient
    v=subprocess.run(['node',str(V8/'compiler.cjs'),str(cache.resolve())],
        input=json.dumps(req).encode(),stdout=subprocess.PIPE,check=True,timeout=280)
    obj=json.loads(v.stdout)
    assert obj['status']=='ok' and obj['strict'] and not obj['configErrors'],(ver,arm,obj.get('configErrors'))
    return obj

def issue_count(items,code):
    return sum(len(x[code]) for x in items)

def brief(r,i,role,ver,obj,omitted):
    items=[a for a in flatten(obj) if a['type']]
    return dict(id=r['id'],step=i,role=role,ts=ver,local=obj['local'],omitted=len(omitted),**metrics(obj),
        any_type=sum(a['type']=='any' for a in items),unknown_type=sum(a['type']=='unknown' for a in items),
        direct2571=issue_count(items,'d2571'),direct18046=issue_count(items,'d18046'),
        clauses_with_diagnostics=sum(bool(a['codes']) for a in items),
        codes='|'.join(map(str,sorted(c for a in items for c in a['codes']))))

def inserts(current,allowed_keys):
    out=defaultdict(list)
    for k,a in current.items():
        if a['inherited'] and a['kind']=='bare' and a['first_key'] in allowed_keys:
            out[a['path']].append(a['end'])
    return dict(out)

def rerun(cache,r,events,versions):
    k=r['id'];d=bare(cache,k,'window')
    anchor=r['new_ts']
    labels=defaultdict(list)
    for x in events:labels[int(x['step'])].append(x)
    baseline=[];outcomes=[];detail=[]
    old_keys=set()
    for step,h,current,seen,overview,matches in walk(cache,r):
        if step>0 and step not in labels:continue
        m=tree(d,h)
        files,omitted=read_files(d,r,m)
        if step in (-1,0):
            actual=compile9(cache,anchor,files,'observed')
            assert not any(a['syntax'] for a in actual['files'].values())
            if not step:
                baseline.append(brief(r,0,'upgrade',anchor,actual,omitted))
                continue
            assert actual['local']=='unset'
            initial=keyed(actual)
            old_keys={key for key,a in initial.items() if a['kind']=='bare'}
            ins=inserts(current,old_keys)
            assert sum(map(len,ins.values()))==len(old_keys)
            global_old=compile9(cache,anchor,files,'G')
            local_old=compile9(cache,anchor,files,'L',ins) if ins else actual
            g,l=keyed(global_old),keyed(local_old)
            assert set(g)==set(l)==set(initial)
            identical=int(all(g[z]['type']==l[z]['type'] for z in g))
            diag_same=int(all(g[z]['codes']==l[z]['codes'] for z in g))
            for z in old_keys:
                assert l[z]['kind']=='any' and g[z]['kind']=='bare'
            for arm,obj in [('G',global_old),('L',local_old),('D',actual)]:
                baseline.append(brief(r,-1,arm,anchor,obj,omitted))
            continue
        snapshot_ver=versions[step]
        assert re.fullmatch(r'4\.[4-9]\.\d+',snapshot_ver),snapshot_ver
        focus=sorted(set(x['path'] for x in labels[step]))
        ins=inserts(current,old_keys)
        for ver in dict.fromkeys([anchor,snapshot_ver]):
            condition='both' if anchor==snapshot_ver else 'fixed' if ver==anchor else 'locked'
            obs=compile9(cache,ver,files,'observed',focus=focus)
            default=obs if obs['local']=='unset' else compile9(cache,ver,files,'D',focus=focus)
            G=compile9(cache,ver,files,'G',focus=focus)
            L=compile9(cache,ver,files,'L',ins,focus) if ins else default
            arms={'G':G,'L':L,'D':default,'actual':obs}
            maps={tag:keyed(z) for tag,z in arms.items()}
            for tag,obj in arms.items():
                detail.append(dict(**brief(r,step,tag,ver,obj,omitted),condition=condition,
                    old_mapped=sum(map(len,ins.values())),old_total=len(old_keys)))
            for x in labels[step]:
                j=x['path'],int(x['order'])
                assert j in current and current[j]['rawSig']==x['raw']
                row=dict(id=k,step=step,sha=h,days=x['days'],path=j[0],order=j[1],line=x['line'],
                    declaration=x['declaration'],read=x['read'],first_A=x['first_A'],first_B=x['first_B'],
                    usage=x['usage'],condition=condition,ts=ver,uses=x['uses'],source=x['source'])
                for tag,mp in maps.items():
                    item=mp[j]
                    assert item['line']==int(x['line'])
                    assert not arms[tag]['files'][j[0]]['syntax']
                    row[tag+'_type']=item['type']
                    row[tag+'_codes']='|'.join(map(str,item['codes']))
                    row[tag+'_direct']=len(item['d2571'])+len(item['d18046'])
                row.update(type_diff=int(row['G_type']!=row['L_type']),code_diff=int(row['G_codes']!=row['L_codes']),
                    target_diff=int(row['G_direct']!=row['L_direct']))
                outcomes.append(row)
        print(k,'step',step,flush=True)
    fixed=[x for x in outcomes if x['condition']!='locked']
    assert len(fixed)==len(events)
    report=dict(id=k,repo=r['repo'],stratum=r['group'],old_bare=len(old_keys),old_types_equal=identical,
        old_codes_equal=diag_same,positions=len(events),new=sum(int(x['declaration']) for x in events),
        read=sum(int(x['read']) for x in events),type_diffs=sum(x['type_diff'] for x in fixed),
        code_diffs=sum(x['code_diff'] for x in fixed),direct_diffs=sum(x['target_diff'] for x in fixed))
    for label in ('A','B'):
        first=[x for x in fixed if int(x['first_'+label])]
        assert len(first)<=1
        for field in ('step','days','type_diff','code_diff'):
            report[label+'_'+field]=first[0][field] if first else ''
    return report,baseline,detail,outcomes

def analyze(cache,out,prefix=''):
    representatives={x['id'] for x in rows(ROOT/'fingerprints.csv') if x['id']==x['representative']}
    work=[r for r in tracks(prefix) if r['id'] in representatives]
    events=rows(ROOT/(prefix+'frozen.csv'))
    locks=rows(ROOT/(prefix+'locks.csv'))
    def job(r):
        return rerun(cache,r,[x for x in events if x['id']==r['id']],
            {int(x['step']):x['version'] for x in locks if x['id']==r['id']})
    data=parallel(work,job,2)
    assert len(data)==len(work)
    write(out/(prefix+'results.csv'),[d[0] for d in data])
    for idx,name in enumerate(['old-comparison','arms','outcomes'],1):
        dump(out,prefix+name,[x for d in data for x in d[idx]],['id','step'])
    print('done',len(work))
if __name__=='__main__':
    analyze(Path(sys.argv[1]),ROOT,sys.argv[2] if len(sys.argv)>2 else '')
