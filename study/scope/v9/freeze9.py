"""Apply the pre-score review decisions and fingerprint the complete observation windows."""
from admission9 import *

def decide(out):
    rules=rows(ROOT/'review.csv');applied=set()
    for prefix in ('','recovered-'):
        selected=[];seen_a=set();seen_b=set()
        for x in rows(ROOT/(prefix+'admission.csv')):
            k=x['id'];state=x['status']
            if state=='review':
                matches=[i for i,r in enumerate(rules) if k==r['id'] and x['step']==r['step'] and r['line'] in ('*',x['line'])]
                assert len(matches)==1
                applied.add(matches[0])
                state=rules[matches[0]]['status']
            if state!='include':continue
            a=int(x['declaration']) and k not in seen_a
            b=int(x['read']) and k not in seen_b
            if a:seen_a.add(k)
            if b:seen_b.add(k)
            selected.append(dict(**x,first_A=int(a),first_B=int(b)))
        dump(out,prefix+'frozen',selected,['id','step','path','order','first_A','first_B'])
        print(prefix,len(selected),len(seen_a),len(seen_b))
    assert applied==set(range(len(rules)))

def identify(cache,out):
    seen={};result=[]
    for prefix in ('','recovered-'):
        for r in tracks(prefix):
            d,seq=window(cache,r)
            timeline=[]
            for i,_,h,m,delta in project(cache,r):
                stamp0=seq[i][0] if i>=0 else 0
                subset=sorted((n,v) for n,v in m.items() if allowed(n) or n in LOCKS)
                timeline.append([stamp0,digest(json.dumps(subset).encode())])
            tag=digest(json.dumps(timeline).encode())
            original=seen.setdefault(tag,r['id'])
            result.append(dict(id=r['id'],group=prefix or 'new',steps=r['steps'],fingerprint=tag,representative=original))
            print(r['id'],original,flush=True)
    write(out/'fingerprints.csv',result)

if __name__=='__main__':
    decide(ROOT)
    identify(Path(sys.argv[1]),ROOT)
