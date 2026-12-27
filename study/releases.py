"""Freeze release order before observing outcomes. Download only universal wheels."""
import argparse
import json
import re
import io
import zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from sources import read, digest, write_csv, HERE

PROJECTS = {'rich': 'Textualize/rich', 'pytest': 'pytest-dev/pytest'}


def select(project):
    data = json.loads(read(f'https://pypi.org/pypi/{project}/json'))
    cutoff = json.loads((HERE/'screening_plan.json').read_bytes())['cutoff_utc']
    releases = []
    for version, artifacts in data['releases'].items():
        valid = [a for a in artifacts if not a['yanked']]
        if not valid or not re.fullmatch(r'\d+\.\d+\.\d+', version):
            continue
        start = min(a['upload_time_iso_8601'] for a in valid)
        if start[:10] >= cutoff[:10]:
            releases.append((start, version, valid))
    rows = []
    for step, (stamp, version, valid) in enumerate(sorted(releases)[:7]):
        wheel, = [a for a in valid if a['filename'].endswith('py3-none-any.whl')]
        rows.append(dict(project=project, step=step, version=version, released=stamp,
                         filename=wheel['filename'], sha256=wheel['digests']['sha256'], url=wheel['url']))
    if len(rows) != 7:
        raise ValueError('Incomplete release chain')
    return rows


def wheel(row, out):
    name = row['filename']
    if Path(name).name != name or not row['url'].startswith('https://files.pythonhosted.org/'):
        raise ValueError(name)
    path = out/name
    data = path.read_bytes() if path.exists() else read(row['url'])
    if digest(data) != row['sha256']:
        raise ValueError(name)
    path.write_bytes(data)
    folder = out/name[:-4]
    with zipfile.ZipFile(io.BytesIO(data)) as source:
        for f in source.namelist():
            if not (folder/f).resolve().is_relative_to(folder.resolve()):
                raise ValueError(f)
        source.extractall(folder)
    return folder


def history(rows, out):
    for project, repo in PROJECTS.items():
        prev = None
        for r in [x for x in rows if x['project'] == project]:
            tag = ('v' if project == 'rich' else '') + r['version']
            r.update(tag=tag, commit='', ancestry='unknown', evidence='')
            # codeload includes the tag's peeled commit in the global PAX header.
            import tarfile
            p = out/(project+'-'+tag+'.tar.gz')
            if not p.exists():
                p.write_bytes(read(f'https://codeload.github.com/{repo}/tar.gz/refs/tags/{tag}'))
            with tarfile.open(p) as tar:
                sha = tar.pax_headers['comment']
                r['commit'] = sha
                target = 'src/_pytest/main.py' if project == 'pytest' else 'rich/syntax.py'
                member, = [m for m in tar if m.name.split('/', 1)[-1] == target]
                r['source_match'] = (tar.extractfile(member).read() ==
                                     (out/r['filename'][:-4]/target.removeprefix('src/')).read_bytes())
            if prev:
                url = f'https://api.github.com/repos/{repo}/compare/{prev}...{sha}'
                r['evidence'] = url
                cpath = out/(project+'-'+tag+'.json')
                if not cpath.exists():
                    cpath.write_bytes(read(url))
                c = json.loads(cpath.read_bytes())
                r['ancestry'] = 'verified' if (c['status']=='ahead' and
                    c['base_commit']['sha']==prev==c['merge_base_commit']['sha']) else c['status']
            else:
                r['ancestry']='start'
            prev = sha
            print(project, tag, r['ancestry'], r['source_match'], flush=True)
    write_csv(out/'lineage.csv', rows)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out', type=Path)
    ap.add_argument('--history', action='store_true')
    ap.add_argument('--lock', type=Path)
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    if args.lock:
        import csv
        rows = list(csv.DictReader(args.lock.open(encoding='utf-8')))
    else:
        rows = [row for p in PROJECTS for row in select(p)]
    write_csv(args.out/'wheels.csv', rows)
    print([(r['project'], r['version']) for r in rows], flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda r: wheel(r, args.out), rows))
    if args.history:
        history(rows, args.out)
