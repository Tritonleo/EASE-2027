"""Screen actual diff hunks, without executing third-party code."""
from frame20 import *
from concurrent.futures import ThreadPoolExecutor

def parse(text):
    for part in re.split(r'^diff --git ',text,flags=re.M)[1:]:
        lines=part.splitlines()
        m=re.fullmatch(r'a/(.+) b/(.+)',lines[0])
        if not m:continue
        old,path=m.groups()
        if not any(p.endswith(('.ts','.tsx')) and not p.endswith('.d.ts') for p in (old,path)):continue
        hunk=False;body=[];edits=[]
        for line in lines[1:]:
            if line.startswith('@@ '):hunk=True;continue
            if not hunk:continue
            if line.startswith((' ','+','-')):body.append(line[1:])
            if line.startswith(('+','-')):edits.append(line[1:])
        alltext='\n'.join(body);delta='\n'.join(edits)
        words=sorted(set(re.findall(r'\b(return|throw|instanceof|reject|resolve)\b',delta)))
        yield dict(old=old,path=path,has_catch=int(bool(re.search(r'\bcatch\b',alltext))),tokens='|'.join(words),lines=len(edits))

def patch(root,r):
    k=r['id'];url=f"https://github.com/{r['repo']}/commit/{r['sha']}.patch"
    row=dict(id=k,status='',sha256='',files=0,priority='',review='')
    try:
        raw=get(url,root/'patch'/(k+'.patch'))
        row['sha256']=digest(raw)
        text=raw.decode('utf8','replace')
        shas=re.findall(r'^From ([a-f0-9]{40}) Mon Sep ',text,re.M)
        if shas!=[r['sha']]:
            row['status']='multiple' if len(shas)>1 else 'unverified'
            return row,[]
        files=[dict(id=k,**x) for x in parse(text)]
        row['files']=len(files)
        keep=[f for f in files if f['has_catch'] or f['tokens']]
        row['status']='eligible' if keep else ('no_terms' if files else 'no_ts')
        if keep:row['priority']=1 if any(f['has_catch'] and f['tokens'] for f in keep) else 2
        return row,keep
    except (OSError,ValueError) as e:
        row['status']=error(e)
        return row,[]

def order(data):
    seq=sorted([x for x in data if x['status']=='eligible'],key=lambda x:(int(x['priority']),x['id']))
    for n,x in enumerate(seq[:30],1):x['review']=n
    return seq[:30]

if __name__=='__main__':
    root=Path(sys.argv[1]);data=[];paths=[]
    with ThreadPoolExecutor(5) as pool:
        for row,files in pool.map(lambda r:patch(root,r),read(D/'selected.csv')):
            data.append(row);paths.extend(files)
            if len(data)%20==0:print(len(data),Counter(x['status'] for x in data),flush=True)
    review=order(data)
    write(D/'screen.csv',data)
    if paths:write(D/'files.csv',paths)
    print('review',[(r['id'],r['priority']) for r in review])
