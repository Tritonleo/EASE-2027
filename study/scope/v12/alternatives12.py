"""Post-outcome, within-commit comparisons. No changes to selection or outcomes."""
from cohort12 import *
from declarations10 import types
from evaluate10 import key
from emit9 import summary

def replace_spans(text,changes):
    # TypeScript reports UTF-16 offsets, not Python code-point indices.
    raw=text.encode('utf-16-le')
    limit=len(raw)//2
    for start,stop,payload in sorted(changes,reverse=True):
        assert 0<=start<stop<=limit
        raw=raw[:2*start]+payload+raw[2*stop:]
        limit=start
    return raw.decode('utf-16-le')

def undo_group(cache,version,files,d,events):
    blobs=read(d,{x['old_oid'] for x in events})
    inputs={}
    for x in events:
        assert x['old_path']==x['new_path']==x['path']
        inputs['a/'+x['path']]=blobs[x['old_oid']].decode('utf-8-sig')
        inputs['b/'+x['path']]=files[x['path']]
    parsed=node(cache,version,inputs,mode='ranges12')
    assert not any(o['syntax'] for o in parsed.values())
    changes=defaultdict(list)
    positions=[]
    for x in events:
        path=x['path']
        a,=[y for y in parsed['a/'+path]['items'] if str(y['line'])==x['old_line']]
        b,=[y for y in parsed['b/'+path]['items'] if str(y['line'])==x['new_line']]
        assert a['kind']=='bare' and b['kind']==x['new_kind']
        old=inputs['a/'+path].encode('utf-16-le')[2*a['start']:2*a['stop']]
        changes[path].append((b['start'],b['stop'],old))
        positions.append(((path,b['order']),a['signature'],b['signature'],x))
    restored={path:replace_spans(files[path],edits) for path,edits in changes.items()}
    assert len(positions)==len({t[0] for t in positions})
    return {**files,**restored},positions

def one_group(cache,out,r,events):
    k,version=r['id'],r['new_ts']
    h,={x['sha'] for x in events}
    d=bare(cache,k,'window')
    m=tree(d,h)
    assert all(m[x['new_path']]==x['new_oid'] for x in events)
    files,missing=read_files(d,r,m)
    assert not missing
    ambient=None
    for x in rows(out/'packages.csv'):
        if x['id']==k and x['arm']=='D' and x['state']=='restored':
            files.update(types(cache,x['package'],x['version'],x['integrity']))
    lib,=[x for x in rows(out/'node-roots.csv') if x['id']==k]
    if lib['state']=='restored':
        files.update(types(cache,'@types/node',lib['version'],lib['integrity']))
        ambient=['node']
    undo,positions=undo_group(cache,version,files,d,events)
    def run(src,ins=None):
        obj=compile9(cache,version,src,'D',ins,mode='standardEmit',ambient=ambient)
        assert obj['local']=='unset' and not metrics(obj)['syntax']
        msgs=[(p,code,v) for p,f in obj['files'].items() for code,v in f['messages']]
        outputs=obj['outputs']
        return keyed(obj),dict(messages=len(msgs),unresolved=metrics(obj)['unresolved'],
                diagnostics=summary(msgs),js_files=len(outputs),javascript=summary(outputs.items())),outputs
    actual=run(files)
    undone=run(undo)
    chosen=defaultdict(list);all_sites=defaultdict(list)
    for pos,sig,new_sig,x in positions:
        a=undone[0][pos];b=actual[0][pos]
        assert a['signature']==sig==x['signature'] and new_sig==b['signature']
        assert a['type']=='unknown'
        if x['N']=='1':chosen[pos[0]].append(a['end'])
        all_sites[pos[0]].append(a['end'])
    selected=run(undo,chosen) if chosen else undone
    full=run(undo,all_sites) if chosen!=all_sites else selected
    groups=[];detail=[];diff=[]
    for tag,(sites,stats,js) in [('actual',actual),('undo',undone),('selected',selected),('all',full)]:
        common=dict(id=k,step=events[0]['step'],sha=h,arm=tag)
        changed=sorted(p for p in set(actual[2])|set(js) if actual[2].get(p)!=js.get(p))
        for p in changed:
            diff.append(dict(**common,path=p,actual=actual[2].get(p,''),alternative=js.get(p,'')))
        groups.append(dict(**common,sites=len(positions),**stats,
            same_messages=int(stats['diagnostics']==actual[1]['diagnostics']),different_js=len(changed)))
        for pos,sig,new_sig,x in positions:
            site=sites[pos]
            if tag!='actual':
                expected='any' if tag=='all' or (tag=='selected' and x['N']=='1') else 'unknown'
                assert site['signature']==sig and site['type']==expected
            orig=actual[0][pos]
            detail.append(dict(**common,path=x['path'],order=x['order'],line=x['line'],N=x['N'],action=x['actions'],
                binding=site['type'],codes='|'.join(map(str,site['codes'])),
                same_codes=int(site['codes']==orig['codes']),same_type=int(site['type']==orig['type'])))
    return groups,detail,diff

def alternatives12(cache,out):
    wanted={key(x):x for x in rows(out/'labels.csv') if x['day30']=='1'}
    groups=defaultdict(list)
    index={x['id']:x for x in projects(out)}
    for x in rows(out/'edits.csv'):
        r=wanted.get(key(x))
        if r and r['first_step']==x['step']:
            assert x['sha']==r['sha']
            groups[x['id'],x['step']].append(dict(x,N=r['N'],actions=r['actions'],signature=r['signature']))
    assert sum(map(len,groups.values()))==len(wanted)
    def one(job):
        try:return one_group(cache,out,index[job['repo_id']],job['events'])
        except Exception:
            import traceback
            traceback.print_exc()
            raise
    jobs=checked([dict(id=k+'-'+t,repo_id=k,events=e) for (k,t),e in groups.items()],one,3)
    for arm in ('actual','undo','selected','all'):
        assert Counter((x['id'],x['step']) for a,b,c in jobs for x in a if x['arm']==arm)==Counter(groups.keys())
        assert Counter(key(x) for a,b,c in jobs for x in b if x['arm']==arm)==Counter(wanted.keys())
    for i,name in enumerate(('replay-groups','replay-sites','replay-js')):
        dump(out,name,[x for result in jobs for x in result[i]],['id','step','sha','arm','path','actual','alternative'])

if __name__=='__main__':alternatives12(Path(sys.argv[1]),V12)
