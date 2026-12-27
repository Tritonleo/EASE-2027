"""Resolve source tags separately from distribution files. Check ancestry and module identity."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys
import tarfile
from assets import releases,checked,unpack,read,digest,write_csv,HERE
from cases import PATHS

def fetch(cache,r):
    p,v=r['project'],r['version']
    tag=('v' if p=='yamllint' else '')+v
    name=f'{p}-{tag}-tag.tar.gz'
    url=f"https://codeload.github.com/{r['repo']}/tar.gz/refs/tags/{tag}"
    path=cache/name
    if not path.is_file():
        data=read(url)
        path.write_bytes(data)
    with tarfile.open(path) as t:
        sha=t.pax_headers['comment']
        assert re.fullmatch('[a-f0-9]{40}',sha)
        src={n.name.partition('/')[2]:n for n in t if n.isfile()}
        matches=[]
        site=unpack(cache,r)
        for file in PATHS[p]:
            wheel=site/file.removeprefix('src/')
            if file not in src or not wheel.exists():
                matches.append(file+'=absent')
            else:
                a=t.extractfile(src[file]).read()
                b=wheel.read_bytes()
                matches.append(file+'='+('equal' if a==b else
                    'eol' if a.replace(b'\r\n',b'\n')==b.replace(b'\r\n',b'\n') else 'different'))
    print(p,v,'tag',flush=True)
    return dict(project=p,version=v,checkpoint=r['checkpoint'],tag=tag,sha=sha,archive=name,
                archive_sha256=digest(path.read_bytes()),source=url,modules='|'.join(matches))

def main(cache,out):
    recs=releases()
    with ThreadPoolExecutor(max_workers=4) as ex:
        result=list(ex.map(lambda r:fetch(cache,r),recs))
    def link(idx):
        row=result[idx]
        row.update(previous='',comparison='',status='baseline',behind=0,ahead=0)
        if row['checkpoint']=='0':
            return
        prev=result[idx-1]
        assert prev['project']==row['project']
        pair=prev['sha']+'...'+row['sha']
        path=cache/(pair+'.json')
        url=f"https://api.github.com/repos/{recs[idx]['repo']}/compare/{pair}?per_page=1"
        if not path.exists(): path.write_bytes(read(url))
        data=json.loads(path.read_bytes())
        assert data['base_commit']['sha']==prev['sha']
        row.update(previous=prev['sha'],comparison=url,status=data['status'],
                   behind=data['behind_by'],ahead=data['ahead_by'])
        print(row['project'],row['version'],row['status'],flush=True)
    with ThreadPoolExecutor(max_workers=3) as ex:
        list(ex.map(link,range(len(result))))
    write_csv(out/'lineage.csv',result)

if __name__=='__main__':
    main(Path(sys.argv[1]),HERE if len(sys.argv)<3 else Path(sys.argv[2]))
