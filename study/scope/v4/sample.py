"""Historical issue packet and PR metadata. No head contents, credentials or repository commands."""
from pathlib import Path
import json,sys,csv,hashlib,re,subprocess,os
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).resolve().parent
QUERIES={'old':'repo:prettier/prettier is:issue "trailing comma" in:title created:<2023-07-01 updated:<2023-07-01',
         'pr':'is:pr is:merged "prettier" "2.8.8" in:title created:2023-07-05..2023-12-31'}
def digest(b):
    return hashlib.sha256(b).hexdigest()
def rows(path):
    with path.open(encoding='utf8',newline='') as f: return list(csv.DictReader(f))
def write(path,data):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(data[0]))
        w.writeheader()
        w.writerows(data)
def get(url,path,limit=20971520):
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        if not url.startswith('https://'): raise ValueError('scheme')
        p=subprocess.run(['curl.exe' if os.name=='nt' else 'curl','-sSL','--proto','=https',
               '--max-filesize',str(limit),'--connect-timeout','7','--max-time','35',
               '--retry','1','-A','MalleableSoftware-study','-w','%{response_code}',url],
               capture_output=True,timeout=85)
        status=p.stdout[-3:].decode('ascii','replace')
        if p.returncode or status!='200':
            raise OSError('too_large' if p.returncode==63 else 'curl_'+str(p.returncode) if p.returncode else 'HTTP_'+status)
        path.write_bytes(p.stdout[:-3])
    return path.read_bytes()

def sample(cache,out):
    out.mkdir(exist_ok=True,parents=True)
    counts,records=[],[]
    for t,q in QUERIES.items():
        url='https://api.github.com/search/issues?'+urlencode(dict(q=q,sort='created',
                                            order='desc' if t=='old' else 'asc',per_page=100))
        obj=json.loads(get(url,cache/(t+'.json')))
        assert not obj['incomplete_results'] and len(obj['items'])==min(100,obj['total_count'])
        stage=[]
        for x in obj['items']:
            repo=x['repository_url'].split('/repos/')[-1]
            assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo)
            n=x['number']
            eligible=True
            if t=='old':
                assert 'pull_request' not in x and x['updated_at']<'2023-07-01'
            else:
                assert 'pull_request' in x
                eligible=bool(re.search(r'prettier.*?(?<!\d)2\.8\.8(?!\d).*?(?<!\d)3\.\d+\.\d+(?!\d)',
                              x['title'],re.I))
            key=digest(f'v4|{t}|{repo}|{n}'.encode())
            text=dict(title=x['title'],body=x.get('body') or '' if t=='old' else '')
            stage.append(dict(group=t,repo=repo,number=n,url=x['html_url'],date=x['created_at'],
                rank_sha256=key,text_sha256=digest(json.dumps(text,sort_keys=True).encode()),
                status='eligible' if eligible else 'other_title',id='',text=text))
        used=set()
        packet={}
        for r in sorted(stage,key=lambda x:x['rank_sha256']):
            text=r.pop('text')
            if r['status']=='eligible':
                if t=='pr' and r['repo'].lower() in used: r['status']='same_repo'
                elif len(packet)>=(12 if t=='old' else 20): r['status']='reserve'
                else:
                    r['id']=('I' if t=='old' else 'P')+f'{len(packet)+1:02}'
                    r['status']='selected'
                    packet[r['id']]=text
                    used.add(r['repo'].lower())
            records.append(r)
        (cache/(t+'-packet.json')).write_text(json.dumps(packet,ensure_ascii=False),encoding='utf8')
        counts.append(dict(group=t,matches=obj['total_count'],fetched=len(stage),
                      eligible=sum(x['status']!='other_title' for x in stage),selected=len(packet),query=url))
        print(t,obj['total_count'],len(stage),counts[-1]['eligible'],len(packet))
    write(out/'queries.csv',counts)
    write(out/'frame.csv',records)

def selected(root,t='pr'):
    return [r for r in rows(root/'frame.csv') if r['id'] and r['group']==t]

def inspect(cache,root):
    def one(r):
        repo=r['repo']
        entry=dict(id=r['id'],repo=repo,number=r['number'],base='',merged='',merged_at='',state='')
        try:
            url=f"https://api.github.com/repos/{repo}/pulls/{r['number']}"
            x=json.loads(get(url,cache/'prs'/(r['id']+'.json')))
            if not x.get('merged_at'): raise ValueError('not_merged')
            if x['base']['repo']['full_name'].lower()!=repo.lower(): raise ValueError('renamed')
            a,b=x['base']['sha'],x['merge_commit_sha']
            assert all(re.fullmatch('[0-9a-f]{40}',k) for k in [a,b])
            entry.update(base=a,merged=b,merged_at=x['merged_at'],state='ok')
        except (OSError,ValueError,subprocess.TimeoutExpired) as e:
            entry['state']='timeout' if isinstance(e,subprocess.TimeoutExpired) else str(e)[:45]
        print(entry['id'],entry['state'],flush=True)
        return entry
    with ThreadPoolExecutor(max_workers=4) as pool:
        result=list(pool.map(one,selected(root)))
    if result: write(root/'pairs.csv',result)

if __name__=='__main__':
    cache=Path(sys.argv[1]);root=Path(sys.argv[2]) if len(sys.argv)>2 else HERE
    sample(cache,root)
    inspect(cache,root)
