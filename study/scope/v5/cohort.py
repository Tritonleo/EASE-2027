"""Classify upgrade snapshots before querying any future commit."""
from objects import HERE,rows,write,digest,git,path,tree,read,ensure,parallel
from profiles import measure
from trees import allowed,EXCLUDED
from pathlib import Path,PurePosixPath
from collections import Counter
import json,re,sys
LOCKS=('package-lock.json','yarn.lock','pnpm-lock.yaml','npm-shrinkwrap.json')

def resolve(dep,files):
    import yaml
    lock=[n for n in LOCKS if n in files]
    m=re.fullmatch(r'([~^]?)(\d+)\.(\d+)\.(\d+)',str(dep))
    if not m:return '', 'no_direct_version'
    if len(lock)>1:return '', 'multiple_locks'
    if not lock:return ('','unlocked_range') if m[1] else (dep,'exact')
    name=lock[0]
    try:
        raw=files[name].decode('utf8')
        if name=='yarn.lock':
            hits=[]
            for section in re.split(r'\n(?=[^\s#])',raw):
                header=section.splitlines()[0].rstrip(':')
                if 'prettier@'+dep not in [x.strip(' "').replace('@npm:','@') for x in header.split(',')]:continue
                v=re.search(r'^\s+version:?\s+"?(\d+\.\d+\.\d+)"?\s*$',section,re.M)
                if v:hits.append(v[1])
            if len(set(hits))!=1:return '','unresolved_yarn'
            result=hits[0]
        elif name=='pnpm-lock.yaml':
            root=yaml.safe_load(raw)
            root=root.get('importers',{'.':root})['.']
            entry=(root.get('devDependencies',{}).get('prettier') or root.get('dependencies',{}).get('prettier'))
            result=(entry['version'] if isinstance(entry,dict) else entry).split('(')[0]
        else:
            pkg=json.loads(raw)
            result=(pkg['packages']['node_modules/prettier'] if 'packages' in pkg else pkg['dependencies']['prettier'])['version']
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,yaml.YAMLError):
        return '','lock_parse'
    if not re.fullmatch(r'\d+\.\d+\.\d+',result):return '','invalid_lock_version'
    left=tuple(map(int,m.groups()[1:]))
    right=tuple(map(int,result.split('.')))
    if right<left or left[0]!=right[0] or (not m[1] and left!=right) or (m[1]=='~' and left[:2]!=right[:2]):
        return '','lock_conflict'
    return result,name

def config_name(n):
    return n=='package.json' or n.startswith(('.prettierrc','prettier.config.'))

def nested(m):
    return [n for n in m if '/' in n and config_name(n.split('/')[-1]) and
            not (set(n.lower().split('/')[:-1])&EXCLUDED)]

def metadata(m):
    return [n for n in m if '/' not in n and (config_name(n) or n in LOCKS or
                   n in ('.prettierignore','.editorconfig'))]+nested(m)

def state(m,raw):
    if 'package.json' not in m:
        return dict(dep='missing',version='',lock='no_root',source='',setting='unknown',options='',nested=''),None
    data={n:raw[m[n]] for n in metadata(m)}
    dep,src,mode,cfg=measure({n:b for n,b in data.items() if '/' not in n and config_name(n)})
    v,lock=resolve(dep,data)
    conflict=[]
    for n in nested(m):
        if not n.endswith('/package.json'):conflict.append(n);continue
        try:pkg=json.loads(data[n])
        except ValueError:conflict.append(n);continue
        if 'prettier' in pkg or any('prettier' in pkg.get(k,{}) for k in ('devDependencies','dependencies')):
            conflict.append(n)
    return dict(dep=dep,version=v,lock=lock,source=src,setting=mode,
        options=digest(json.dumps(cfg,sort_keys=True).encode()) if cfg is not None else '',
        nested='|'.join(sorted(conflict))),cfg

def classify(before,after):
    if any(r['lock']=='no_root' for r in (before,after)):return 'no_root'
    if not before['version'] or not after['version']:return 'unverified'
    if not (before['version'].startswith('2.') and after['version'].startswith('3.')):return 'not_transition'
    if before['nested'] or after['nested']:return 'nested_conflict'
    if 'unknown' in (before['setting'],after['setting']):return 'config_unknown'
    if before['setting']=='es5':return 'previous_es5'
    if after['setting']=='es5':return 'new_es5'
    if before['setting']==after['setting']=='unset':return 'both_unset'
    return 'other_value'

def source(n):
    p=PurePosixPath(n.lower())
    return p.suffix in ('.js','.jsx','.tsx','.ts') and not (
      set(p.parts[:-1]) & EXCLUDED or p.name.endswith(('.min.js','.bundle.js','.generated.js','.d.ts','.min.ts'))
      or 'generated' in p.name)

def profile(cache,r):
    k=r['id'];d=path(cache,k)
    maps=[tree(d,x) for x in (r['parent'],r['merge'])]
    ids=[m[n] for m in maps if 'package.json' in m for n in metadata(m)]
    ensure(d,r['repo'],ids)
    raw=read(d,ids)
    (a,ca),(b,cb)=[state(m,raw) for m in maps]
    group=classify(a,b)
    sm=dict(id=k,group=group,**{'old_'+n:v for n,v in a.items()},**{'new_'+n:v for n,v in b.items()})
    ledger=[];inputs=[]
    if group in ('new_es5','previous_es5','both_unset','other_value'):
        candidates=sorted(n for n in maps[0] if source(n))
        oids=[maps[0][n] for n in candidates]
        ensure(d,r['repo'],oids)
        blob=read(d,oids)
        for i,n in enumerate(candidates):
            oid=maps[0][n];data=blob[oid]
            why='size' if not 0<len(data)<=102400 else 'generated_or_encoding' if not allowed(data) else 'used'
            ledger.append(dict(id=k,path=n,old_oid=oid,merged_oid=maps[1].get(n,''),size=len(data),
                              sha256=digest(data),status=why))
            if why=='used':inputs.append((n,data.decode('utf8')))
        (cache/(k+'.json')).write_text(json.dumps(dict(id=k,before=ca,after=cb,
              old=a['version'],new=b['version'],inputs=inputs)),encoding='utf8')
    sm.update(eligible=len(inputs),unchanged=sum(z['status']=='used' and z['old_oid']==z['merged_oid'] for z in ledger))
    return sm,ledger

def main(cache,out):
    rep={r['id']:r['repo'] for r in rows(HERE/'anchors.csv')}
    jobs=[dict(r,repo=rep[r['id']]) for r in rows(HERE/'parents.csv')]
    results=parallel(jobs,lambda r:profile(cache,r))
    if len(results)!=len(jobs):raise RuntimeError('Missing data, retry')
    records,ledgers=zip(*results)
    write(out/'cohort.csv',records)
    write(out/'inputs.csv',[r for l in ledgers for r in l])
    print(Counter(r['group'] for r in records),sum(r['eligible'] for r in records),sum(r['unchanged'] for r in records))

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
