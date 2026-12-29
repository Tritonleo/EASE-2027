"""One changed binding per comparison. No project build or script execution."""
from cohort13 import *
from declarations10 import types
from alternatives12 import replace_spans

def packages13(out):
    seen=set(histories(out))
    for base in BATCHES:
        for x in rows(base/'packages.csv'):
            if x['id'] in seen and x.get('arm','D')=='D' and x['state']=='restored':
                yield dict(batch=base.name,id=x['id'],package=x['package'],version=x['version'],integrity=x['integrity'])
        if base!=V10:
            for x in rows(base/'node-roots.csv'):
                if x['id'] in seen and x['state']=='restored':
                    yield dict(batch=base.name,id=x['id'],package='@types/node',version=x['version'],integrity=x['integrity'])

def restore(cache,packages):
    libs={};ambient=[]
    for x in packages:
        if x['package']=='@types/node':ambient.append('node')
        # Reuse only archives that verify against the previously recorded lock.
        sibling=cache.parent/x['batch']
        root=sibling if (sibling/'npm').is_dir() else cache
        libs.update(types(root,x['package'],x['version'],x['integrity']))
    return libs,ambient

def analyze(cache,ts,inputs,path,ambient):
    req=dict(files=inputs,focus=[path],ambient=ambient,version=ts,mode='paired13')
    p=subprocess.run(['node',str(V8/'compiler.cjs'),str(cache.resolve())],
                     input=json.dumps(req).encode(),stdout=subprocess.PIPE,check=True,timeout=300)
    return json.loads(p.stdout)

def eligible(obj,path):
    if obj['status']!='ok':return obj['status']
    if obj['configErrors']:return 'config'
    if not obj['strict'] or obj['local']=='false':return 'not_strict'
    if path not in obj['files']:return 'outside'
    if obj['programSyntax']:return 'syntax'
    return 'ok'

def alternate(text,site):
    if site['kind']=='bare':
        i=2*site['end']
        raw=text.encode('utf-16-le')
        return (raw[:i]+': any'.encode('utf-16-le')+raw[i:]).decode('utf-16-le')
    assert site['kind']=='any'
    return replace_spans(text,[(site['typeStart'],site['typeStop'],'unknown'.encode('utf-16-le'))])

def packed(codes):
    return '|'.join(str(c) for c in sorted(codes))

def counts(s):
    return Counter(map(int,s.split('|'))) if s else Counter()

def difference(a,b):
    return packed((counts(a)-counts(b)).elements())

def encode(items):
    return '|'.join(str(c)+'@'+str(n) for c,n in items)

def measure(cache,version,inputs,ambient,path,index,kind,line=None,sig=None,omitted=0):
    info=dict(status='',errors='',syntax='',unresolved='',actual_type='',strict='',relaxed='',
              extra='',reverse='',strict_at='',relaxed_at='',printer_difference='')
    if omitted:return dict(info,status='omitted')
    a=analyze(cache,version,inputs,path,ambient)
    info.update(status=eligible(a,path),errors=a.get('configErrors',''),syntax=a.get('programSyntax',''))
    if info['status']!='ok':return info
    unit=a['files'][path]
    orig=unit['items'][index]
    assert orig['kind']==kind and (not line or int(line)==orig['line'])
    assert not sig or sig==orig['scanSig']
    info.update(unresolved=unit['unresolved'],actual_type=orig['type'],
                printer_difference=int(orig['signature']!=orig['scanSig']))
    if orig['type']!=('unknown' if kind=='bare' else 'any'):return dict(info,status='unexpected_type')
    other=alternate(inputs[path],orig)
    b=analyze(cache,version,{**inputs,path:other},path,ambient)
    assert eligible(b,path)=='ok'
    alt=b['files'][path]['items'][index]
    assert orig['scanSig']==alt['scanSig'] and orig['rawBlock']==alt['rawBlock']
    assert orig['tryHash']==alt['tryHash']
    strict,relaxed=(orig,alt) if kind=='bare' else (alt,orig)
    assert strict['type']=='unknown' and relaxed['type']=='any'
    left,right=packed(strict['codes']),packed(relaxed['codes'])
    return dict(info,strict=left,relaxed=right,extra=difference(left,right),reverse=difference(right,left),
                strict_at=encode(strict['reports']),relaxed_at=encode(relaxed['reports']))

def classify(before,after):
    if before['status']!='ok' or after['status']!='ok':
        return dict(comparable=0,new_codes='',gone_codes='',new='',any_delta='')
    gain=difference(after['extra'],before['extra'])
    loss=difference(before['extra'],after['extra'])
    return dict(comparable=1,new_codes=gain,gone_codes=loss,new=int(bool(gain)),
                any_delta=int(after['strict']!=after['relaxed']))

def reviews(out):
    entries=rows(V13/'review.csv')
    lookup={(x['site'],x['step']):x for x in entries}
    events=rows(out/'events.csv')
    assert len(entries)==len(lookup)==len(events)
    result=[]
    for e in events:
        rev=lookup[e['site'],e['step']]
        assert rev['reason'] and rev['decision'] in ('edit','same','removed','changed_binding','unknown')
        if rev['decision'] in ('edit','same'):
            assert e['new_kind']==e['old_kind'] and e['new_syntax']=='0'
        result.append(dict(e,decision=rev['decision']))
    return result

def compare_edit(cache,r,e,packages):
    d=repository(cache,r)
    libs,ambient=restore(cache,packages)
    common={n:e[n] for n in ('site','id','step','year','after30','age','sha')}
    common.update(batch=r['batch'],binding=e['old_kind'],ts=r['new_ts'])
    snapshots=[];pairs=[]
    for which,rev in [('old',e['previous']),('new',e['sha'])]:
        f=e[which+'_path']
        m=tree(d,rev)
        assert m[f]==e[which+'_oid']
        files,omitted=read_files(d,r,m)
        meta=dict(**common,side=which,commit=rev,path=f,line=e[which+'_line'],omitted=len(omitted))
        for env in ('local','restored'):
            if env=='local' or libs:
                result=measure(cache,r['new_ts'],files if env=='local' else {**files,**libs},
                    [] if env=='local' else ambient,f,int(e[which+'_order']),e[which+'_kind'],
                    e[which+'_line'],e[which+'_signature'],len(omitted))
            snapshots.append(dict(**meta,env=env,**result))
    for env in ('local','restored'):
        a,b=[x for x in snapshots if x['env']==env]
        pairs.append(dict(**common,env=env,before=a['status'],after=b['status'],
                          old_extra=a['extra'],new_extra=b['extra'],**classify(a,b)))
    return snapshots,pairs

def paired(cache,out):
    work=[x for x in reviews(out) if x['decision']=='edit']
    history=histories(out)
    packages=list(packages13(out))
    write(out/'packages.csv',packages)
    def one(job):
        e=job['event']
        return compare_edit(cache,history[e['id']],e,[p for p in packages if p['id']==e['id']])
    jobs=[dict(id=x['site']+'-'+x['step'],event=x) for x in work]
    assert len(jobs)==len({x['id'] for x in jobs})
    results=checked(jobs,lambda j:guarded(one,j),3)
    for i,name in enumerate(('measurements','pairs')):
        data=[x for job in results for x in job[i]]
        assert len(data)==len(work)*(4 if i==0 else 2)
        dump(out,name,data,['site','step','env'])

if __name__=='__main__':paired(Path(sys.argv[1]),V13)
