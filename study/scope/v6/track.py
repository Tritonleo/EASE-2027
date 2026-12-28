"""Track the same paths over a 30-day first-parent window. Report changes, not intent."""
from pair6 import HERE,rows,write,ensure,read,metadata,state,parallel,directory,chosen,ACCEPT
from history6 import heads,stamp,utc
from follow import diffs
from objects import tree
from cohort import source
from collections import Counter
from pathlib import Path
import sys,json,subprocess

def group(x):
    if x['error']:return 'error'
    a=x['original']
    if not (x['old_actual']==x['old_def']==x['old_es5']==x['new_es5']==a):return 'other'
    if not (x['old_all']==x['new_all']==x['new_def']):return 'other'
    if a==x['new_all']:return 'control'
    return 'sensitive' if int(x['commas']) else 'other'

def run_format(cache,projects,skip,root=HERE):
    keys=[r['id'] for r in projects if int(r['files'])]
    packets=[]
    for i in (1,2):
        file=cache/f'runs-{i}.json'
        if not skip:
            subprocess.run(['node',str(HERE/'format6.cjs'),str(cache),str(file),*keys],check=True,timeout=1200)
        packets.append(file.read_bytes())
    assert packets[0]==packets[1]
    manifest=[r for r in rows(root/'inputs.csv') if r['status']=='used']
    output=[]
    for r,x in zip(manifest,json.loads(packets[0]),strict=True):
        assert (r['id'],r['path'],r['old_oid'])==(x['id'],x['path'],x['original'])
        output.append(dict(**x,merge=r['merged_oid'],arm=group(x)))
    return output

def sequence(d,r):
    rev=heads(d)
    idx=next(i for i,x in enumerate(rev) if x[1]==r['selected'])
    assert rev[idx][0]==stamp(r['time'])
    selected=[rev[idx]];latest=rev[idx][0]
    for t,h in reversed(rev[:idx]):
        latest=max(latest,t)
        if latest>rev[idx][0]+86400*30:break
        selected.append((latest,h))
    return selected

def changes(d,chain,files):
    delta=diffs(d,chain)
    m=tree(d,chain[0])
    for i,h in enumerate(chain[1:]):
        flags={'source_paths':0,'ignore':0,'build':0}
        for n,(old,new) in delta[h].items():
            assert m.get(n,'')==old
            if new:m[n]=new
            else:m.pop(n,None)
            if source(n):flags['source_paths']+=1
            if n.split('/')[-1] in ('.prettierignore','.editorconfig','.gitignore'):flags['ignore']=1
            if n.startswith(('.github/workflows/','.circleci/','.eslintrc','eslint.config',
                            'tsconfig','.travis','webpack.config','vite.config')):flags['build']=1
        if i==len(chain)-2:assert m==tree(d,h)
        yield ({n:m[n] for n in metadata(m)},{p:m.get(p,'') for p in files},flags)

def tools(meta,raw):
    if 'package.json' not in meta:return {}
    doc=json.loads(raw[meta['package.json']])
    return {k:v for g in ('dependencies','devDependencies') for k,v in doc.get(g,{}).items()
            if k!='prettier' and any(x in k.lower() for x in ('eslint','prettier','babel','webpack','typescript','rollup','vite','ts-node'))}

def without(cfg):return {k:v for k,v in cfg.items() if k!='trailingComma'}

def project(cache,r,files,read_state=state):
    k=r['id'];d=directory(cache,k)
    times=sequence(d,r)
    chain=[r['parent']]+[h for _,h in times]
    maps=list(changes(d,chain,files))
    parent=tree(d,r['parent'])
    m0={n:parent[n] for n in metadata(parent)}
    ids={v for m in [m0]+[m for m,_,_ in maps] for v in m.values()}
    ensure(d,r['repo'],ids);raw=read(d,ids)
    assert all(parent[n]==v['original'] and maps[0][1][n]==v['merge'] for n,v in files.items())
    before,old=read_state(m0,raw)
    last_info=before;last_meta=m0;last_cfg=old
    history=[];out=[];first={};stop='';policy=None;last=None
    for j,((m,src,flags),(t,h)) in enumerate(zip(maps,times,strict=True)):
        info,cfg=read_state(m,raw) if m!=last_meta else (last_info,last_cfg)
        if not j:
            assert info['options']==r['new_options'] and info['version']==r['new_version']
            initial=cfg
        if not info['version']:stop='unresolved'
        elif info['version']!=r['new_version']:stop='version'
        elif info['nested'] or cfg is None:stop='unknown_scope'
        elif without(cfg)!=without(initial):stop='other_style_change'
        elif json.loads(raw[m['package.json']]).get('name')!=r['name']:stop='root_move'
        changed=not stop and info['setting']!=last_info['setting']
        if not stop:
            if j and changed and policy is None and last_info['setting']=='es5' and info['setting'] in ('unset','all'):
                policy=j
            for n,f in files.items():
                if n not in first and src[n]!=f['original']:
                    first[n]=(j,src[n],info['setting'])
            last=src
        history.append(dict(id=k,step=j,commit=h,time=utc(t),elapsed=t-times[0][0],version=info['version'],
                     setting=info['setting'],source=info['source'],changed=int(changed),stop=stop,
                     **flags,tools_changed=int(tools(last_meta,raw)!=tools(m,raw)),
                     scripts_changed=int(json.loads(raw[last_meta['package.json']]).get('scripts')!=
                               (json.loads(raw[m['package.json']]).get('scripts') if 'package.json' in m else None)),
                     paths_changed=sum((maps[j-1][1][n] if j else f['original'])!=src[n] for n,f in files.items())))
        if stop:break
        last_info,last_cfg,last_meta=info,cfg,m
    assert last is not None
    for n,f in files.items():
        j,h,mode=first.get(n,(None,'',''))
        if j is None:kind='censored' if stop else 'no_edit'
        elif not h:kind='missing'
        elif f['error']:kind='unscored'
        elif h==f['new_def'] and f['arm']=='sensitive' and mode in ('unset','all'):kind='exact_default'
        elif h==f['new_actual'] and mode==r['new_setting']:kind='exact_format'
        else:kind='other_edit'
        switch=int(r['group']=='new_es5' and policy is not None and j==policy and kind=='exact_default'
                   and f['merge']==f['new_es5']!=f['new_def'])
        out.append(dict(id=k,path=n,arm=f['arm'],kind=kind,step='' if j is None else j,
                 elapsed='' if j is None else times[j][0]-times[0][0],oid=h,setting=mode,
                 end_oid=last[n] if not stop else '',switch=switch))
    meta=dict(id=k,group=r['group'],observed_steps=len(history)-1,stop=stop,
              state='censored' if stop else 'no_activity' if len(history)==1 else 'observable',
              switch_step='' if policy is None else policy,primary_paths=sum(x['switch'] for x in out))
    print(k,meta['state'],meta['stop'],Counter(x['arm'] for x in out),flush=True)
    return meta,history,out

def main(cache,out,skip=False):
    base={x['id']:x for x in chosen()}
    jobs=[{**base[r['id']],**r} for r in rows(HERE/'cohort.csv') if r['group'] in ACCEPT]
    files=run_format(cache,jobs,skip)
    write(out/'files.csv',files)
    runs=parallel(jobs,lambda r:project(cache,r,{f['path']:f for f in files if f['id']==r['id']}),workers=3)
    assert len(runs)==len(jobs)
    summary,events,edits=zip(*runs)
    write(out/'endpoints.csv',summary)
    write(out/'events.csv',[x for group in events for x in group])
    write(out/'edits.csv',[x for group in edits for x in group])

if __name__=='__main__':main(Path(sys.argv[1]),HERE,'--reuse' in sys.argv)
