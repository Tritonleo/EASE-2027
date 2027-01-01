"""Archive only de-identified traces. Keep temporary paths and third-party code outside Git."""
import json,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collect import V,read,write,sha

def normalize(path):
    raw=path.read_bytes()
    if path.name!='observations.jsonl':return raw
    records=[]
    for line in raw.splitlines():
        row=json.loads(line)
        for key in ['stdout','stderr']:
            for i,msg in enumerate(row[key]):
                for prefix,sep in [(path.parent.as_uri(),'/'),(str(path.parent),'\\')]:
                    msg=re.sub(re.escape(prefix+sep)+r'tmp[\w-]+'+re.escape(sep),'<run>/',msg)
                assert not re.search(r'[A-Za-z]:[/\\]|/home/|/Users/',msg)
                row[key][i]=msg
        records.append((json.dumps(row)+'\n').encode())
    return b''.join(records)

def pack(w,out):
    out.mkdir(exist_ok=False)
    manifest=[]
    for name in ['build.csv','environment.json','observations.jsonl']:
        p,q=w/'one'/name,w/'two'/name
        a,b=normalize(p),normalize(q)
        assert a==b
        diff=sum(x!=y for x,y in zip(p.read_bytes().splitlines(),q.read_bytes().splitlines(),strict=True))
        manifest.append(dict(file=name,first=sha(p.read_bytes()),second=sha(q.read_bytes()),
                             different_lines=diff,normalized1=sha(a),normalized2=sha(b)))
        (out/name).write_bytes(a)
    write(out/'replication.csv',manifest)
    for f in ['down.jsonl','callback.csv','switch.csv','screen.csv']:
        (out/f).write_bytes((w/f).read_bytes())
    tests=[]
    for r in read(V/'sources.csv'):
        if r['ref']!='A' or not re.search(r'(^test/|^packages/cli/test/).+\.test\.ts$',r['path']):continue
        b=(w/'cache'/r['blob']).read_bytes()
        assert sha(b)==r['sha256']
        regex='ajax|installHooks|NetworkConnectionException|getCircleConfigRaw|Gateway error|originalErrorMessage'
        text=b.decode('utf8')
        tests.append(dict(id=r['id'],path=r['path'],blob=r['blob'],lines=len(text.splitlines()),
                          search=regex,direct_hits=len(re.findall(regex,text,re.I))))
    write(out/'test-audit.csv',tests)
    print([x['different_lines'] for x in manifest],[(x['path'],x['direct_hits']) for x in tests])
if __name__=='__main__':pack(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
