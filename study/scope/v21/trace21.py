"""Join historical helper calls to simultaneous locks, on each application's first-parent history."""
from collect21 import *
import shutil
from collections import Counter,defaultdict

def stream(d,tip):
    result=git(d,'log','--first-parent','--format=@%H %ct','--raw','--no-abbrev','--diff-merges=first-parent','--no-renames',tip)
    entries=[]
    for line in result.decode('utf8','replace').splitlines():
        if line.startswith('@'):
            ref,when=line[1:].split()
            entries.append((ref,when,[]))
        elif line.startswith(':'):
            attr,path=line.split('\t',1)
            new=attr.split()[3]
            entries[-1][2].append((path,new))
    state={}
    for ref,when,edits in reversed(entries):
        for path,new in edits:
            if not new.strip('0'):state.pop(path,None)
            else:state[path]=new
        yield ref,when,state

def pin(blob):
    lock=json.loads(blob.decode('utf-8-sig'))
    spec=lock.get('packages',{}).get('node_modules/chums-ducks') or lock.get('dependencies',{}).get('chums-ducks') or {}
    for field in ['resolved','version','from']:
        m=re.search(r'(?i)chums-ducks(?:\.git)?#([0-9a-f]{40})',spec.get(field,''))
        if m:return m.group(1).lower()
    return 'unpinned' if spec else 'no_dependency'

def inspect(root,x):
    d=bare(root,x);name=x['repo']
    hits=[r for r in read(D/'hits.csv') if r['repo']==name]
    bufs=objects(d,[r['blob'] for r in hits])
    files=[];pins={}
    for r in hits:
        buf=bufs[r['blob']]
        if r['kind']=='src':
            files.append(dict(repo=name,path=r['path'],blob=r['blob'],source=buf.decode('utf8','replace')))
        elif r['path']=='package-lock.json':
            try:pins[r['blob']]=pin(buf)
            except ValueError:pins[r['blob']]='unparseable'
    groups=defaultdict(list)
    for ref,when,state in stream(d,x['tip']):
        meta=state.get('package.json','')
        lock=state.get('package-lock.json','')
        if meta not in bufs and lock not in bufs:continue
        src=tuple(sorted((p,h) for p,h in state.items() if h in bufs and p not in ('package.json','package-lock.json')))
        key=(pins.get(lock,'no_pin'),src)
        groups[key].append((ref,when,lock))
    return files,groups

def run(root):
    catalog=read(D/'repos.csv')
    source,=[x for x in catalog if x['repo']=='ChumsInc/chums-ducks']
    apps=[x for x in catalog if x['repo']!=source['repo'] and x['repo'] in {r['repo'] for r in read(D/'hits.csv')}]
    inputs=[];histories=[]
    with ThreadPoolExecutor(4) as pool:
        for app,(files,groups) in zip(apps,pool.map(lambda x:inspect(root,x),apps)):
            inputs.extend(files)
            histories.append((app['repo'],groups))
    data=json.loads(subprocess.check_output([shutil.which('node'),str(D/'calls21.cjs'),
        str(root/'run/node_modules/typescript')],input=json.dumps(inputs).encode(),timeout=80))
    (root/'caller-source.json').write_text(json.dumps(inputs),encoding='utf8')
    write(D/'calls.csv',data)
    counter=Counter((x['repo'],x['blob']) for x in data)
    signals=Counter((x['repo'],x['blob']) for x in data if x['options']=='signal')
    versions=[];ds=bare(root,source)
    # Read the fetch implementation *in the locked dist*, regardless of TS source edits.
    available=set(git(ds,'rev-list',source['tip']).decode().splitlines())
    labels=sorted({k[0] for _,groups in histories for k in groups})
    def version(sha):
        row=dict(pin=sha,version='',fetch_js='',fetch_ts='',status='unverified')
        if sha not in available:return row
        m=tree(ds,sha)
        js=m.get('dist/utils/fetch.js','');ts=m.get('src/utils/fetch.ts','')
        oid=m['package.json']
        row.update(version=json.loads(objects(ds,[oid])[oid])['version'],fetch_js=js,fetch_ts=ts,status='verified' if js else 'no_file')
        return row
    with ThreadPoolExecutor(4) as pool:versions=list(pool.map(version,labels))
    write(D/'versions.csv',versions)
    paths=[];snapshots=[]
    for app,groups in histories:
        for (pin_name,src),entries in groups.items():
            sha,t,lk=entries[0]
            hits=[(p,k) for p,k in src if counter[app,k]]
            snapshots.append(dict(repo=app,commit=sha,lock=lk,pin=pin_name,occurrences=len(entries),files=len(hits),
                calls=sum(counter[app,k] for p,k in hits),signals=sum(signals[app,k] for p,k in hits)))
            for path,k in hits:paths.append(dict(repo=app,commit=sha,pin=pin_name,path=path,blob=k))
    write(D/'snapshots.csv',snapshots)
    write(D/'paths.csv',paths)
    print('apps',len(apps),'calls',len(data),Counter(x['options'] for x in data),'snapshots',len(snapshots))
    print(Counter(x['fetch_js'][:9] for x in versions))
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
