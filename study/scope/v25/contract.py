"""Read the archived first-parent history and prior caller tables. No lazy fetch."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import io
import json
import os
import re
import subprocess
import sys

V=Path(__file__).resolve().parent
V21=V.parent/'v21'
N='ChumsInc/chums-ducks'
PATH='src/utils/fetch.ts'
A='cf29bf93102dc745ba4ed885abafbe64b99db50d'
H='d603cd38bcd89e14417f3d2abe967bf36d449d04'
CHANGE='8c8c8edbdc837d2bb0c9c87e73971e63e9c63701'
REF='c87ace00e010a2730508a968672613e41c046e9b'


def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def save(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def git(repo,*args,data=None):
    return subprocess.check_output(['git','--no-lazy-fetch','-C',str(repo),*args],input=data,timeout=80,
        env=dict(os.environ,GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',GIT_TERMINAL_PROMPT='0'))


def load(repo,ids):
    raw=io.BytesIO(git(repo,'cat-file','--batch',data=('\n'.join(sorted(ids))+'\n').encode()))
    found={}
    for oid in sorted(ids):
        fields=raw.readline().decode().strip().split()
        assert fields[0]==oid
        if fields[1]=='missing':
            continue
        assert fields[1]=='blob'
        b=raw.read(int(fields[2]))
        assert raw.read(1)==b'\n'
        assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid
        found[oid]=b
    return found


def group(path):
    if path.lower().endswith(('.md','.mdx','.rst','.txt')):
        return 'doc'
    if re.search(r'(^|/)(__tests__|tests?|specs?)/|\.(test|spec)\.[jt]sx?$',path,re.I):
        return 'test'
    if path==PATH:
        return 'implementation'
    if path in ('dist/utils/fetch.js','dist/utils/fetch.d.ts'):
        return 'distribution'
    if path.startswith('src/') and path.endswith(('.ts','.tsx','.js','.jsx')):
        return 'source'
    if path=='package.json':
        return 'version'


def history(work,out):
    row,=[x for x in read(V21/'repos.csv') if x['repo']==N]
    tip=row['tip']
    repo=work/'v21/git'/row['id']
    changes=git(repo,'log','--first-parent','--reverse','--raw','--root','--no-renames','--no-abbrev',
        '--diff-merges=first-parent','--format=%H %cs',tip).decode().splitlines()
    commits={}
    files={}
    snapshots={}
    first={}
    for ln in changes:
        if not ln:continue
        if not ln.startswith(':'):
            sha,dt=ln.split()
            commits[sha]=dt
            snapshots[sha]=dict(files)
            files=snapshots[sha]
            continue
        meta,path=ln.split('\t',1)
        if not group(path):continue
        _,_,old,oid,status=meta.split()
        assert files.get(path,'0'*40)==old,(path,sha)
        if status=='D':
            del files[path]
        else:
            files[path]=oid
            first.setdefault((path,oid),sha)
    assert len(commits)==int(row['commits'])
    for ref in (A,H,CHANGE,REF,tip):
        tree=git(repo,'ls-tree','-r',ref).decode().splitlines()
        direct={ln.split('\t')[1]:ln.split('\t')[0].split()[2] for ln in tree if group(ln.split('\t')[1])}
        assert direct==snapshots[ref]
    blobs=load(repo,{oid for path,oid in first})
    records=[]
    for (path,oid),ref in first.items():
        text=blobs.get(oid,b'').decode('utf8','replace')
        terms={key:'|'.join(str(i) for i,line in enumerate(text.splitlines(),1) if re.search(term,line,re.I))
               for key,term in [('helpers',r'\bfetch(JSON|HTML|POST|DELETE)\b'),
                                ('aborts',r'abort|cancel|\bsignal\b'),('rejection',r'\breject(ed|ion)?\b')]}
        records.append(dict(group=group(path),path=path,blob=oid,first=ref,available=int(oid in blobs),**terms))
    save(out/'inventory.csv',records)
    index=[]
    def classify(oid):
        if oid is None:return 'absent'
        if oid not in blobs:return 'unavailable'
        text=blobs[oid].decode('utf8')
        part=text.split('function fetchJSON',1)[-1].split('function fetchHTML')[0]
        body=re.sub(r'\berr_\d+\b','err',part.split('catch',1)[-1])
        if 'new Error(err)' in body and body.count('Promise.reject(err)')==2:return 'wrap_string'
        if 'instanceof Error' in body and body.count('Promise.reject(err)')==1:return 'error_only'
        if 'instanceof Error' not in body and 'Promise.reject(err)' in body:return 'read_message'
        return 'inspect'
    last=None
    for ref,dt in commits.items():
        tree=snapshots[ref]
        src=tree.get(PATH)
        release=tree.get('dist/utils/fetch.js')
        pkg=tree.get('package.json')
        version=json.loads(blobs[pkg])['version'] if pkg in blobs else ''
        if not src:continue
        component=tree.get('src/components/ItemDataList.tsx')
        key=(src,release,version,component)
        if key!=last or ref in (A,H,CHANGE,REF,tip):
            index.append(dict(commit=ref,date=dt,version=version,src=src,dist=release,behavior=classify(src),
                              dist_behavior=classify(release),component=component,readme=tree.get('README.md','')))
        last=key
    save(out/'timeline.csv',index)
    print('commits',len(commits),'pairs',len(records),'unique blobs',len(blobs))
    for g in sorted(set(r['group'] for r in records)):
        part=[r for r in records if r['group']==g]
        print(g,len(part),sum(r['available'] for r in part),*[sum(bool(r[t]) for r in part)
             for t in ['helpers','aborts','rejection']])
    print('versions',Counter(r['behavior'] for r in index),Counter(r['dist_behavior'] for r in index))
    prev=None
    for x in index:
        pair=(x['behavior'],x['dist_behavior'])
        if pair!=prev:print(x['date'],x['version'],x['commit'][:8],pair)
        prev=pair
    sources=[x for x in read(V21/'sources.csv') if x['repo'].endswith('b2b-products')]
    repo_rec,=[x for x in read(V21/'repos.csv') if x['repo']==sources[0]['repo']]
    b=load(work/'v21/git'/repo_rec['id'],{x['blob'] for x in sources})
    caller=[]
    for f in sources:
        raw=b[f['blob']]
        assert hashlib.sha256(raw).hexdigest()==f['sha256']
        if 'item-search' not in f['path']:continue
        for n,line in enumerate(raw.decode('utf-8-sig').splitlines(),1):
            for name,term in [('pass','fetchJSON|signal'),('abort',r'\.abort\s*\('),
                              ('policy','AbortError|instanceof Error|return \\[\\]|throw err')]:
                if re.search(term,line):
                    caller.append(dict(commit=f['commit'],path=f['path'],blob=f['blob'],line=n,category=name))
    save(out/'caller.csv',caller)
    print('checked client files',len(sources),'marked lines',len(caller))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    history(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
