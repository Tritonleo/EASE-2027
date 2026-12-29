"""Read both historical compiler versions for the supplemental replay."""
from paired13 import *
from trail8 import evaluate as locked,tracked

def pnpm(doc,spec):
    # Support only these two single-root layouts. Never pick a transitive version.
    roots=re.findall(r'^devDependencies:\n((?:[ \t].*\n)*)',doc,re.M)
    if len(roots)!=1 or re.search(r'^importers:',doc,re.M):return ''
    if doc.startswith('lockfileVersion: 5.4\n'):
        entries=re.findall(r'^  typescript: (\d+\.\d+\.\d+)$',roots[0],re.M)
        headers=re.findall(r'^specifiers:\n((?:[ \t].*\n)*)',doc,re.M)
        if len(headers)!=1 or re.findall(r'^  typescript: (\S+)$',headers[0],re.M)!=[spec]:return ''
    elif doc.startswith("lockfileVersion: '6.0'\n"):
        entries=re.findall(r'^  typescript:\n    specifier: '+re.escape(spec)+r'\n    version: (\d+\.\d+\.\d+)$',roots[0],re.M)
    else:return ''
    if len(entries)!=1 or spec!='^'+entries[0]:return ''
    return entries[0]

def sri(name,doc,v):
    if name=='yarn.lock':
        parts=[p for p in re.split(r'\n(?=\S)',doc) if p.lstrip('"').startswith('typescript@')
               and re.search(r'^  version "'+re.escape(v)+'"$',p,re.M)]
        return {x for p in parts for x in re.findall(r'^  integrity (sha512-\S+)$',p,re.M)}
    if name=='pnpm-lock.yaml':
        return set(re.findall(r'^  /typescript[/@]'+re.escape(v)+r':\n    resolution: \{integrity: (sha512-[^}]+)\}',doc,re.M))
    obj=json.loads(doc)
    dep=obj['packages']['node_modules/typescript'] if 'packages' in obj else obj['dependencies']['typescript']
    return {dep['integrity']} if dep['version']==v else set()

def pins(cache,r,revisions):
    d=repository(cache,r)
    manifests={h:tracked(tree(d,h)) for h in revisions}
    oids={oid for m in manifests.values() for oid in m.values()}
    ensure(d,r['repo'],oids)
    blobs=read(d,oids)
    result=[]
    for h,m in manifests.items():
        version,why=locked(m,blobs)
        files=sorted(set(m)&set(LOCKS))
        integrity=''
        if len(files)==1:
            doc=blobs[m[files[0]]].decode('utf-8-sig').replace('\r\n','\n')
            if why=='unsupported_lock' and files[0]=='pnpm-lock.yaml':
                spec=json.loads(blobs[m['package.json']])['devDependencies']['typescript']
                version=pnpm(doc,spec)
                if version:why='ok'
            if version:
                expected=sri(files[0],doc,version)
                installed=json.loads((V13/'package-lock.json').read_text(encoding='utf8'))['packages']
                hashes={p['integrity'] for n,p in installed.items() if n and p['version']==version}
                if len(hashes)==1 and hashes==expected:integrity=hashes.pop()
                else:why='unverified'
        result.append(dict(id=r['id'],sha=h,upgrade_ts=r['new_ts'],ts=version,status=why,
                 manifest=m.get('package.json',''),lock='|'.join(files),oid='|'.join(m[k] for k in files),integrity=integrity))
    return result

def locks(cache,out):
    hist=histories(out)
    jobs=defaultdict(set)
    for e in reviews(out):
        if e['decision']=='edit':jobs[e['id']].update([e['previous'],e['sha']])
    work=[hist[k] for k in jobs]
    def one(r):return pins(cache,r,sorted(jobs[r['id']]))
    data=checked(work,lambda r:guarded(one,r),4)
    write(out/'locks.csv',[x for group in data for x in group])

if __name__=='__main__':locks(Path(sys.argv[1]),V13)
