"""Recover *both* blobs and verify patch object prefixes before AST screening."""
from frame20 import *
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import subprocess

def blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def jobs(root):
    samples={x['id']:x for x in read(D/'selected.csv')}
    ranks={x['id']:int(x['review']) for x in read(D/'screen.csv') if x['review']}
    for i,r in enumerate(read(D/'files.csv'),1):
        k=r['id']
        if k not in ranks: continue
        x=samples[k]
        parts=(root/'patch'/(k+'.patch')).read_bytes().decode('utf8','replace')
        head='diff --git a/'+r['old']+' b/'+r['path']+'\n'
        prefix=parts.split(head,1)[1].split('\ndiff --git ',1)[0]
        m=re.search(r'^index ([\da-f]+)\.\.([\da-f]+)',prefix,re.M)
        a,b=m.groups() if m else ('','')
        yield dict(id=k,seq=i,old=r['old'],path=r['path'],before=a,after=b,repo=x['repo'],sha=x['sha'])

def fetch(root,r):
    pair=dict(r,status='',old_count='',new_count='',changed='',js='')
    files=[]
    if not r['before'] or not r['after']:
        return dict(pair,status='no_index'),files
    for which,field,suffix in [('before','old','~1'),('after','path','')]:
        oid=r[which]
        if not oid.strip('0'):
            files.append(None)
            continue
        path=r[field];p=root/'blobs'/(str(r['seq'])+'-'+which)
        assert all(t not in ('..','.','') for t in path.split('/'))
        url=f"https://raw.githubusercontent.com/{r['repo']}/{r['sha']}{suffix}/"+quote(path)
        try:
            data=get(url,p)
            if not blob(data).startswith(oid):return dict(pair,status='blob_mismatch'),[]
            pair[which]=blob(data)
            files.append([path,str(p.resolve())])
        except (OSError,ValueError) as e:return dict(pair,status=error(e)),[]
    return pair,files

def parse(root,results):
    paths=[p for _,files in results for p in files if p]
    parser=root.parent/'v14/node_modules/ts494'
    output=subprocess.check_output(['node','--no-global-search-paths',str(D/'clauses20.cjs'),str(parser)],
        input=json.dumps(paths).encode(),timeout=120)
    it=iter(json.loads(output));details={};table=[]
    for row,files in results:
        table.append(row)
        if row['status']:continue
        left,right=[next(it) if p else dict(items=[],errors=0) for p in files]
        old,new=left['items'],right['items']
        details[row['seq']]=[old,new]
        row.update(old_count=len(old),new_count=len(new))
        if left['errors'] or right['errors']:row.update(status='parse')
        elif len(old)!=len(new) or any(o['scope']!=n['scope'] for o,n in zip(old,new)):
            row.update(status='structure')
        else:
            row.update(status='ordered',changed=sum(o['clause']!=n['clause'] for o,n in zip(old,new)),
                       js=sum(o['out']!=n['out'] for o,n in zip(old,new)))
    assert next(it,None) is None
    (root/'clauses.json').write_text(json.dumps(details,ensure_ascii=False),encoding='utf8')
    write(D/'compare.csv',table)
    target,=[x for x in table if x['id']=='D015']
    left,right=details[target['seq']]
    assert len(left)==len(right)==5
    assert all(x['scope']==y['scope'] and x['binding']=='bare' and y['binding']=='unknown'
               for x,y in zip(left,right))
    write(D/'positions.csv',[dict(site=x['scope'] or 'buildPath',old_line=x['line'],new_line=y['line'],
        old_start=x['start'],old_end=x['end'],old_bind=x['bind'],new_start=y['start'],new_end=y['end'],
        old_text=digest(x['text'].encode()),new_text=digest(y['text'].encode())) for x,y in zip(left,right)])
    print(Counter(r['status'] for r in table))
if __name__=='__main__':
    root=Path(sys.argv[1])
    results=[]
    with ThreadPoolExecutor(7) as pool:
        for i,q in enumerate(pool.map(lambda r:fetch(root,r),jobs(root)),1):
            results.append(q)
            if i%25==0:print(i,flush=True)
    parse(root,results)
