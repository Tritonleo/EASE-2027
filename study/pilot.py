"""Run the frozen Rich / pytest sensitivity study. No GitHub or PyPI access."""
import argparse
import csv
import difflib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
import tempfile
import zipfile

from sources import HERE, write_csv, digest

REGISTER = '    parser.addoption("--exit-0-if-no-units", action="store_true", default=False)\n'
TRACK = '''def pytest_itemcollected(item):
    item.session._paper1_seen = True
'''
GUARD = 'not getattr(session, "_paper1_seen", False)'
FLAG = 'config.getoption("exit_0_if_no_units")'
PLUGIN = ('from pytest import ExitCode\n\n\ndef pytest_addoption(parser):\n' + REGISTER +
          '\n\n' + TRACK + '\n\ndef pytest_sessionfinish(session, exitstatus):\n' +
          '    if (exitstatus == ExitCode.NO_TESTS_COLLECTED and session.' + FLAG +
          ' and ' + GUARD + '):\n        session.exitstatus = ExitCode.OK\n')
WIDE = PLUGIN.replace(' and ' + GUARD, '')
ARMS = ['upstream', 'wide_plugin', 'narrow_plugin', 'narrow_source']


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def seed(text):
    entry = 'def pytest_addoption(parser: Parser) -> None:\n'
    result = once(text, entry, TRACK + '\n\n' + entry + REGISTER)
    anchor = '        return ExitCode.NO_TESTS_COLLECTED'
    return once(result, anchor, f'        if {FLAG} and {GUARD}:\n            return ExitCode.OK\n' + anchor)


def merge(folder, old, base, new):
    for name, content in [('ours', old), ('base', base), ('theirs', new)]:
        (folder/name).write_bytes(content.encode())
    p = subprocess.run(['git', 'merge-file', '-p', 'ours', 'base', 'theirs'],
                       cwd=folder, capture_output=True, timeout=20)
    if not 0 <= p.returncode <= 127:
        raise RuntimeError(p.stderr)
    return p.stdout.decode('utf8'), p.returncode


def execute(job):
    project, version, step, arm, root = job
    env = {k:v for k,v in os.environ.items() if not k.startswith(('PYTEST_', 'PYTHON'))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', COLUMNS='100', TERM='dumb')
    run = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', str(HERE/'measure.py'),
                          project, version, arm, str(root)], text=True, capture_output=True,
                         env=env, timeout=120, encoding='utf-8', cwd=root)
    if run.returncode:
        raise RuntimeError(str(job[:4]) + run.stderr + run.stdout)
    rows = json.loads(run.stdout)
    print(version, arm, len(rows), flush=True)
    return [dict(project=project, version=version, step=step, arm=arm, **r) for r in rows]


def run(wheels, out, tmp, workers):
    rows = list(csv.DictReader((HERE/'wheels.csv').open(encoding='utf8')))
    out.mkdir(exist_ok=True, parents=True)
    jobs, history = [], []
    base, personal, blocked = None, None, False
    for row in rows:
        project, version, step = row['project'], row['version'], int(row['step'])
        binary = (wheels/row['filename']).read_bytes()
        if digest(binary) != row['sha256']:
            raise ValueError(row['filename'])
        with zipfile.ZipFile(io.BytesIO(binary)) as z:
            for arm in (['upstream'] if project == 'rich' else ARMS):
                root = tmp/project/version/arm
                root.mkdir(parents=True)
                z.extractall(root)
                if arm in ('wide_plugin', 'narrow_plugin'):
                    (root/'preference.py').write_bytes((WIDE if arm=='wide_plugin' else PLUGIN).encode())
                if arm == 'narrow_source':
                    path = root/'_pytest/main.py'
                    new = path.read_text(encoding='utf8')
                    state, n = ('start' if step==0 else 'merged'), 0
                    if blocked:
                        state, personal = 'stopped', ''
                    elif not step:
                        personal = seed(new)
                    else:
                        personal, n = merge(root, personal, base, new)
                        if n:
                            state, blocked = 'conflict', True
                    history.append(dict(version=version, step=step, state=state, conflicts=n,
                                        target_changed='' if not step else int(base!=new),
                                        base_sha256=digest(new.encode()),
                                        result_sha256=digest(personal.encode()) if personal else ''))
                    base = new
                    if state != 'stopped':
                        delta = difflib.unified_diff(new.splitlines(True), personal.splitlines(True),
                                                    fromfile='a/_pytest/main.py', tofile='b/_pytest/main.py')
                        (out/f'pytest-{version}.diff').write_bytes(''.join(delta).encode())
                    if blocked:
                        continue
                    path.write_bytes(personal.encode())
                jobs.append((project, version, step, arm, root))
    write_csv(out/'merges.csv', history)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = [r for batch in pool.map(execute, jobs) for r in batch]
    rich = [r for r in results if r['project']=='rich']
    tests = [r for r in results if r['project']=='pytest']
    for r in rich:
        r['native_ok'] = int(r['expected']==r['observed'] and r['same_styles'] and r['same_text'])
    refs = {(r['version'],r['case']):r['exit_code'] for r in tests if r['arm']=='upstream' and not r['enabled']}
    for r in tests:
        code = refs[r['version'],r['case']]
        r['reference'] = code
        for policy, scope in [('narrow', ('empty', 'helpers')), ('wide', ('empty','helpers','filtered'))]:
            expected = 0 if r['enabled'] and r['case'] in scope else code
            r[policy+'_expected'] = expected
            r[policy+'_ok'] = int(r['exit_code']==expected)
    write_csv(out/'rich.csv', rich)
    write_csv(out/'pytest.csv', tests)
    summary = []
    for step in range(7):
        for arm in ARMS:
            sub = [r for r in tests if r['step']==step and r['arm']==arm]
            if not sub:
                continue
            summary.append(dict(version=sub[0]['version'], step=step, arm=arm, checks=len(sub),
                off_matches=int(all(r['exit_code']==r['reference'] for r in sub if not r['enabled'])),
                narrow_fail='|'.join(r['case'] for r in sub if not r['narrow_ok']),
                wide_fail='|'.join(r['case'] for r in sub if not r['wide_ok'])))
    write_csv(out/'summary.csv', summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('wheels', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.wheels, args.out, Path(tmp), args.workers)
