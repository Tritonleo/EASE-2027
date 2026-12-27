"""Export narrow, redistributable upstream snapshots from three local Git clones."""
import hashlib
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECTS = {
    'click': ('pallets/click', '8.0.2 8.0.3 8.0.4 8.1.0 8.1.1 8.1.2 8.1.3',
              'src/click/core.py', 'LICENSE.rst src/click tests/conftest.py tests/test_options.py'),
    'slug': ('un33k/python-slugify', 'v6.1.2 v7.0.0 v8.0.0 v8.0.1 v8.0.2 v8.0.3 v8.0.4',
             'slugify/__main__.py', 'LICENSE slugify test.py'),
    'tqdm': ('tqdm/tqdm', 'v4.66.0 v4.66.1 v4.66.2 v4.66.3 v4.66.4 v4.66.5 v4.66.6',
             'tqdm/std.py', 'LICENCE tqdm tests/__init__.py tests/conftest.py tests/tests_tqdm.py')
}


def collect(clones, out):
    out.mkdir(exist_ok=True, parents=True)
    manifest = {}
    for project, (repo, tags, target, paths) in PROJECTS.items():
        def git(*args):
            return subprocess.check_output(['git', '-C', str(clones/project), *args])
        prev = None
        versions = []
        for tag in tags.split():
            sha = git('rev-parse', tag + '^{commit}').decode().strip()
            if prev:
                git('merge-base', '--is-ancestor', prev, sha)
            raw = git('archive', '--format=tar', sha, '--', *paths.split())
            source_hash = hashlib.sha256()
            tarpath = out / f'{project}-{tag}.tar.xz'
            with tarfile.open(fileobj=io.BytesIO(raw)) as source, tarfile.open(tarpath, 'w:xz', preset=3) as dest:
                for item in source:
                    if not item.isfile() or not (item.name.endswith('.py') or item.name.startswith('LICEN')):
                        continue
                    code = source.extractfile(item).read()
                    source_hash.update(item.name.encode()+b'\0'+hashlib.sha256(code).digest())
                    info = tarfile.TarInfo(item.name)
                    info.size = len(code)
                    dest.addfile(info, io.BytesIO(code))
            versions.append(dict(tag=tag, sha=sha, date=git('show', '-s', '--format=%cs', sha).decode().strip(),
                                 source_sha256=source_hash.hexdigest(),
                                 url=f'https://github.com/{repo}/blob/{sha}/{target}'))
            prev = sha
        manifest[project] = dict(repository=repo, target=target, versions=versions)
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')


if __name__ == '__main__':
    collect(Path(sys.argv[1]), Path(sys.argv[2]))
