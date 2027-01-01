"""Derive candidate screening decisions solely from visible evidence."""
from pathlib import Path
import csv,sys,json,hashlib,io
V=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(data):
    buf=io.StringIO(newline='')
    writer=csv.DictWriter(buf,fieldnames=list(data[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
    return buf.getvalue().encode()
def forecast(base):
    builds={x['key']:x for x in read(base/'build.csv')}
    runs=[json.loads(x) for x in (base/'visible.jsonl').read_bytes().splitlines()]
    mid=len(runs)//2
    assert all(dict(r,repeat=2)==s for r,s in zip(runs[:mid],reversed(runs[mid:]),strict=True))
    by={r['key']:r['rows'] for r in runs[:mid]}
    data=[]
    for k,b in builds.items():
        if b['arm']=='U':continue
        key=k[:-1]
        a,u=by[key+'A'],by[key+'S']
        assert builds[key+'S']['js']==builds[key+'U']['js']==builds[key+'T']['js']
        doc,empty,index,syntax,filt=obs=by[k]
        assert [x['id'] for x in obs]==['doc','empty','index','syntax','filter']
        # A failure never violates a successful return type by itself.
        types=any(r['phase']=='done' and (not isinstance(r['type'],str) or
                  not isinstance(r['result'],(dict,list))) for r in obs)
        direct=doc['phase']!='done'
        user={'_type':'user','name':'Michael'}
        rules=[direct or doc.get('result')!=[{'name':'Michael'}],
               empty.get('result')!=[],index.get('result')!=user,
               syntax.get('error',{}).get('name')!='GroqSyntaxError',filt.get('result')!=[user]]
        branch=lambda xs:[r['phase']=='done' for r in xs]
        data.append(dict(key=k,ts=b['ts'],target=b['target'],arm=b['arm'],js=b['js'],
                         success_type=int(types),deviate_A=int(obs!=a),deviate_U=int(obs!=u),
                         branch_diff=int(branch(a)!=branch(u)),endpoint_diff=int(a!=u),
                         example=int(direct),contract=int(any(rules)),
                         broken='|'.join(o['id'] for o,f in zip(obs,rules) if f)))
    return dump(data)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    b=Path(sys.argv[1])
    target=b/'predictions.csv'
    result=forecast(b)
    with target.open('xb') as stream:stream.write(result)
    print('Predictions',sha(target))
