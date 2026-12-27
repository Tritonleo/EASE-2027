"""Targeted migration-action evidence, separated from the first merged-PR sample."""
from sample import *
from collections import Counter

def sample_actions(cache,out):
    terms=['"prettier" "trailingComma"','"prettier" "trailing comma"']
    main={r['repo'].lower() for r in rows(HERE/'pairs.csv')}
    entries={};counts=[]
    for n,term in enumerate(terms):
        query='is:pr is:merged '+term+' in:title created:2023-07-05..2024-07-04'
        url='https://api.github.com/search/issues?'+urlencode(dict(q=query,sort='created',order='asc',per_page=100))
        obj=json.loads(get(url,cache/f'actions-{n}.json'))
        assert not obj['incomplete_results'] and len(obj['items'])==min(100,obj['total_count'])
        counts.append(dict(query=n,total=obj['total_count'],returned=len(obj['items']),url=url))
        for x in obj['items']:
            repo=x['repository_url'].split('/repos/')[-1]
            assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo)
            assert x['pull_request']['merged_at']
            number=x['number']
            key=digest(f'v4|action|{repo}|{number}'.encode())
            text={'title':x['title'],'body':x.get('body') or ''}
            if key not in entries:
                entries[key]=dict(id='',repo=repo,number=number,url=x['html_url'],created=x['created_at'],
                                  merged=x['pull_request']['merged_at'],groups='',rank_sha256=key,
                                  text_sha256=digest(json.dumps(text,sort_keys=True).encode()),selection='',text=text)
            entries[key]['groups']+=str(n)
    seen=set();packet={};records=[]
    for key in sorted(entries):
        r=entries[key]
        text=r.pop('text')
        repo=r['repo'].lower()
        if repo in main:r['selection']='main'
        elif repo in seen:r['selection']='same_repo'
        elif len(seen)>=24:r['selection']='reserve'
        else:
            seen.add(repo);r['selection']='selected'
            r['id']=f'A{len(seen):02}'
            packet[r['id']]=text
        records.append(r)
    write(out/'action-queries.csv',counts)
    write(out/'action-frame.csv',records)
    (cache/'actions-packet.json').write_text(json.dumps(packet),encoding='utf8')
    print('frame',len(records),Counter(r['selection'] for r in records),flush=True)
    return [r for r in records if r['id']]

def diff(cache,r):
    target=cache/'patches'/r['id']
    try:
        b=get(r['url']+'.diff',target/'change.diff',3000000)
        if not b.startswith(b'diff --git '): raise ValueError('not_diff')
        files={}
        for block in re.split('(?m)^diff --git ',b.decode('utf8',errors='replace'))[1:]:
            header,_,patch=block.partition('\n')
            files[header.split(' b/')[-1]]=patch
        return 'diff',files,digest(b)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        url=f"https://api.github.com/repos/{r['repo']}/pulls/{r['number']}/files?per_page=100"
        b=get(url,target/'files.json',6000000)
        arr=json.loads(b)
        files={x['filename']:x.get('patch','') for x in arr}
        return 'api_first100' if len(arr)==100 else 'api',files,digest(b)

def gather(cache,out):
    records=sample_actions(cache,out)
    def one(r):
        item=dict(id=r['id'],mode='',paths='',matching_paths='',sha256='')
        try:
            method,files,sha=diff(cache,r)
            selected={}
            for f,patch in files.items():
                lines=[l[:220] for l in patch.splitlines() if l.startswith(('+','-')) and
                       not l.startswith(('+++','---')) and re.search('trailing[-_ ]?comma',l,re.I)]
                if lines:selected[f]=lines[:12]
            item.update(mode=method,paths=len(files),matching_paths=len(selected),sha256=sha)
            (cache/'patches'/r['id']/'slice.json').write_text(json.dumps(selected),encoding='utf8')
        except (OSError,ValueError,subprocess.TimeoutExpired) as ex:
            item['mode']='missing' if isinstance(ex,subprocess.TimeoutExpired) else str(ex)[:40]
        print(r['id'],item['mode'],item['matching_paths'],flush=True)
        return item
    with ThreadPoolExecutor(max_workers=4) as pool:
        manifest=list(pool.map(one,records))
    write(out/'action-patches.csv',manifest)

if __name__=='__main__':gather(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
