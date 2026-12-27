"""Build masked, non-executable old-text packets. Only metadata and hashes go into Git."""
import json
import sys
from pathlib import Path
from urllib.parse import urlencode
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from sources import read,digest,write_csv
REPO='astral-sh/ruff'

def collect(cache,out):
    cache.mkdir(exist_ok=True,parents=True)
    out.mkdir(exist_ok=True,parents=True)
    chosen=set()
    frame,counts=[],[]
    masked={}
    for group in ('natural','targeted'):
        q=f'repo:{REPO} is:issue created:<2024-07-01 updated:<2024-07-01'
        if group=='targeted': q+=' default in:title,body'
        url='https://api.github.com/search/issues?'+urlencode(dict(q=q,sort='created',order='desc',per_page=100))
        path=cache/f'{group}.json'
        if not path.exists(): path.write_bytes(read(url))
        obj=json.loads(path.read_bytes())
        assert not obj['incomplete_results'] and len(obj['items'])==min(100,obj['total_count'])
        rank=lambda n:digest(f'v3A|{group}|{REPO}|{n}'.encode())
        entries={item['number']:item for item in obj['items']}
        assert len(entries)==len(obj['items'])
        overlap=len(chosen&entries.keys())
        picked=0
        for i,n in enumerate(sorted(entries,key=rank),1):
            item=entries[n]
            assert 'pull_request' not in item and item['updated_at']<'2024-07-01'
            assert item['created_at']<'2024-07-01' and item['html_url']==f'https://github.com/{REPO}/issues/{n}'
            text={'title':item['title'],'body':item.get('body') or ''}
            key=digest(f'v3A|mask|{n}'.encode())
            status='overlap' if n in chosen else 'reserve' if picked>=20 else 'selected'
            if status=='selected':
                masked[key]=text
                chosen.add(n)
                picked+=1
            frame.append(dict(group=group,rank=i,number=n,url=item['html_url'],created=item['created_at'],
                updated=item['updated_at'],selection=status,rank_sha256=rank(n),mask=key,
                text_sha256=digest(json.dumps(text,sort_keys=True).encode())))
        counts.append(dict(group=group,matched=obj['total_count'],retrieved=len(entries),
                           prior_selected=overlap,selected=picked,url=url))
    packets={f'R{i:02d}':masked[k] for i,k in enumerate(sorted(masked),1)}
    ids={k:i for k,i in zip(sorted(masked),packets,strict=True)}
    for r in frame: r['id']=ids[r['mask']] if r['selection']=='selected' else ''
    (cache/'packet.json').write_text(json.dumps(packets,ensure_ascii=False,indent=2),encoding='utf8')
    write_csv(out/'queries.csv',counts)
    write_csv(out/'frame.csv',frame)
    print('masked',len(packets))

if __name__=='__main__':
    collect(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
