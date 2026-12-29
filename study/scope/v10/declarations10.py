"""Recover old-lock direct declaration packages without checkout or executing hooks."""
from forecast10 import *
import base64,tarfile,io,hashlib,tempfile

def package(spec):
    return '/'.join(spec.split('/')[:2 if spec.startswith('@') else 1])

def resolve(name,text,pkg):
    if name=='yarn.lock':
        hits=set()
        for entry in re.split(r'\n(?=\S)',text):
            if not entry.lstrip('"').startswith(pkg+'@'):continue
            v=re.search(r'^\s+version "([\d.]+)"',entry,re.M)
            sri=re.search(r'^\s+integrity (sha512-\S+)',entry,re.M)
            if v and sri:hits.add((v[1],sri[1]))
        if len(hits)!=1:return None
        ver,integrity=hits.pop()
    else:
        body=json.loads(text)
        item=(body.get('packages',{}).get('node_modules/'+pkg) or body.get('dependencies',{}).get(pkg,{}))
        ver,integrity=item.get('version',''),item.get('integrity','')
    if not re.fullmatch(r'\d+\.\d+\.\d+',ver) or not integrity.startswith('sha512-'):return None
    return ver,integrity

def verified_tarball(cache,url,sri):
    path=cache/'npm'/(digest(url.encode())+'.tgz')
    def valid(blob):
        return 'sha512-'+base64.b64encode(hashlib.sha512(blob).digest()).decode()==sri
    if path.exists():
        blob=path.read_bytes()
        if valid(blob):return blob
    path.parent.mkdir(parents=True,exist_ok=True)
    for _ in range(2):
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            tmp=Path(folder)/'package.tgz'
            blob=get(url,tmp)
            if valid(blob):
                tmp.replace(path)
                return blob
    raise ValueError('archive differs from old lock: '+url)

def types(cache,pkg,ver,sri):
    assert re.fullmatch(r'(?:@[\w-]+/)?[\w.-]+',pkg) and '..' not in pkg
    name=pkg.split('/')[-1]+'-'+ver+'.tgz'
    url='https://registry.npmjs.org/'+pkg+'/-/'+name
    blob=verified_tarball(cache,url,sri)
    files={};size=0
    with tarfile.open(fileobj=io.BytesIO(blob),mode='r:gz') as t:
        for m in t:
            if not m.isfile():continue
            folder,sep,n=m.name.partition('/')
            # Historical DefinitelyTyped tarballs may prefix entries with e.g. "node v14.17/".
            base=re.sub(r' v\d+(?:\.\d+){0,2}$','',folder)
            if not sep or (folder!='package' and pkg!='@types/'+base):continue
            if not n.endswith('.d.ts') and n!='package.json':continue
            assert posixpath.normpath(n)==n and not n.startswith('/') and '..' not in n.split('/') and '\\' not in n
            size+=m.size
            assert size<20000000
            files['node_modules/'+pkg+'/'+n]=t.extractfile(m).read().decode('utf-8-sig')
    manifest=json.loads(files['node_modules/'+pkg+'/package.json'])
    assert manifest['name']==pkg and manifest['version']==ver
    return files

def packages(cache,r,forecast):
    packages=sorted({package(part) for x in forecast for part in x['unresolved_imports'].split('|') if part})
    if not packages:return [],forecast
    d=bare(cache,r['id'],'window')
    m=tree(d,r['parent'])
    lock,=set(m)&set(LOCKS)
    raw=read(d,[m[lock],m['package.json']])
    own=json.loads(raw[m['package.json']])['name']
    text=raw[m[lock]].decode('utf-8-sig')
    extra={};audit=[]
    for pkg in packages:
        pin=resolve(lock,text,pkg)
        additions={}
        if pkg==own:state='self'
        elif not pin:state='no_unique_pin'
        else:
            additions=types(cache,pkg,*pin)
            state='restored' if len(additions)>1 else 'no_declarations'
            extra.update(additions)
        audit.append(dict(id=r['id'],package=pkg,lock=m[lock],version=pin[0] if pin else '',
            integrity=pin[1] if pin else '',state=state,dts=max(0,len(additions)-1)))
    _,after=score_parent(cache,r,extra)
    return audit,after

def restored(cache,out):
    f=rows(out/'forecast.csv')
    work=projects(out)
    data=checked(work,lambda r:packages(cache,r,[x for x in f if x['id']==r['id']]),3)
    write(out/'packages.csv',[x for a,b in data for x in a])
    predicted=[]
    for x,y in zip(f,[x for a,b in data for x in b],strict=True):
        assert all(str(x[k])==str(y[k]) for k in ('id','parent','path','order','line','signature','uses'))
        predicted.append(dict(id=x['id'],path=x['path'],order=x['order'],line=x['line'],raw=x['S'],
            restored=y['S'],strict_codes=y['strict_codes'],global_codes=y['global_codes'],
            unresolved=y['unresolved_imports'],file_unresolved=y['file_unresolved'],
            definite='' if y['unresolved_imports'] else y['S']))
    write(out/'restored.csv',predicted)

if __name__=='__main__':restored(Path(sys.argv[1]),V10)
