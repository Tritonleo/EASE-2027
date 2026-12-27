"""Pair source artifacts by the identical pre-selected path, regardless of new file ranking."""
from collections import Counter
import json,sys
from pathlib import Path
from sample import HERE,rows,write,digest
from trees import fetch_tree

def prepare(cache,out):
    inputs=rows(out/'inputs.csv')
    base={x['id']:x for x in rows(out/'base-profiles.csv')}
    merged={x['id']:x for x in rows(out/'merged-profiles.csv')}
    items=[];raw=[];summary=[]
    for pair in rows(HERE/'pairs.csv'):
        pid=pair['id']
        a,b=base[pid],merged[pid]
        check=a['status']=='included' and b['status']=='included'
        summary.append(dict(id=pid,old_dependency=a['dependency'],new_dependency=b['dependency'],
              before=a['value'],after=b['value'],main=int(check),old_js=a['js_files'],
              config_action=('not_scored' if not check else 'same' if a['value']==b['value'] else 'changed'),
              options_equal=int(a['options_sha256']==b['options_sha256']) if check else ''))
        if not check: continue
        _,names,files,_=fetch_tree(cache,pair,'merged')
        for inp in inputs:
            if inp['id']!=pid or inp['kind']!='client':continue
            path,key=inp['path'],inp['key']
            post=files.get(path)
            state='missing' if path not in names else 'unavailable' if not post else (
                'unchanged' if digest(post)==inp['source_sha256'] else 'edited')
            items.append(dict(id=pid,key=key,state=state,merged_sha256=digest(post) if post else ''))
            if post:
                raw.append(dict(key=key,text=post.decode('utf8')))
    (cache/'merged-data.json').write_text(json.dumps(raw),encoding='utf8')
    write(out/'clients.csv',summary)
    write(out/'paths.csv',items)
    print('paths',Counter(x['state'] for x in items))
    print('root values',Counter(x['before'] for x in summary if x['main']))

if __name__=='__main__':prepare(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
