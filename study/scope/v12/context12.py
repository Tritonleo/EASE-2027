"""Static old-script and old-return context. Never execute client scripts."""
import shlex
from pathlib import PurePosixPath
from cohort12 import *
from predict11 import old_input,keyed
from evaluate10 import key

ROOT_CONFIG='tsconfig.json'

def parse_project(args):
    project=None
    while args:
        opt,*args=args
        if opt in ('-w','--watch','-watch','--noEmit'):continue
        if opt not in ('-p','--project') or not args or project is not None:return ''
        project,*args=args
        if not re.fullmatch(r'[A-Za-z0-9_./-]+',project):return ''
    p=PurePosixPath(project or '.')
    if p.is_absolute() or '..' in p.parts:return ''
    return str(p if p.suffix=='.json' else p/ROOT_CONFIG)

def scripts(doc):
    hits=[]
    for name,cmd in sorted(doc.get('scripts',{}).items()):
        try:
            lexer=shlex.shlex(cmd,posix=True,punctuation_chars=';&|')
            lexer.whitespace_split=True
            words=list(lexer)
        except ValueError:
            if re.search(r'\btsc\b',cmd):hits.append((name,0,''))
            continue
        seg=[];i=0;moved=False
        for word in words+[';']:
            if not re.fullmatch('[;&|]+',word):
                seg.append(word)
                continue
            if seg and seg[0] in ('cd','pushd','popd'):moved=True
            if seg and seg[0] in ('tsc','./node_modules/.bin/tsc'):
                hits.append((name,i,'' if moved else parse_project(seg[1:])))
            seg=[];i+=1
    configs={p for _,_,p in hits if p}
    state=('unresolved' if any(not p for _,_,p in hits) else 'no_tsc' if not configs
           else 'multiple' if len(configs)>1 else 'root' if ROOT_CONFIG in configs else 'other')
    return state,hits

def inspect_config(cache,version,files,project=ROOT_CONFIG):
    mode='context12' if project==ROOT_CONFIG else 'build12'
    if project not in files:return dict(status='missing')
    req=dict(mode=mode,project=project,version=version,files=files)
    proc=subprocess.run(['node',str(V8/'compiler.cjs'),str(cache.resolve())],
        input=json.dumps(req).encode(),stdout=subprocess.PIPE,check=True,timeout=300)
    return json.loads(proc.stdout)

def quality(obj):
    if obj['status']!='ok':return obj['status']
    if obj['configErrors']:return 'config_errors'
    if obj['references']:return 'references'
    if any(x['syntax'] for x in obj['files'].values()):return 'syntax'
    return 'ok'

def inclusion(bits):
    if '1' in bits:return 'in'
    return 'out' if bits and all(x=='0' for x in bits) else 'unknown'

def inspect_parent(cache,r,out):
    k=r['id']
    d,m,files=old_input(cache,r)
    state,hits=scripts(json.loads(files['package.json']))
    targets={p for _,_,p in hits if p}
    scripts_table=[dict(id=k,script=name,segment=seg,project=p) for name,seg,p in hits]
    configs=[];checks=[];context=[];returns=[]
    data=[x for x in rows(out/'forecast.csv') if x['id']==k]
    aug={key(x):x for x in rows(out/'node-sites.csv') if x['id']==k}
    assert len(data)==len(aug)
    parsed={}
    for p in sorted({ROOT_CONFIG}|targets):
        o=inspect_config(cache,r['new_ts'],files,p)
        parsed[p]=o
        configs.append(dict(id=k,project=p,script=int(p in targets),status=quality(o),
            errors=o.get('configErrors',''),files=len(o.get('files',{})),references=o.get('references',''),
            strict=o.get('strict',''),local=o.get('local',''),types=json.dumps(o.get('types')),
            typeRoots=json.dumps(o.get('typeRoots'))))
    root=parsed[ROOT_CONFIG]
    assert root['status']=='ok'
    bare={a:b for a,b in keyed(root).items() if b['kind']=='bare'}
    assert len(bare)==len(data)
    for x in data:
        meta={n:x[n] for n in ('id','path','order','line')}
        pos=(x['path'],int(x['order']))
        site=bare[pos]
        assert site['signature']==x['signature'] and str(site['line'])==x['line']
        bits=[]
        for p in sorted(targets):
            o=parsed[p]
            bit=str(int(x['path'] in o['files'])) if quality(o)=='ok' else ''
            if bit=='1':
                a=o['files'][x['path']]['items'][pos[1]]
                assert a['kind']=='bare' and a['signature']==site['signature']
            bits.append(bit)
            checks.append(dict(**meta,project=p,included=bit))
        if state=='unresolved':bits.append('')
        for tx in site['returns']:returns.append(dict(**meta,**tx))
        z=aug[key(x)]
        assert x['D']==z['before']
        context.append(dict(**meta,entry=state,scope=inclusion(bits),
            direct_return=int(bool(site['returns'])),explicit=int(any(t['annotation'] for t in site['returns'])),
            buffer=int(any(t['buffer'] for t in site['returns'])),node=z['state'],D=z['before'],N=z['after'],
            flip=int(z['before']!=z['after'])))
    return (dict(id=k,entry=state,commands=len(hits),projects=len(targets),sites=len(data)),
            scripts_table,configs,checks,context,returns)

def context12(cache,out):
    jobs=checked(projects(out),lambda r:inspect_parent(cache,r,out),3)
    write(out/'entries.csv',[x[0] for x in jobs])
    for i,name in enumerate(('scripts','configs','inclusion','context','returns'),1):
        empty=['id','path','order','line','at','owner','annotation','buffer'] if name=='returns' else ['id']
        dump(out,name,[x for job in jobs for x in job[i]],empty)

if __name__=='__main__':context12(Path(sys.argv[1]),V12)
