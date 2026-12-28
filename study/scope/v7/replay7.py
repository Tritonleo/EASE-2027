"""Measure matched bare catch sites. Skip invalid or incompletely parsed source pairs."""
from snap7 import *
from collections import Counter

EXAMPLES=dict(unsafe='(e) { e.message; }',any='(e:any) { e.message; }',
    unknown='(e:unknown) { e.message; }',guard='(e) { if(e instanceof Error) e.message; }',
    ignored='(e) { void e; }',shadow='(e) { { const e:any = 0; e.message; } }',
    no_binding='{ /* ignored */ }',cast='(e) { (e as Error).message; }')

def controls(cache,out):
    result=node(cache,'controls',{k:dict(source='try {} catch '+v) for k,v in EXAMPLES.items()})
    records=[]
    for k,cases in result.items():
        for arm,j in cases.items():
            assert not j['syntax']
            assert len(j['positions'])==int(k=='unsafe' and arm in ('omit','on'))
            assert len(j['explicit'])==int(k=='unknown' and not arm.startswith('loose_'))
            records.append(dict(example=k,condition=arm,binding='|'.join(j['types']),
                implicit_2571=len(j['positions']),explicit_2571=len(j['explicit'])))
    write(out/'controls.csv',records)

def outcome(r):
    if any(t['syntax'] for t in r.values()):return dict(status='syntax')
    assert r['omit']==r['on']
    assert not r['off']['positions']
    a=r['omit']
    new=sorted(set(a['positions'])-set(r['old']['positions'])-set(r['off']['positions']))
    return dict(status='ok',**{k:a[k] for k in ('bare','any','unknown','other','noBinding')},
        old=len(r['old']['positions']),omit=len(a['positions']),off=len(r['off']['positions']),
        on=len(r['on']['positions']),added=len(new),sites='|'.join(new))

def run_files(cache,files,blobs,mode='run'):
    units={}; keys={}; result=[]
    for f in files:
        for phase in ('old','new'):
            oid=f[phase+'_oid']
            item=dict(id=f['id'],path=f['path'],phase=phase,oid=oid,status='missing',
                bare='',any='',unknown='',other='',noBinding='',old='',omit='',off='',on='',added='',sites='')
            result.append(item)
            if not oid:continue
            if len(blobs[oid])>LIMIT:
                item['status']='oversize'
                continue
            try:src=blobs[oid].decode('utf-8-sig')
            except UnicodeDecodeError:
                item['status']='encoding'
                continue
            ext='tsx' if f['path'].endswith('.tsx') else 'ts'
            uid=oid+'.'+ext
            units[uid]=dict(source=src,tsx=ext=='tsx')
            keys[len(result)-1]=uid
    if units:
        scores=node(cache,mode,units)
        for i,uid in keys.items():result[i].update(outcome(scores[uid]))
    return result

def replay(cache,out):
    controls(cache,out)
    inputs=rows(HERE/'files.csv')
    records=[];summary=[]
    for r in rows(HERE/'pairs.csv'):
        k=r['id']
        files=[f for f in inputs if f['id']==k]
        blobs=read(store(cache,k),[f[p] for f in files for p in ('old_oid','new_oid') if f[p]])
        data=run_files(cache,files,blobs)
        records.extend(data)
        summary.append(summarize(k,data))
        print(k,summary[-1]['old_added'],summary[-1]['new_added'])
    write(out/'diagnostics.csv',records)
    write(out/'summary.csv',summary)

def summarize(k,data):
    out=dict(id=k,sampled=len(data)//2)
    for a,b in zip(data[::2],data[1::2]):
        assert a['path']==b['path'] and a['phase']=='old' and b['phase']=='new'
    paired=[(a,b) for a,b in zip(data[::2],data[1::2]) if a['status']==b['status']=='ok']
    out['paired']=len(paired)
    for i,phase in enumerate(('old','new')):
        for t in ('bare','any','unknown','added'):
            out[phase+'_'+t]=sum(int(p[i][t]) for p in paired)
        out[phase+'_affected']=sum(int(p[i]['added'])>0 for p in paired)
    return out

if __name__=='__main__':
    replay(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
