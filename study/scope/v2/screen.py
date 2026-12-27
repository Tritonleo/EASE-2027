"""Reconstruct the sampling frame using only pre-cutoff issue text. Local cache only."""
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from frame import REPOS
from sources import read, digest, write_csv

HERE=Path(__file__).resolve().parent


def collect(out):
    out.mkdir(parents=True,exist_ok=True)
    frame,counts=[],[]
    for project,repo in REPOS.items():
        q=f'repo:{repo} is:issue created:<2023-01-01 updated:<2023-01-01'
        url='https://api.github.com/search/issues?'+urlencode(dict(q=q,sort='created',order='desc',per_page=100))
        path=out/(project+'-response.json')
        if not path.exists():
            path.write_bytes(read(url))
        obj=json.loads(path.read_bytes())
        issues=obj['items']
        if obj['incomplete_results'] or len(issues)!=min(obj['total_count'],100):
            raise ValueError(project)
        rank=lambda item:digest(f"scope-v2|{repo}|{item['number']}".encode())
        redacted=[]
        for i,item in enumerate(sorted(issues,key=rank),1):
            if 'pull_request' in item or item['updated_at']>='2023-01-01' or item['created_at']>='2023-01-01':
                raise ValueError(project)
            entry=dict(number=item['number'],title=item['title'],body=item.get('body') or '')
            frame.append(dict(project=project,rank=i,number=entry['number'],created=item['created_at'],
                              updated=item['updated_at'],url=item['html_url'],rank_sha256=rank(item),
                              text_sha256=digest(json.dumps(entry,sort_keys=True).encode())))
            if i<=30:
                redacted.append(entry)
        (out/(project+'-masked.json')).write_text(json.dumps(redacted,ensure_ascii=False),encoding='utf8')
        counts.append(dict(project=project,matches=obj['total_count'],fetched=len(issues),
                           page_complete=1,query=url,protocol_sha256=digest(
                               (HERE.parent/'protocol.md').read_bytes().replace(b'\r\n',b'\n'))))
        print(project,obj['total_count'],len(issues),flush=True)
    write_csv(out/'issues.csv',frame)
    write_csv(out/'counts.csv',counts)


if __name__=='__main__':
    collect(Path(sys.argv[1]))
