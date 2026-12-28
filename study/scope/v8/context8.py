"""Hold compiler and sources fixed, restore just the verified package's public declarations."""
from verifyuse8 import *
import tarfile,io,base64,hashlib

REQUEST='@octokit/request-error'
URL='https://registry.npmjs.org/@octokit/request-error/-/request-error-2.1.0.tgz'

def declarations(cache,d,m):
    oid=m['package-lock.json']
    lock=json.loads(read(d,[oid])[oid])
    meta=lock['packages']['node_modules/'+REQUEST]
    assert meta['version']=='2.1.0' and meta['resolved']==URL
    raw=get(URL,cache/'request.tgz')
    assert 'sha512-'+base64.b64encode(hashlib.sha512(raw).digest()).decode()==meta['integrity']
    result={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
        for n in ('package.json','dist-types/index.d.ts','dist-types/types.d.ts'):
            item=t.getmember('package/'+n)
            assert item.isfile() and item.size<LIMIT
            result['node_modules/'+REQUEST+'/'+n]=t.extractfile(item).read().decode('utf-8-sig')
    return result,meta['integrity']

def context(cache,out):
    records=[];windows=[]
    for prefix in ('','extra-'):
        for r in rows(HERE/(prefix+'history.csv')):
            if r['status']!='ok':continue
            k=r['id']
            d,seq=window(cache,r)
            m=tree(d,r['upgrade']);chain=[h for t,h in seq]
            delta=diffs(d,chain)
            digest_seq=[]
            for t,h in seq:
                apply(m,delta.get(h,{}))
                subset=sorted((n,oid) for n,oid in m.items() if allowed(n) or n in LOCKS)
                digest_seq.append((t,digest(json.dumps(subset).encode())))
            windows.append(dict(id=k,commits=len(seq),fingerprint=digest(json.dumps(digest_seq).encode())))
            if k not in ('P016','P076'):continue
            for phase in ('parent','upgrade'):
                m=tree(d,r[phase])
                src,omitted=read_files(d,r,m)
                assert not omitted
                arms=[('original',{},'')]
                if k=='P076':
                    additions,sri=declarations(cache,d,m)
                    arms.append(('with_types',additions,sri))
                for label,extra,sri in arms:
                    res=node(cache,r['new_ts'],{**src,**extra})
                    issues=[x['path']+'@'+p for x in flatten(res) for p in x['d2571']]
                    assert res['strict'] and res['local']=='unset' and not res['configErrors']
                    records.append(dict(id=k,phase=phase,sha=r[phase],ts=r['new_ts'],condition=label,
                        compiled=len(res['files']),unresolved=metrics(res)['unresolved'],sites=len(issues),
                        locations='|'.join(issues),integrity=sri))
            print(k,'finished',flush=True)
    write(out/'context.csv',records)
    write(out/'fingerprints.csv',windows)

if __name__=='__main__':
    context(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
