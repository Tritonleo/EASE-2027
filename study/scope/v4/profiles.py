"""Restricted root-config simulation. No customer executable, package hook, plugin or config code."""
from pathlib import Path
import json,sys,re
from sample import HERE,rows,write,digest
from trees import snapshot,language,rank

ALLOWED=set('printWidth tabWidth useTabs semi singleQuote quoteProps jsxSingleQuote trailingComma bracketSpacing bracketSameLine arrowParens proseWrap htmlWhitespaceSensitivity endOfLine singleAttributePerLine'.split())
MODES={'es5','none','all'}
def measure(root):
    options=None
    try:
        pkg=json.loads(root.get('package.json',b'{}'))
    except ValueError:
        return '','manifest_error','unknown',None
    versions=[pkg.get(x,{}).get('prettier') for x in ('dependencies','devDependencies') if 'prettier' in pkg.get(x,{})]
    dep=versions[0] if len(versions)==1 else 'missing' if not versions else 'multiple'
    source=[f for f in root if f!='package.json']+(['package.json'] if 'prettier' in pkg else [])
    try:
        if len(source)>1: raise ValueError('overlap')
        if not source: cfg={}
        else:
            name=source[0]
            if name=='package.json': cfg=pkg['prettier']
            elif name in ('.prettierrc','.prettierrc.json','.prettierrc.yml','.prettierrc.yaml'):
                try:
                    cfg=json.loads(root[name])
                except ValueError:
                    import yaml
                    try: cfg=yaml.safe_load(root[name])
                    except yaml.YAMLError: raise ValueError('not_static')
            else: raise ValueError('external_format')
        if isinstance(cfg,str): raise ValueError('shared')
        if not isinstance(cfg,dict): raise ValueError('not_object')
        for key in ['plugins','overrides','parser']:
            if key in cfg: raise ValueError(key)
        if set(cfg)-ALLOWED or any(type(v) not in (bool,str,int) for v in cfg.values()):
            raise ValueError('unknown_option')
        if 'trailingComma' in cfg and cfg['trailingComma'] not in MODES: raise ValueError('bad_value')
        if any('--trailing-comma' in str(v) for v in pkg.get('scripts',{}).values()): raise ValueError('cli_override')
        options=cfg
        status=source[0] if source else 'absent'
    except ValueError as ex: status=str(ex)
    return dep,status,options.get('trailingComma','unset') if options is not None else 'unknown',options

def profile(cache,pair,side):
    mode,sha,root,sources=snapshot(cache,pair,side)
    dep,status,value,options=measure(root)
    expected='2.8.8' if side=='base' else '3.0.0'
    version_ok=dep in (expected,'^'+expected,'~'+expected)
    js={name:raw for name,raw in sources.items() if language(name)=='js'}
    reason='version' if not version_ok else 'config' if options is None else 'included'
    row=dict(id=pair['id'],side=side,dependency=dep,version_ok=int(version_ok),config=status,
          value=value,js_files=len(js),status=reason,
          options_sha256=digest(json.dumps(options,sort_keys=True).encode()) if options is not None else '')
    return row,options,js

def probes():
    line=', '.join('collectionOfParametersForSectionNumber'+str(i) for i in range(6))
    return {'call':f'submit({line});\n','function':f'function submit({line}) {{ return true; }}\n',
            'short':'submit(1, 2);\n','object':'const result = {\n  first: 1,\n  second: 2\n};\n'}

def prepare(cache,out,side='base'):
    tree={x['id']:x for x in rows(out/(side+'-trees.csv'))}
    table=[];manifest=[];data=[]
    for pair in rows(HERE/'pairs.csv'):
        pid=pair['id']
        if tree[pid]['state'].startswith('missing_'):
            table.append(dict(id=pid,side=side,dependency='',version_ok=0,config='missing_archive',
                value='unknown',js_files=0,status='missing',options_sha256=''))
            continue
        r,options,sources=profile(cache,pair,side)
        table.append(r)
        if side!='base' or r['status']!='included': continue
        for kind,source in [('probe',probes()),('client',sources)]:
            for pos,(name,raw) in enumerate(source.items(),1):
                key=pid+'-'+(name if kind=='probe' else f'j{pos:02}')
                b=raw if kind=='client' else raw.encode()
                manifest.append(dict(id=pid,key=key,kind=kind,rank=pos,path=name,size=len(b),
                                     source_sha256=digest(b)))
                data.append(dict(key=key,config=options,text=b.decode('utf8')))
    write(out/(side+'-profiles.csv'),table)
    if side=='base':
        write(out/'inputs.csv',manifest)
        (cache/'data.json').write_text(json.dumps(data),encoding='utf8')
    return table

if __name__=='__main__':
    for r in prepare(Path(sys.argv[1]),Path(sys.argv[3]) if len(sys.argv)>3 else HERE,sys.argv[2]):
        print(r['id'],r['dependency'],r['config'],r['value'],r['js_files'],r['status'])
