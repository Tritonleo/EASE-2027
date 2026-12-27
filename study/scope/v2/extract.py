"""Rebuild the upstream-test sample without executing test code."""
import ast
from pathlib import Path
from collections import defaultdict
import tarfile
import sys
import json
import yaml
from cases import FILES,PROJECTS
from assets import rows,HERE,write_csv,digest

def functions(text):
    tree=ast.parse(text)
    for node in tree.body:
        items=[(node.name+'.',x) for x in node.body] if isinstance(node,ast.ClassDef) else [('',node)]
        for prefix,x in items:
            if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)) and x.name.startswith('test'):
                start=min(n.lineno for n in [*x.decorator_list,x])-1
                example='\n'.join(text.splitlines()[start:x.end_lineno])
                yield prefix+x.name, (digest(ast.dump(x).encode()),example,x.lineno)

def fixtures(text):
    for key,value in yaml.safe_load(text).items():
        if key!='rule':
            example=json.dumps(value,sort_keys=True)
            yield key,(digest(example.encode()),example,0)

def main(cache,out):
    previous={}
    manifest=[]
    queue=[]
    excerpts={}
    for row in rows(HERE/'lineage.csv'):
        p,v=row['project'],row['version']
        tasks={k:f for k,f in FILES.items() if PROJECTS[k[0]]==p}
        paths=set(f for files in tasks.values() for f in files)
        archive=cache/row['archive']
        if digest(archive.read_bytes())!=row['archive_sha256']: raise ValueError(archive)
        with tarfile.open(archive) as t:
            lookup={n.name.partition('/')[2]:n for n in t if n.isfile()}
            data={}
            for f in sorted(paths):
                if f in lookup:
                    text=t.extractfile(lookup[f]).read().decode('utf8')
                    data[f]=dict((fixtures if f.endswith('yml') else functions)(text))
        for k,files in tasks.items():
            old=previous.get(k,{})
            fresh={(f,n):x for f in files for n,x in data.get(f,{}).items()}
            changed={key for key in fresh if key in old and fresh[key][0]!=old[key][0]}
            added=fresh.keys()-old.keys()
            deleted=old.keys()-fresh.keys()
            previous[k]=fresh
            if row['checkpoint']=='0': continue
            rank=lambda key:digest('|'.join([p,v,*key]).encode())
            info=dict(task=k,project=p,version=v,checkpoint=row['checkpoint'])
            manifest.append(dict(**info,missing='|'.join(f for f in files if f not in data),
                                 added=len(added),edited=len(changed),deleted=len(deleted),
                                 sampled=min(5,len(added)+len(changed))))
            for i,key in enumerate(sorted(added|changed,key=rank),1):
                f,n=key
                sha,example,num=fresh[key]
                item=f"{k}-{row['checkpoint']}-{i}"
                queue.append(dict(id=item,**info,path=f,name=n,line=num,kind='added' if key in added else 'edited',
                            item_sha256=sha,rank_sha256=rank(key),rank=i,sampled=int(i<=5)))
                if i<=5:
                    excerpts[item]=example
        print(p,v,flush=True)
    write_csv(out/'test-frame.csv',manifest)
    write_csv(out/'test-queue.csv',queue)
    (cache/'excerpts.json').write_text(json.dumps(excerpts),encoding='utf8')

if __name__=='__main__':
    main(Path(sys.argv[1]),HERE if len(sys.argv)<3 else Path(sys.argv[2]))
