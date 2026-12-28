"""Compare permitted parent blobs against earlier studies, not subsequent activity."""
from cohort10 import *

def fp(m):
    pairs=sorted((n,h) for n,h in m.items() if allowed(n) or n in LOCKS)
    return digest(json.dumps(pairs).encode())

def previous(cache,out):
    data=[]
    for root,prefixes in [(V8,('','extra-')),(ROOT,('','recovered-'))]:
        for p in prefixes:
            for x in rows(root/(p+'history.csv')):
                if not x['parent']:continue
                d=cache.parent/root.name/'window'/(x['id']+'.git')
                data.append(dict(version=root.name,id=x['id'],parent=x['parent'],fingerprint=fp(tree(d,x['parent']))))
    write(out/'prior.csv',data)

def identify(cache,out):
    seen={}
    for r in rows(V10/'prior.csv'):seen.setdefault(r['fingerprint'],r['id'])
    data=[]
    for r in rows(out/'history.csv'):
        if r['status']!='ok':continue
        d=bare(cache,r['id'],'window')
        key=fp(tree(d,r['parent']))
        data.append(dict(id=r['id'],parent=r['parent'],fingerprint=key,representative=seen.setdefault(key,r['id'])))
    dump(out,'identity',data,['id','parent','fingerprint','representative'])

def projects(out):
    keep={r['id'] for r in rows(out/'identity.csv') if r['representative']==r['id']}
    return [r for r in rows(out/'history.csv') if r['id'] in keep]

if __name__=='__main__':
    (previous if 'prior' in sys.argv[2:] else identify)(Path(sys.argv[1]),V10)
