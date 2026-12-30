"""Keep the original tsconfig, compile one alternative at a time."""
import os,subprocess,shutil
from concurrent.futures import ThreadPoolExecutor
from restore20 import snapshot,TARGET
from frame20 import *

SITES=['fetchJSON','fetchHTML','fetchPOST','fetchDELETE']
def variants(root,data):
    item,=[x for x in read(D/'compare.csv') if x['id']=='D015']
    old,new=json.loads((root/'clauses.json').read_bytes())[item['seq']]
    h=data['H'][TARGET];a=data['A'][TARGET]
    assert len(old)==len(new)==5
    assert h.isascii() and a.isascii()
    result={'A':a,'H':h}
    full=a
    for n,(left,right) in reversed(list(enumerate(zip(old,new)))):
        assert left['binding']=='bare' and right['binding']=='unknown'
        assert left['scope']==right['scope']==(SITES+[''])[n]
        i,j=right['start'],right['end']
        assert a[i:j]==right['text'].encode()
        orig=left['text'].encode()
        assert orig==h[left['start']:left['end']]
        full=full[:i]+orig+full[j:]
        if n==4:continue  # buildPath produces a string, not a request
        k=left['bind']-left['start']
        result['U'+str(n+1)]=a[:i]+orig+a[j:]
        result['S'+str(n+1)]=a[:i]+orig[:k]+b': any'+orig[k:]+a[j:]
    # buildPath also acquired a return annotation, outside every request helper.
    assert full==h.replace(b'props:object = {}) =>',b'props:object = {}):string =>')
    return result

def build(root,data,arm,buf):
    ref='H' if arm=='H' else 'A'
    files=data[ref]
    dest=root/'full'/ref
    cwd=dest/('compile-'+arm)
    cfg=dest/'node_modules/typescript'
    ts=json.loads((cfg/'package.json').read_bytes())['version']
    assert (dest/'.ready').read_text()==digest(files['package-lock.json'])
    for name,value in files.items():
        if not(name.startswith('src/') or name in ('tsconfig.json','package.json')):continue
        p=cwd/name
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_bytes(buf if name==TARGET else value)
    proc=subprocess.run([shutil.which('node'),'--no-global-search-paths',str(cfg/'lib/tsc.js'),
                       '-p','.','--pretty','false'],cwd=cwd,capture_output=True,timeout=120,
                       env={k:v for k,v in os.environ.items() if k.upper()=='SYSTEMROOT'})
    assert not proc.stderr,proc.stderr[:230]
    msgs=proc.stdout.decode().replace(str(root),'<root>').strip().splitlines()
    def summary(ext):
        items=sorted((f.relative_to(cwd).as_posix(),digest(f.read_bytes())) for f in (cwd/'dist').rglob('*'+ext))
        return len(items),digest(json.dumps(items).encode())
    js,js_hash=summary('.js');ds,d_hash=summary('.d.ts')
    out=(cwd/'dist/utils/fetch.js').read_bytes()
    decl=(cwd/'dist/utils/fetch.d.ts').read_bytes()
    (cwd/'dist/package.json').write_text('{"type":"module"}\n',encoding='utf8') # metadata after tsc, for Node ESM
    print(arm,ts,proc.returncode,js,ds,len(msgs),msgs[:2],flush=True)
    return dict(arm=arm,site=SITES[int(arm[1])-1] if len(arm)>1 else '',ts=ts,exit=proc.returncode,
       messages=len(msgs),diagnostics=json.dumps(msgs),source=digest(buf),js_count=js,js=js_hash,target_js=digest(out),
       declaration_count=ds,declarations=d_hash,target_dts=digest(decl),
       tracked_js_lf=int(out.replace(b'\r\n',b'\n')==files['dist/utils/fetch.js'].replace(b'\r\n',b'\n')),
       tracked_dts_lf=int(decl.replace(b'\r\n',b'\n')==files['dist/utils/fetch.d.ts'].replace(b'\r\n',b'\n')))

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    data=snapshot(root)
    inputs=variants(root,data)
    with ThreadPoolExecutor(2) as ex:results=list(ex.map(lambda arm:build(root,data,arm,inputs[arm]),sorted(inputs)))
    write(D/'build.csv',results)
