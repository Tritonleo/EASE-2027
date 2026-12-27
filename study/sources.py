"""Optional public sources only. No checkout and no execution of downloaded code."""
import argparse
import csv
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tarfile
import urllib.parse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def read(url):
    return subprocess.check_output([
        'curl.exe' if __import__('os').name == 'nt' else 'curl', '-fsSL', '--retry', '2',
        '--connect-timeout', '8', '--max-time', '35', '-A', 'Paper1-replication',
        '--proto', '=https', url], timeout=125)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def write_csv(path, data):
    with path.open('w', encoding='utf-8', newline='') as fp:
        w = csv.DictWriter(fp, fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)


def screen(out):
    plan = (HERE/'screening_plan.json').read_bytes().replace(b'\r\n', b'\n')
    spec = json.loads(plan)
    rows, review = [], []
    for repo in spec['repositories']:
        query = spec['query'].format(repo=repo)
        url = 'https://api.github.com/search/issues?' + urllib.parse.urlencode(
            dict(q=query, sort='created', order='asc', per_page=100))
        response = json.loads(read(url))
        if response['incomplete_results'] or response['total_count'] != len(response['items']):
            raise ValueError('Incomplete frame. Paginate before screening.')
        order = lambda x: digest(f"{spec['seed']}|{repo}|{x['number']}".encode())
        n = 0
        for item in sorted(response['items'], key=order):
            number = item['number']
            eligible = item['updated_at'] < spec['cutoff_utc']
            selected = eligible and n < spec['limit_per_repo']
            status = 'review' if selected else ('reserve' if eligible else 'historical_text_needed')
            rows.append(dict(repo=repo, number=number, created=item['created_at'],
                             position_hash=order(item), screen=status, url=item['html_url'],
                             plan_sha256=digest(plan)))
            if selected:
                n += 1
                masked = dict(repo=repo, number=number, created=item['created_at'],
                              title=item['title'], body=item.get('body') or '')
                review.append(masked)
                rows[-1]['text_sha256'] = digest(json.dumps(masked, sort_keys=True).encode())
            else:
                rows[-1]['text_sha256'] = ''
        print(repo, 'matched', response['total_count'], 'review', n, flush=True)
    write_csv(out/'frame.csv', rows)
    # Local review only, without comments, status, labels, popularity or future metadata.
    with (out/'masked.json').open('x', encoding='utf-8') as f:
        json.dump(review, f, indent=2, ensure_ascii=False)


def check(job, cache):
    project, repo, version, prev = job
    sha, tag = version['sha'], version['tag']
    def fetch(url, suffix):
        path = cache / (project + '-' + tag + suffix)
        if not path.exists():
            path.write_bytes(read(url))
        return path.read_bytes()
    result = dict(project=project, tag=tag, sha=sha, files=0, tag_ok=False,
                  subset_ok=False, previous=prev or '', ancestry='pending' if prev else 'start',
                  archive='', compare='', error='')
    try:
        result['archive'] = f'https://codeload.github.com/{repo}/tar.gz/refs/tags/{tag}'
        blob = fetch(result['archive'], '.tar.gz')
        with tarfile.open(fileobj=io.BytesIO(blob)) as full, \
                tarfile.open(ROOT/'upstream'/f'{project}-{tag}.tar.xz') as local:
            result['tag_ok'] = full.pax_headers.get('comment') == sha
            files = {m.name.split('/', 1)[-1]:m for m in full if m.isfile()}
            result['files'] = len(local.getmembers())
            result['subset_ok'] = all(m.name in files and
                                      full.extractfile(files[m.name]).read() == local.extractfile(m).read()
                                      for m in local)
        if prev:
            result['compare'] = f'https://api.github.com/repos/{repo}/compare/{prev}...{sha}'
            c = json.loads(fetch(result['compare'], '.json'))
            if c['base_commit']['sha'] == prev == c['merge_base_commit']['sha'] and c['status']=='ahead':
                result['ancestry'] = 'verified'
            else:
                result['ancestry'] = 'mismatch'
    except Exception as e:
        result['error'] = str(e)
    print(project, tag, result['tag_ok'], result['subset_ok'], result['ancestry'], flush=True)
    return result


def provenance(out):
    manifest = json.loads((ROOT/'upstream/manifest.json').read_bytes())
    jobs = []
    for p, c in manifest.items():
        prev = None
        for v in c['versions']:
            jobs.append((p, c['repository'], v, prev))
            prev = v['sha']
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda job: check(job, out), jobs))
    write_csv(out/'provenance.csv', rows)
    if not all(r['tag_ok'] and r['subset_ok'] and r['ancestry'] in ('start','verified') for r in rows):
        raise SystemExit('Incomplete provenance. See CSV, retry with same archive cache.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('task', choices=['screen', 'provenance'])
    ap.add_argument('out', type=Path)
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    (screen if args.task == 'screen' else provenance)(args.out)
