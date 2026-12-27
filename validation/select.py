"""Collect only pre-cutoff issue candidates. Raw text stays in a local directory."""
import csv
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'study'))
from sources import read, digest, write_csv

REPOS = ['Python-Markdown/markdown', 'prettytable/prettytable', 'pygments/pygments', 'pallets/jinja']
WORDS = re.compile(r'\b(option\w*|custom\w*|allow\w*|support\w*|add|request|feature|enhancement|enable|disable|change|config\w*|way|possib\w*|different|style\w*|default\w*|format\w*|output|render\w*|preserve|remove|prevent|hide|show|how|specify|setting\w*)\b',re.I)


def collect(out):
    out.mkdir(exist_ok=True, parents=True)
    plan = digest((HERE/'plan.md').read_bytes().replace(b'\r\n',b'\n'))
    candidates, frame, counts = [], [], []
    for repo in REPOS:
        query = f'repo:{repo} is:issue created:<2023-01-01 updated:<2023-01-01'
        url = 'https://api.github.com/search/issues?' + urlencode(dict(q=query,sort='created',order='desc',per_page=100))
        path = out/(repo.split('/')[0]+'.json')
        if not path.exists():
            path.write_bytes(read(url))
        result = json.loads(path.read_bytes())
        assert not result['incomplete_results']
        assert len(result['items']) == min(100, result['total_count'])
        order = lambda item: digest(f"ease-v1|{repo}|{item['number']}".encode())
        n=0
        for item in sorted(result['items'],key=order):
            assert item['updated_at']<'2023-01-01' and 'pull_request' not in item
            hit = bool(WORDS.search(item['title']))
            review = hit and n<15
            if hit:
                n+=1
            masked = dict(repo=repo, number=item['number'], title=item['title'], body=item['body'] or '')
            frame.append(dict(repo=repo,number=item['number'],created=item['created_at'],updated=item['updated_at'],
                              matched=int(hit),read=int(review),url=item['html_url'],rank_sha256=order(item),
                              text_sha256=digest(json.dumps(masked,sort_keys=True).encode())))
            if review:
                candidates.append(masked)
        counts.append(dict(repo=repo,matches=result['total_count'],frame=len(result['items']),hit=n,screened=min(15,n),plan_sha256=plan))
        print(repo, result['total_count'], n, flush=True)
    write_csv(out/'frame.csv',frame)
    write_csv(out/'counts.csv',counts)
    (out/'review.json').write_text(json.dumps(candidates,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    collect(Path(sys.argv[1]))
