"""Post hoc differential update check using actual pytest command-line processes."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import os
import subprocess
import sys
import tempfile
import zipfile

from pilot import PLUGIN, WIDE, ARMS, merge, seed
from sources import HERE, digest, write_csv

ENTRY = '''
import sys, os
from pathlib import Path
root=Path(sys.argv.pop(1))
sys.path.insert(0, str(root))
import pytest, _pytest.main
assert Path(_pytest.main.__file__).resolve().is_relative_to(root)
assert pytest.__version__==sys.argv.pop(1)
raise SystemExit(pytest.console_main())
'''


def evaluate(job):
    version, step, arm, root = job
    env = {k:v for k,v in os.environ.items() if not k.startswith(('PYTEST_', 'PYTHON'))}
    env['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
    args = ['--config-file', 'local.ini', '-p', 'no:cacheprovider', '-q']
    if arm.endswith('_plugin'):
        args.extend(['-p', 'preference'])
    if arm!='upstream':
        args.append('--exit-0-if-no-units')
    with tempfile.TemporaryDirectory() as d:
        # Without reading local.ini, the default filename pattern cannot discover this file.
        # A missing test disguised as success would fail the check for "1 passed".
        Path(d,'local.ini').write_text('[pytest]\npython_files = custom_*.py\n', encoding='utf8')
        Path(d,'custom_probe.py').write_text('def test_sentinel(): assert 2+2 == 4\n', encoding='utf8')
        run = subprocess.run([sys.executable,'-I','-B','-X','utf8','-c',ENTRY,str(root),version,*args],
                             cwd=d, env=env, encoding='utf8', capture_output=True, timeout=90)
        log = run.stderr + run.stdout
        if run.returncode==0 and '1 passed' in log:
            status='accepted_and_collected'
        elif run.returncode==4 and 'unrecognized arguments' in log and '--config-file' in log:
            status='unsupported'
        else:
            raise RuntimeError((version, arm, log))
        return dict(version=version,step=step,arm=arm,exit_code=run.returncode,status=status)


def run(wheels, out, folder):
    rows = list(csv.DictReader((HERE/'wheels.csv').open(encoding='utf8')))
    jobs = []
    base, personal = None, None
    for row in rows:
        if row['project']!='pytest':
            continue
        version, step = row['version'], int(row['step'])
        wheel = wheels/row['filename']
        if digest(wheel.read_bytes())!=row['sha256']:
            raise ValueError(wheel)
        for arm in ARMS:
            root = folder/version/arm
            with zipfile.ZipFile(wheel) as z:
                z.extractall(root)
            if arm.endswith('_plugin'):
                (root/'preference.py').write_bytes((WIDE if arm=='wide_plugin' else PLUGIN).encode())
            if arm=='narrow_source':
                target = root/'_pytest/main.py'
                new = target.read_text(encoding='utf8')
                if step:
                    personal, n = merge(root, personal, base, new)
                    if n:
                        raise RuntimeError('Unexpected conflict in frozen task')
                else:
                    personal = seed(new)
                base = new
                target.write_bytes(personal.encode())
            jobs.append((version, step, arm, root))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(evaluate, jobs))
    ref = {r['step']:r['status'] for r in results if r['arm']=='upstream'}
    for r in results:
        i = r['step']
        r['distinguishes'] = int(i>0 and ref[i]!=ref[i-1])
        r['matches'] = int(ref[i]==r['status'])
    out.mkdir(exist_ok=True,parents=True)
    write_csv(out/'update.csv',results)
    print(ref)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('wheels',type=Path)
    ap.add_argument('out',type=Path)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.wheels, args.out, Path(tmp))
