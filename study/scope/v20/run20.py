"""Independent native / A / S / H processes. Both orders, no inherited credentials."""
from build20 import SITES
from frame20 import *
from concurrent.futures import ThreadPoolExecutor
import os,shutil,subprocess
CASES=['string','object','ok','default','broken']

def run(root,entry,case,arm,n):
    js=shutil.which('node')
    ref='H' if arm=='H' else 'A'
    args=[js,'--no-global-search-paths',str(D/'invoke20.mjs'),entry,case]
    if entry!='native':
        path=root/'full'/ref/('compile-'+arm)/'dist/utils/fetch.js'
        row,=[x for x in read(D/'build.csv') if x['arm']==arm]
        assert row['exit']=='0' and digest(path.read_bytes())==row['target_js']
        args.append(str(path))
    env={k:v for k,v in os.environ.items() if k.upper()=='SYSTEMROOT'}
    p=subprocess.run(args,cwd=root,env=env,capture_output=True,timeout=25)
    if p.returncode:raise RuntimeError(p.stderr.decode('utf8','replace')[:1250])
    lines=p.stdout.decode().splitlines()
    result=json.loads(lines[-1].removeprefix('V20 '))
    assert (result['entry'],result['input'])==(entry,case)
    return dict(round=n,arm=arm,**result,stdout=lines[:-1],stderr=p.stderr.decode().splitlines())

def sequence(root,entry,case):
    order=['native'] if entry=='native' else ['A','S'+str(SITES.index(entry)+1),'H']
    return [run(root,entry,case,arm,n) for n,arms in [(1,order),(2,order[::-1])] for arm in arms]

def compress(records):
    out=[]
    for entry in SITES:
        for case in CASES:
            part=[x for x in records if x['entry']==entry and x['input']==case]
            assert len(part)==6
            for left,right in zip(part[:3],part[3:][::-1]):
                assert dict(left,round=2)==right
            a,s,h=part[:3]
            out.append(dict(entry=entry,input=case,alternative=s['arm'],A=a['callback'],S=s['callback'],H=h['callback'],
                diverge=int(a['callback']!=s['callback']),same_SH=int(s['callback']==h['callback'] and s['out']==h['out']),
                S_reason=int(s['out']['sameReason']),A_value=a['out']['value'],S_value=s['out']['value']))
    return out

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    with ThreadPoolExecutor(3) as ex:
        native=list(ex.map(lambda c:sequence(root,'native',c),CASES))
        for pair in native:print(pair[0]['input'],pair[0]['callback'],pair[0]['out'],flush=True)
        attempts=list(ex.map(lambda job:sequence(root,*job),[(e,c) for e in SITES for c in CASES]))
    records=[x for part in native+attempts for x in part]
    pairs=compress(records)
    (D/'observations.jsonl').write_bytes(b''.join((json.dumps(x,ensure_ascii=False)+'\n').encode() for x in records))
    write(D/'pairs.csv',pairs)
    print('records',len(records),'divergences',sum(x['diverge'] for x in pairs))
