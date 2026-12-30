"""Screen historical object content, never contact a business endpoint."""
from collect21 import *
from collections import Counter
SRC=re.compile(r'\.(?:[cm]?[jt]sx?|vue|svelte)$',re.I)
META=re.compile(r'(^|/)(?:package(?:-lock)?\.json|yarn\.lock|pnpm-lock\.yaml|npm-shrinkwrap\.json)$')
CALL=re.compile(rb'\b(?:fetchJSON|fetchHTML|fetchPOST|fetchDELETE)\b')
ABORT=re.compile(rb'\b(?:AbortController|AbortSignal|signal|abort)\b')
def index(root,x):
    d=bare(root,x);paths={}
    if x['tip']:
        for line in git(d,'rev-list','--objects',x['tip']).decode('utf8','replace').splitlines():
            oid,_,name=line.partition(' ')
            if META.search(name) or SRC.search(name):
                paths[oid]=name
    keys=sorted(paths)
    content={};found=[];large=0;total=0
    if keys:
        info=git(d,'cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)',send=('\n'.join(keys)+'\n').encode()).decode().splitlines()
        for line in info:
            oid,kind,size=line.split()
            if kind!='blob':continue
            if int(size)>5*1024*1024:large+=1;continue
            content[oid]=paths[oid]
        keys=list(content)
        for offset in range(0,len(keys),80):
            for oid,buf in objects(d,keys[offset:offset+80]).items():
                path=content[oid];meta=META.search(path)
                package=int(b'chums-ducks' in buf.lower())
                helper=int(bool(CALL.search(buf)) and not meta)
                signal=int(bool(ABORT.search(buf)) and not meta)
                if package or helper or signal:
                    found.append(dict(repo=x['repo'],path=path,blob=oid,kind='meta' if meta else 'src',
                                  package=package,helper=helper,signal=signal))
    result=dict(repo=x['repo'],read=len(content),large=large,metadata=sum(r['package'] for r in found if r['kind']=='meta'),
        source=sum(r['package'] for r in found if r['kind']=='src'),helpers=sum(r['helper'] for r in found),
        signals=sum(r['signal'] for r in found),both=sum(r['helper']*r['signal'] for r in found))
    return result,found
if __name__=='__main__':
    root=Path(sys.argv[1]);out=[];items=[]
    with ThreadPoolExecutor(4) as pool:
        for report,found in pool.map(lambda x:index(root,x),read(D/'repos.csv')):
            out.append(report);items.extend(found)
            if len(out)%10==0:print(len(out),flush=True)
    write(D/'scan.csv',out)
    (root/'index.json').write_text(json.dumps(items),encoding='utf8')
    write(D/'hits.csv',[x for x in items if x['package']])
    print('counts',sum(x['read'] for x in out),len(items))
