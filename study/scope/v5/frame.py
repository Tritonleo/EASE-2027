"""V5 sampling. No review of bodies, later commits or configuration changes."""
from pathlib import Path
import calendar,csv,hashlib,json,re,sys
from urllib.parse import urlencode
HERE=Path(__file__).resolve().parent
V4=HERE.parent/'v4'
sys.path.insert(0,str(V4))
from sample import get,rows,digest,write

def query(m):
    start=f'2023-{m:02d}-01'
    end=f'2023-{m:02d}-{calendar.monthrange(2023,m)[1]}'
    q=f'is:pr is:merged prettier "2" "3" in:title merged:{start}..{end}'
    return 'https://api.github.com/search/issues?'+urlencode(dict(q=q,sort='created',order='asc',per_page=100))

def versions(title):
    def number(k):
        return rf'(?<![\w.])[vV]?({k}\.\d+\.\d+)(?![\w.]|\-[0-9A-Za-z])'
    m=re.search(number(2)+'.*?'+number(3),title,re.S)
    if not m or not re.search(r'\bprettier\b',title,re.I):return ('','')
    return m.groups()

def prior():
    return {r['repo'].lower() for f in ('frame.csv','action-frame.csv') for r in rows(V4/f)}

def assign(candidates):
    excluded=prior()
    used=set()
    for month in range(8,12):
        n=0
        for r in sorted((r for r in candidates if int(r['month'])==month),key=lambda x:x['rank']):
            k=r['repo'].lower()
            if not r['before']:reason='title'
            elif k in excluded:reason='v4'
            elif k in used:reason='repeat'
            elif n>=10:reason='cap'
            else:
                n+=1
                used.add(k)
                reason='selected'
            yield {**r,'status':reason,'id':f'M{month:02d}-{n:02d}' if reason=='selected' else ''}

def collect(cache,out):
    record=[];summary=[]
    for month in range(8,12):
        url=query(month)
        search=json.loads(get(url,cache/f'month-{month}.json'))
        page=search['items']
        assert not search['incomplete_results'] and len(page)==min(search['total_count'],100)
        assert [x['created_at'] for x in page]==sorted(x['created_at'] for x in page)
        for index,p in enumerate(page,1):
            repo=p['repository_url'].split('/repos/')[-1]
            assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo)
            number=p['number']
            merged=p['pull_request']['merged_at']
            assert merged.startswith(f'2023-{month:02d}-')
            before,after=versions(p['title'])
            record.append(dict(month=month,page_index=index,repo=repo,number=number,
                  created=p['created_at'],merged=merged,before=before,after=after,
                  title_sha256=digest(p['title'].encode()),rank=digest(f'v5|{repo}|{number}'.encode())))
        summary.append(dict(month=month,total=search['total_count'],returned=len(page),
                    first=page[0]['created_at'],last=page[-1]['created_at'],url=url))
    scored=list(assign(record))
    for r in summary:
        sub=[x for x in scored if x['month']==r['month']]
        r.update(versions=sum(bool(x['before']) for x in sub),
                 **{k:sum(x['status']==k for x in sub) for k in ('v4','repeat','cap','selected')})
        print(r['month'],r['total'],r['versions'],r['selected'],flush=True)
    out.mkdir(parents=True,exist_ok=True)
    write(out/'queries.csv',summary)
    write(out/'frame.csv',scored)
    write(out/'selected.csv',[r for r in scored if r['id']])

if __name__=='__main__':
    collect(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
