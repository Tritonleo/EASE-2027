"""Only read the searchable pre-release SHA. No default-branch lookup here."""
from frame8 import *

LOCKS=('package-lock.json','npm-shrinkwrap.json','yarn.lock','pnpm-lock.yaml')

def bare(cache,k,sub='git'):
    assert re.fullmatch(r'P(?:\d{3}|1\d{3})',k)
    d=cache/sub/(k+'.git')
    d.mkdir(exist_ok=True,parents=True)
    if not (d/'HEAD').exists():git(d,'init','--quiet','--bare')
    return d

def source8(n):
    return source(n) and not set(n.split('/')[:-1])&{'third_party','third-party','out','generated','bower_components'}

def pin(spec,locks):
    if spec in ('missing','absent','unreadable'):return '',spec
    if len(locks)!=1:return '',('multiple' if locks else 'missing_lock')
    name,payload=next(iter(locks.items()))
    if name=='pnpm-lock.yaml':return '','unsupported_lock'
    if name=='yarn.lock':
        hits=[]
        for section in re.split(r'\n(?=[^\s#])',payload.decode('utf-8-sig')):
            head=section.partition('\n')[0].strip().rstrip(':')
            if 'typescript@'+spec not in [x.strip(' "').replace('@npm:','@') for x in head.split(',')]:continue
            v=re.search(r'^\s+version:?\s+"?(\d+\.\d+\.\d+)"?\s*$',section,re.M)
            if v:hits.append(v[1])
        if len(set(hits))!=1:return '','yarn_ambiguous'
        ts=hits[0]
    else:
        try:
            p=json.loads(payload)
            ts=(p['packages']['node_modules/typescript'] if 'packages' in p else p['dependencies']['typescript'])['version']
        except (KeyError,TypeError,ValueError):return '','npm_ambiguous'
    m=re.fullmatch(r'([~^]?)(\d+)\.(\d+)\.(\d+)',str(spec))
    if not m or not re.fullmatch(r'\d+\.\d+\.\d+',ts):return '','range'
    left=tuple(map(int,m.groups()[1:]));right=tuple(map(int,ts.split('.')))
    if right<left or left[0]!=right[0] or (not m[1] and left!=right) or (m[1]=='~' and left[:2]!=right[:2]):
        return '','conflict'
    return ts,'ok'

def fetch_old(cache,r,versions=('4.3.5',)):
    k=r['id'];d=bare(cache,k);sha=r['sha']
    assert re.fullmatch('[0-9a-f]{40}',sha)
    if not (d/'refs/study/base').exists():fetch(d,r['repo'],'--depth=1',sha+':refs/study/base')
    assert git(d,'rev-parse','refs/study/base').decode().strip()==sha
    m=tree(d,sha)
    result=dict(id=k,repo=r['repo'],sha=sha,files=sum(source8(n) for n in m),
        package=m.get('package.json',''),lock='|'.join(n for n in LOCKS if n in m),
        config=m.get('tsconfig.json',''),spec='',version='',strict='',local='',status='')
    if not result['package']:return dict(result,status='no_manifest')
    if not result['config']:return dict(result,status='no_tsconfig')
    if not result['lock']:return dict(result,status='no_lock')
    if result['files']>1200:return dict(result,status='over_cap')
    if not result['files']:return dict(result,status='no_sources')
    wanted=[n for n in m if isconfig(n) or n in (*LOCKS,'package.json')]
    ensure(d,r['repo'],[m[n] for n in wanted])
    blobs=read(d,[m[n] for n in wanted])
    spec=version(m,blobs)
    ts,state=pin(spec,{n:blobs[m[n]] for n in LOCKS if n in m})
    result.update(spec=spec,version=ts)
    if state!='ok':return dict(result,status=state)
    if ts not in versions:return dict(result,status='other_ts')
    configs=parse(cache,{m[n]:blobs[m[n]] for n in wanted if isconfig(n)})
    local,strict,setting,_=config_state('tsconfig.json',m,configs)
    result.update(strict=strict,local=local)
    if strict!='true':return dict(result,status='strict_'+strict)
    if setting!='unset':return dict(result,status='option_'+setting)
    return dict(result,status='eligible')

def collect(cache,out,name='selected',prefix=''):
    work=rows(HERE/(name+'.csv'))
    result=parallel(work,lambda r:fetch_old(cache,r),4)
    if result:write(out/(prefix+'screen.csv'),result)
    print(len(result),Counter(x['status'] for x in result))
    assert len(result)==len(work)

if __name__=='__main__':
    collect(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
