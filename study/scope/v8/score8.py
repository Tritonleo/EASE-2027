"""Paired replay. Each project uses its own first upgraded compiler on both source trees."""
from admit8 import *

def locate(old,current):
    counts=Counter((x['path'],x['signature']) for x in old if x['kind']=='bare')
    edits=defaultdict(list)
    for x in current:
        if x['kind']!='bare':continue
        key=x['path'],x['signature']
        if counts[key]:
            counts[key]-=1
            edits[x['path']].append(x['end'])
    return dict(edits),sum(counts.values())

def keyed(result):
    return {(x['path'],x['order']):x for x in flatten(result)}

def total(res):
    items=list(flatten(res))
    return tuple(sum(len(x['d'+c]) for x in items) for c in ('2571','18046'))

def stats(r,idx,tag,res,missing,unmapped):
    items=list(flatten(res))
    sites=total(res)
    return dict(id=r['id'],index=idx,arm=tag,ts=r['new_ts'],local=res['local'],
        omitted=len(missing),unmapped=unmapped,**metrics(res),bindings=sum(x['type']!='' for x in items),
        as_any=sum(x['type']=='any' for x in items),as_unknown=sum(x['type']=='unknown' for x in items),
        ts2571=sites[0],ts18046=sites[1])

def test_pair(cache,r,sha,idx,old=None):
    src,missing,G=programs(cache,r,sha,mode='boundary')
    assert G['strict'] and not G['configErrors'],(r['id'],idx,G['configErrors'])
    current=list(flatten(G))
    edits,unmapped=locate(current if old is None else old,current)
    stats_rows=[]
    outcomes={}
    for arm in (['G','L','D'] if old is None else ['G','L']):
        result=node(cache,r['new_ts'],src,arm,edits if arm=='L' else None)
        assert result['status']=='ok' and set(result['files'])==set(G['files'])
        flat=list(flatten(result))
        assert [(x['path'],x['order'],x['signature']) for x in flat]==[
            (x['path'],x['order'],x['signature']) for x in current]
        for a,b in zip(current,flat):
            expect='any' if arm=='L' and a['end'] in edits.get(a['path'],[]) else a['kind']
            assert expect==b['kind']
        stats_rows.append(stats(r,idx,arm,result,missing,unmapped))
        outcomes[arm]=keyed(result)
    return current,stats_rows,outcomes

def score(cache,r,chosen):
    old,stats_rows,results=test_pair(cache,r,r['parent'],-1)
    equal=all(results['G'][k]['type']==results['L'][k]['type'] for k in results['G'])
    pristine=all(x['ts2571']==x['ts18046']==x['syntax']==x['omitted']==0 for x in stats_rows[:2])
    summary=dict(id=r['id'],repo=r['repo'],group=r['group'],version=r['new_ts'],
                 bare_before=stats_rows[0]['bare'],same_types=int(equal),both_zero=int(pristine),
                 default2571=stats_rows[2]['ts2571'],default18046=stats_rows[2]['ts18046'],
                 positions=len(chosen),first='',first_type_diff='',first_2571_diff='',first_any_diff='',
                 type_diff=0,diff2571=0,either_diff=0)
    points=[]
    for sha,seq in groupby(chosen,key=lambda x:x['sha']):
        targets=list(seq)
        idx=int(targets[0]['index'])
        _,stats_new,result=test_pair(cache,r,sha,idx,old)
        stats_rows.extend(stats_new)
        for target in targets:
            k=target['path'],int(target['order'])
            g,l=[result[a][k] for a in ('G','L')]
            assert g['kind']==l['kind']=='bare' and g['signature']==l['signature']==target['signature']
            a,b=int(g['type']!=l['type']),int(len(g['d2571'])!=len(l['d2571']))
            either=int(b or len(g['d18046'])!=len(l['d18046']))
            if not points:
                summary.update(first=idx,first_type_diff=a,first_2571_diff=b,first_any_diff=either)
            summary['type_diff']+=a;summary['diff2571']+=b;summary['either_diff']+=either
            points.append(dict(id=r['id'],index=idx,sha=sha,primary=int(not points),path=k[0],order=k[1],
                line=target['line'],days=target['days'],G=g['type'],L=l['type'],G2571='|'.join(g['d2571']),
                L2571='|'.join(l['d2571']),G18046='|'.join(g['d18046']),L18046='|'.join(l['d18046']),
                type_diff=a,diff2571=b,either_diff=either))
    return summary,stats_rows,points

def replay(cache,out,prefix=''):
    work=[r for r in rows(HERE/(prefix+'history.csv')) if r['status']=='ok']
    selected=rows(HERE/(prefix+'frozen.csv'))
    results=parallel(work,lambda r:score(cache,r,[x for x in selected if x['id']==r['id']]),2)
    assert len(results)==len(work)
    dump(out,prefix+'results',[p[0] for p in results],['id','positions'])
    dump(out,prefix+'runs',[x for p in results for x in p[1]],['id','index','arm'])
    dump(out,prefix+'positions',[x for p in results for x in p[2]],['id','index','primary'])
    print(sum(len(p[2]) for p in results),'positions')

if __name__=='__main__':
    replay(Path(sys.argv[1]),HERE,sys.argv[2] if len(sys.argv)>2 else '')
