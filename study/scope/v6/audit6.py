"""Check exact Git edits and CLI change detection without writing customer paths on disk."""
from registry import HERE,write,rows,digest
from history6 import directory,ensure,read
from intervention import comma_only
from literal import B
from pathlib import Path
import tempfile,json,shutil,subprocess,sys,os,re

def edits(cache,k,root,table):
    repo=next(r['repo'] for r in rows(HERE/'selected.csv') if r['id']==k)
    day=1 if k=='N13' else 0
    edit={r['path']:r for r in rows(root/'edits.csv') if r['id']==k and r['step']==str(day)}
    d=directory(cache,k)
    ids={oid for r in table if r['path'] in edit for oid in (r['original'],edit[r['path']]['oid'])}
    ensure(d,repo,ids)
    doc=read(d,ids)
    result=[]
    for r in table:
        if r['path'] not in edit:continue
        event=edit[r['path']]
        x=doc[r['original']].decode();z=doc[event['oid']].decode()
        simple=comma_only(x,z)
        result.append(dict(id=k,step=day,path=r['path'],arm=r['arm'],before_sha256=digest(x.encode()),
               after_sha256=digest(z.encode()),only_insert=int(simple),extra=len(z)-len(x) if simple else '',
               match_current=int(r['new_actual']==event['oid']),match_default=int(r['new_def']==event['oid'])))
    return result

def cli(cache,k,table):
    packet=json.loads((cache/(k+'.json')).read_bytes())
    rows_out=[]
    with tempfile.TemporaryDirectory() as temp:
        cwd=Path(temp);names=[]
        for i,((p,text),r) in enumerate(zip(packet['inputs'],table,strict=True)):
            assert p==r['path'] and Path(p).suffix in ('.js','.ts')
            name=f'f{i:04d}'+Path(p).suffix
            names.append(name)
            (cwd/name).write_bytes(text.encode())
        (cwd/'ignore').write_bytes(b'')
        for phase,opts,key in [('old',packet['before'],'old_actual'),
             ('new',dict(packet['after'],trailingComma='es5'),'new_es5'),
             ('new',{x:v for x,v in packet['after'].items() if x!='trailingComma'},'new_def')]:
            version=packet[phase]
            root=cache.resolve()/'node_modules'/('fmt-'+version.replace('.','-'))
            pkg=json.loads((root/'package.json').read_bytes())
            assert pkg['version']==version
            (cwd/'opts.json').write_text(json.dumps(opts),encoding='utf8')
            env={n:v for n,v in os.environ.items() if n.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP')}
            env.update(HOME=temp,USERPROFILE=temp,NO_COLOR='1')
            proc=subprocess.run([shutil.which('node'),str(root/pkg['bin']),'--no-editorconfig',
              '--config','opts.json','--ignore-path','ignore','--list-different','--parser',
              'babel' if k=='N03' else 'typescript',*names],cwd=cwd,env=env,capture_output=True,timeout=360)
            if proc.returncode not in (0,1):raise RuntimeError('CLI failed: '+k+' '+key)
            altered=set(proc.stdout.decode().splitlines())
            assert altered<=set(names) and bool(altered)==bool(proc.returncode)
            predicted={p for p,x in zip(names,table) if x[key]!=x['original']}
            rows_out.append(dict(id=k,arm=key,version=version,count=len(table),cli_changed=len(altered),
                                 api_changed=len(predicted),disagreements=len(predicted^altered)))
    return rows_out

def main(cache,out):
    report=[];raw=[]
    for k,root in [('N13',HERE),('N03',B)]:
        table=[r for r in rows(root/'files.csv') if r['id']==k]
        raw.extend(edits(cache,k,root,table))
        report.extend(cli(cache if k=='N13' else cache/'b',k,table))
    write(out/'checked-edits.csv',raw)
    write(out/'cli.csv',report)
    print(report)

if __name__=='__main__':main(Path(sys.argv[1]),HERE)
