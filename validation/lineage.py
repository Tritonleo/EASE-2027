"""Tag and adjacent-commit check, independent of the PyPI replay."""
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sys
import tarfile
import zipfile

from run import load_csv, verified
from releases_v1 import HERE, read, write_csv
from seeds import FILES

REPOS={'M':'Python-Markdown/markdown','T':'prettytable/prettytable','P':'pygments/pygments'}


def cached(path,url):
    if not path.exists():
        path.write_bytes(read(url))
    return path


def check(job):
    v,repo,cache,sha,prev=job
    p,tag=v['project'],v['version']
    url=f'https://codeload.github.com/{repo}/tar.gz/refs/tags/{tag}'
    blob=cached(cache/f'{p}-{tag}-github.tar.gz',url)
    matched=[]
    with tarfile.open(blob) as t,zipfile.ZipFile(verified(v,cache,'wheel')) as z:
        if t.pax_headers.get('comment')!=sha:
            raise ValueError('tag mismatch')
        for task,name in FILES.items():
            if task[0]==p:
                match,=[m for m in t if m.name.endswith('/'+name)]
                if t.extractfile(match).read()!=z.read(name):
                    raise ValueError((tag,name))
                matched.append(name)
    link=''
    status='start'
    if prev:
        link=f'https://api.github.com/repos/{repo}/compare/{prev}...{sha}'
        result=json.loads(cached(cache/f'{p}-{tag}-compare.json',link).read_bytes())
        status=result['status']
        if status=='ahead' and result['base_commit']['sha']==result['merge_base_commit']['sha']==prev:
            status='ancestor'
    print(p,tag,status,flush=True)
    return dict(project=p,version=tag,sha=sha,previous=prev,relation=status,
                matching_wheel_files='|'.join(matched),archive=url,comparison=link)


def main(cache,out):
    jobs=[]
    for p,repo in REPOS.items():
        url=f'https://api.github.com/repos/{repo}/tags?per_page=100'
        tags=json.loads(cached(cache/(repo.split('/')[0]+'-tags.json'),url).read_bytes())
        refs={r['name']:r['commit']['sha'] for r in tags}
        prev=''
        for v in load_csv(HERE/'window.csv'):
            if v['project']==p:
                sha=refs[v['version']]
                jobs.append((v,repo,cache,sha,prev))
                prev=sha
    with ThreadPoolExecutor(max_workers=3) as pool:
        write_csv(out,list(pool.map(check,jobs)))


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
