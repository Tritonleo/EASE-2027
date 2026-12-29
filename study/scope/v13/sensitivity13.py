"""Supplemental historical compiler and within-snapshot block substitutions."""
from locks13 import *

def transplant(cache,ts,path,src,old_text,event):
    before='old/'+path;after='new/'+path
    scanned=node(cache,ts,{before:old_text,after:src},mode='ranges12')
    if any(x['syntax'] for x in scanned.values()):return None
    a=scanned[before]['items'][int(event['old_order'])]
    b=scanned[after]['items'][int(event['new_order'])]
    assert a['signature']==event['old_signature'] and b['signature']==event['new_signature']
    payload=old_text.encode('utf-16-le')[2*a['start']:2*a['stop']]
    return replace_spans(src,[(b['start'],b['stop'],payload)])

def one(cache,out,r,e):
    d=repository(cache,r)
    packs=[p for p in rows(out/'packages.csv') if p['id']==r['id']]
    libs,ambient=restore(cache,packs)
    versions={v['sha']:v for v in rows(out/'locks.csv') if v['id']==r['id']}
    originals={x['side']:x for x in rows(out/'measurements.csv')
        if x['env']=='restored' and (x['site'],x['step'])==(e['site'],e['step'])}
    root={k:e[k] for k in ('site','id','step','sha','year','after30')}
    root.update(binding=e['old_kind'],batch=r['batch'])
    assert e['old_path']==e['new_path']
    path=e['old_path']
    detail=[];summary=[]
    files={}
    for side,h in [('old',e['previous']),('new',e['sha'])]:
        m=tree(d,h)
        assert m[path]==e[side+'_oid']
        code,missing=read_files(d,r,m)
        files[side]=code
        lock=versions[h]
        ts=lock['ts']
        if lock['status']!='ok':
            result=dict(status=lock['status'])
        elif ts==r['new_ts']:
            result=originals[side]
        else:
            # Same blob, order, line and kind. Printer hashes are not portable across TS releases.
            result=measure(cache,ts,{**code,**libs},ambient,path,int(e[side+'_order']),
                           e[side+'_kind'],e[side+'_line'],omitted=len(missing))
        detail.append(record(root,'locked',side,ts,result))
    alt=transplant(cache,r['new_ts'],path,files['new'][path],files['old'][path],e)
    if alt is None:result=dict(status='syntax')
    else:
        result=measure(cache,r['new_ts'],{**files['new'],**libs,path:alt},ambient,
                       path,int(e['new_order']),e['old_kind'],sig=e['old_signature'],omitted=len(missing))
    detail.append(record(root,'transplant','old',r['new_ts'],result))
    detail.append(record(root,'transplant','new',r['new_ts'],originals['new']))
    for mode in ('locked','transplant'):
        a,b=[x for x in detail if x['method']==mode]
        summary.append(dict(**root,method=mode,old_ts=a['ts'],new_ts=b['ts'],before=a['status'],after=b['status'],
                            old_extra=a['extra'],new_extra=b['extra'],**classify(a,b)))
    return detail,summary

def record(meta,method,side,ts,item):
    return dict(**meta,method=method,side=side,ts=ts,
        **{k:item.get(k,'') for k in ('status','errors','syntax','unresolved','actual_type','strict',
                     'relaxed','extra','reverse','strict_at','relaxed_at','printer_difference')})

def sensitivity(cache,out):
    hist=histories(out)
    jobs=[dict(id=e['site']+'-'+e['step'],event=e) for e in reviews(out) if e['decision']=='edit']
    def run(job):
        e=job['event']
        return one(cache,out,hist[e['id']],e)
    data=checked(jobs,lambda j:guarded(run,j),3)
    write(out/'sensitivity-checks.csv',[x for a,b in data for x in a])
    write(out/'sensitivity.csv',[x for a,b in data for x in b])

if __name__=='__main__':sensitivity(Path(sys.argv[1]),V13)
