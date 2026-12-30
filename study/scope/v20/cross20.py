"""Test cancellation timing and engine behavior independently of the original run."""
from run20 import *
from engines20 import stage
EXTRA=['after_string','after_object']
ENGINES=['deno','node18','node26']
def measure(root,engine,case):
    env={k:v for k,v in os.environ.items() if k.upper()=='SYSTEMROOT'}
    if engine=='deno':
        env.update(DENO_DIR=str(root/'denocache'),DENO_NO_UPDATE_CHECK='1',NO_COLOR='1')
        cmd=[str(root/'engines/deno.exe'),'run','--no-config','--no-lock','--no-prompt','--cached-only',
             '--node-modules-dir=manual','--allow-read='+str(root)]
    else:
        cmd=[shutil.which('node') if engine=='node26' else str(root/'engines/node18.exe'),'--no-global-search-paths']
    out=[]
    for n,order in enumerate([['native','A','S1','H'],['H','S1','A','native']],1):
        for arm in order:
            entry='native' if arm=='native' else 'fetchJSON'
            args=cmd+[str(D/'invoke20.mjs'),entry,case]
            if entry!='native':
                ref='H' if arm=='H' else 'A'
                src=root/'full'/ref/('compile-'+arm)/'dist/utils/fetch.js'
                row,=[x for x in read(D/'build.csv') if x['arm']==arm]
                assert digest(src.read_bytes())==row['target_js']
                args.append(str(src))
            p=subprocess.run(args,cwd=root,env=env,capture_output=True,timeout=25)
            if p.returncode:raise RuntimeError(engine+' '+arm+' '+p.stderr.decode('utf8','replace')[:900])
            lines=p.stdout.decode().splitlines()
            x=json.loads(lines[-1].removeprefix('V20 '))
            assert (x['entry'],x['input'])==(entry,case)
            assert (x.get('deno')=='2.2.12' and not x['alias']) if engine=='deno' else x['node'].startswith('v'+engine[4:]+'.')
            out.append(dict(engine=engine,round=n,arm=arm,**x,stdout=lines[:-1],stderr=p.stderr.decode().splitlines()))
    return out

def summary(records):
    out=[]
    for engine in ENGINES:
        for case in CASES+EXTRA:
            part=[r for r in records if r['engine']==engine and r['input']==case]
            assert len(part)==8
            native,a,s,h=part[:4]
            stable=all(dict(x,round=2)==y for x,y in zip(part[:4],part[4:][::-1]))
            out.append(dict(engine=engine,version=native.get('deno',native['node']),alias=int(a['alias']),
               input=case,stable=int(stable),native=native['callback'],native_type=native['out']['type'],
               native_error=native['out']['name'],native_reason=int(native['out']['sameReason']),
               A=a['callback'],S=s['callback'],H=h['callback'],diverge=int(a['callback']!=s['callback']),
               same_SH=int(s['callback']==h['callback'] and s['out']==h['out'])))
    return out
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    for x in read(D/'engines.csv'):assert stage(root,x['engine'])==x
    with ThreadPoolExecutor(3) as pool:
        parts=list(pool.map(lambda q:measure(root,*q),[(e,c) for e in ENGINES for c in CASES+EXTRA]))
    records=[x for part in parts for x in part]
    groups=summary(records)
    (D/'cross.jsonl').write_bytes(b''.join((json.dumps(x,ensure_ascii=False)+'\n').encode() for x in records))
    write(D/'cross.csv',groups)
    print(len(records),[(x['engine'],x['input']) for x in groups if x['diverge']])
