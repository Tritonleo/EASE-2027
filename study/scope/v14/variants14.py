"""One lexical binding in one read-only TypeScript snapshot."""
from cohort14 import *
from paired13 import eligible,packed,encode,replace_spans
from predict11 import restore_set

ARMS='ABCD'
def compile14(cache,version,files,path,index,ambient=(),emit=True,declaration=False,flow=False):
    payload=dict(version=version,files=files,focus=[path],mode='paired13',assert14=True,
                 ordinal=index,emitFocus=emit,ambient=ambient,declaration14=declaration,flow14=flow)
    p=subprocess.run(['node',str(V8/'compiler.cjs'),str(cache.resolve())],
                     input=json.dumps(payload).encode(),stdout=subprocess.PIPE,check=True,timeout=270)
    obj=json.loads(p.stdout)
    status=eligible(obj,path)
    if status!='ok':return status,None,None
    unit=obj['files'][path]
    return 'ok',unit,unit['items'][index]

def transform(text,item,arm):
    assert item['kind']=='bare' and arm in ARMS
    changes=[(a['start'],a['end'],(' '*a['padLeft']+a['operand']+' '*a['padRight']).encode('utf-16-le'))
             for a in item['assertions']] if arm in 'CD' else []
    text=replace_spans(text,changes) if changes else text
    if arm in 'BC':
        where=2*item['end']
        raw=text.encode('utf-16-le')
        text=(raw[:where]+': any'.encode('utf-16-le')+raw[where:]).decode('utf-16-le')
    return text

def comparison(cache,ts,files,path,index,sig,ambient=(),declaration=False,review_line=None):
    state,unit,a=compile14(cache,ts,files,path,index,ambient,declaration=declaration)
    if state!='ok':return state,[]
    assert a['kind']=='bare' and a['type']=='unknown' and a['assertions']
    if review_line is not None:
        assert a['line']==review_line and len(a['refs'])==1 and a['refs'][0]['cast']
        assert [t['type'] for t in a['assertions']]==['Error']
    assert not sig or a['scanSig']==sig
    data=[]
    for arm in ARMS:
        new=transform(files[path],a,arm)
        if arm=='A':
            assert new==files[path]
            u,v=unit,a
        else:
            result,u,v=compile14(cache,ts,{**files,path:new},path,index,ambient,declaration=declaration)
            if result!='ok':return result,[]
            assert v['type']==('any' if arm in 'BC' else 'unknown')
            assert v['name']==a['name'] and len(v['refs'])==len(a['refs'])
            if arm=='B':assert v['rawBlock']==a['rawBlock']
        data.append(dict(arm=arm,binding=v['type'],casts=len(v['assertions']),codes=packed(v['codes']),
            at=encode(v['reports']),unresolved=u['unresolved'],other=u['outside'],other_hash=u['otherHash'],
            js=u['js'],same_js=int(u['js']==unit['js']),same_outside=int(u['otherHash']==unit['otherHash'])))
        if declaration:data[-1].update(declaration=u['declaration'],same_dts=int(u['declaration']==unit['declaration']))
    return 'ok',data

def equivalent(data):
    if not data:return ''
    a,b,c,d=data
    assert ''.join(x['arm'] for x in data)==ARMS
    return int(not a['codes'] and not c['codes'] and c['same_js'] and c['same_outside'])

def recover(cache,r,d,m,files,items):
    lock,=set(m)&set(LOCKS)
    ensure(d,r['repo'],[m[lock]])
    doc=read(d,[m[lock]])[m[lock]].decode('utf-8-sig')
    manifest=json.loads(files['package.json'])
    direct=set()
    for x in items:
        status,unit,site=compile14(cache,r['new_ts'],files,x['path'],int(x['order']),emit=False)
        if status=='ok':direct.update(set(unit['missing'])&set(site['imports']))
    seen=set()
    packages,extras=restore_set(cache,r['id'],lock,manifest,doc,direct,'direct',seen)
    node='@types/node'
    if any(node in manifest.get(k,{}) for k in ('dependencies','devDependencies')):
        libs,more=restore_set(cache,r['id'],lock,manifest,doc,[node],'node',seen)
        extras.update(more);packages+=libs
    return packages,extras,['node'] if 'node_modules/@types/node/package.json' in extras else []
