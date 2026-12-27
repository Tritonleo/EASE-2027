"""Do not load customer plugins. Use full commit snapshots and compare exact file bytes."""
import tarfile,io,json,sys,subprocess,re
from collections import Counter
from pathlib import Path
from sample import HERE,rows,get,digest,write
from actions import diff
from verify_actions import FILES

def comma_only(a,b):
    i=0
    for ch in b:
        if i<len(a) and ch==a[i]:i+=1
        elif ch!=',':return False
    return i==len(a) and len(b)>len(a)

def residual(before,merged,expected_digest):
    """Post-hoc inspection only. Undo one changed word, then check the entire output hash."""
    tokens=lambda text:list(re.finditer(r'[A-Za-z_$][A-Za-z0-9_$]*',text))
    left,right=tokens(before),tokens(merged)
    if len(left)!=len(right):return None
    changes=[(a,b) for a,b in zip(left,right) if a.group()!=b.group()]
    if len(changes)!=1:return None
    a,b=changes[0]
    fixed=merged[:b.start()]+a.group()+merged[b.end():]
    if digest(fixed.encode())!=expected_digest:return None
    return (a.group(),b.group(),len(fixed)-len(before) if fixed==before or comma_only(before,fixed) else '')

def sources(cache,root):
    import yaml
    picks={r['id']:r for r in rows(root/'action-frame.csv') if r['id'] in ('A05','A22')}
    endpoints=rows(root/'action-endpoints.csv')
    records=[];traces=[]
    for end in endpoints:
        k=end['id']
        if k not in picks:continue
        p=picks[k]
        setting,manifest=FILES[k]
        changes=diff(cache,p)[1]
        paths=sorted(f for f in changes if f.endswith(('.ts','.tsx')))
        assert len(paths)==(28 if k=='A05' else 15)
        configs={};texts={}
        for side in ('before','after'):
            commit=end[side+'_commit']
            raw=get(f"https://codeload.github.com/{p['repo']}/tar.gz/{commit}",
                    cache/'evidence'/k/commit/'source.tgz')
            with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                assert t.pax_headers['comment']==commit
                index={m.name.partition('/')[2]:m for m in t if m.isfile()}
                def read(f):return t.extractfile(index[f]).read()
                opts=read(setting) if setting in index else None
                assert (digest(opts) if opts is not None else '')==end[side+'_sha256']
                configs[side]=yaml.safe_load(opts) if opts else {}
                assert set(configs[side])<={'trailingComma','bracketSpacing','singleQuote'}
                pkg=json.loads(read(manifest))
                declaration=pkg['devDependencies']['prettier']
                assert 'devDependencies:'+declaration==end[side+'_declaration']
                version=declaration if k=='A05' else json.loads(read('package-lock.json'))[
                    'packages']['node_modules/prettier']['version']
                assert version=={'A05':'3.0.3','A22':'3.1.0'}[k]
                if k=='A22' and side=='after':
                    assert 'prettier' not in pkg and not any(n.split('/')[-1].startswith(
                                      ('.prettierrc','prettier.config.')) for n in index)
                texts[side]={f:read(f).decode('utf8') for f in paths}
                traces.append(dict(id=k,side=side,commit=commit,archive_sha256=digest(raw),
                                manifest=manifest,declaration=declaration,engine=version,files=len(paths)))
        assert configs['before']==dict(**configs['after'],trailingComma='es5')
        for f in paths:
            records.append(dict(id=k,file=f,version=version,original=texts['before'][f],
                         merged=texts['after'][f],**configs))
    (cache/'action-inputs.json').write_text(json.dumps(records),encoding='utf8')
    return records,traces

def run(cache,out):
    prepared,traces=sources(cache,out)
    results=[]
    for i in (1,2):
        f=cache/f'simulation-{i}.json'
        subprocess.run(['node',str(HERE/'simulate.cjs'),str(cache),str(f)],check=True,timeout=180)
        results.append(f.read_bytes())
    assert results[0]==results[1]
    scored=[]
    for r,item in zip(json.loads(results[0]),prepared,strict=True):
        assert r['file']==item['file'] and r['id']==item['id']
        assert digest(item['original'].encode())==r['old'] and digest(item['merged'].encode())==r['actual']
        exact=not r['error'] and r['old']!=r['actual'] and r['old']==r['keep'] and r['actual']==r['drop']==r['all']
        simple=comma_only(item['original'],item['merged'])
        scored.append(dict(id=r['id'],path=r['file'],engine=r['version'],error=r['error'],
            original=r['old'],merged=r['actual'],keep=r.get('keep',''),drop=r.get('drop',''),
            all=r.get('all',''),restore=r.get('restore',''),exact=int(exact),
            restored=int(r.get('restore')==r['old']),only_insert_commas=int(simple),
            extra_commas=len(item['merged'])-len(item['original']) if simple else ''))
    write(out/'intervention.csv',scored)
    # No credit in the primary table, even if one word explains the residual.
    unmatched=[]
    for r,item in zip(scored,prepared,strict=True):
        if r['exact']:continue
        explain=residual(item['original'],item['merged'],r['drop'])
        old,new,n=explain or ('','','')
        unmatched.append(dict(id=r['id'],path=r['path'],old_word=old,new_word=new,
                              undo_matches_drop=int(explain is not None),remaining_commas=n))
    write(out/'residuals.csv',unmatched)
    write(out/'traces.csv',traces)
    for k in ('A05','A22'):
        print(k,Counter((x['exact'],x['restored'],x['only_insert_commas']) for x in scored if x['id']==k),
              sum(int(x['extra_commas'] or 0) for x in scored if x['id']==k))

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
