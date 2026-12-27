"""Fresh CLI processes on copies of the selected P18 texts. No project npm scripts."""
import os,json,sys,tarfile,subprocess,shutil,tempfile
from pathlib import Path
from sample import HERE,rows,write,digest
from profiles import profile

def main(cache,out):
    pair,=[r for r in rows(HERE/'pairs.csv') if r['id']=='P18']
    r,config,sources=profile(cache,pair,'base')
    assert r['value']=='es5' and len(sources)==15
    with tarfile.open(cache/'snapshots'/'P18'/pair['base']/'repo.tgz') as arc:
        index={m.name.partition('/')[2]:m for m in arc if m.isfile()}
        ignore=arc.extractfile(index['.prettierignore']).read()
        assert ignore.decode().splitlines()==['out','node_modules','build']
        assert all('/.prettierrc' not in n and '/prettier.config.' not in n for n in index)
    node=shutil.which('node')
    assert node
    results=[]
    for alias in ['old','new']:
        engine=(cache/'node_modules'/(alias+'-prettier')).resolve()
        package=json.loads((engine/'package.json').read_bytes())
        exe=engine/package['bin']
        assert exe.is_file() and package['version']==('2.8.8' if alias=='old' else '3.0.0')
        with tempfile.TemporaryDirectory() as d:
            tmp=Path(d)
            for n,b in sources.items():
                f=(tmp/n).resolve()
                assert f.is_relative_to(tmp) and f.suffix=='.js'
                f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes(b)
            (tmp/'.prettierignore').write_bytes(ignore)
            for status in ('keep','drop','restore'):
                cfg=dict(config)
                if status=='drop': del cfg['trailingComma']
                (tmp/'.prettierrc.json').write_text(json.dumps(cfg),encoding='utf8')
                env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','TEMP','TMP','PATH','WINDIR')}
                env.update(HOME=d,USERPROFILE=d,NO_COLOR='1')
                p=subprocess.run([node,str(exe),'--config','.prettierrc.json','--no-editorconfig',
                                  '--list-different',*sorted(sources)],env=env,cwd=tmp,
                                  capture_output=True,timeout=60)
                if p.returncode not in [0,1] or p.stderr:raise RuntimeError(p.stderr[-320:])
                affected=sorted(x.replace('\\','/') for x in p.stdout.decode().splitlines() if x)
                assert set(affected)<=sources.keys() and bool(p.returncode)==bool(affected)
                assert all((tmp/n).read_bytes()==b for n,b in sources.items())
                results.append(dict(id='P18',version=package['version'],state=status,n=len(sources),
                               different=len(affected),paths='|'.join(affected),exit=p.returncode))
    write(out/'cli.csv',results)
    for r in results:print(r['version'],r['state'],r['different'],r['paths'])

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
