"""Reproduce into a new directory, leaving all frozen outputs untouched."""
import argparse
import datetime
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT/'.work'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=WORK/('run-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')))
    parser.add_argument('--cache', type=Path, default=WORK/'wheels')
    parser.add_argument('--fetch', action='store_true', help='Allow missing wheels to be retrieved from pinned URLs')
    parser.add_argument('--part', choices=['all','legacy','pilot','short'],default='all')
    args = parser.parse_args()
    if sys.version_info[:2] != (3,12):
        parser.error('Use Python 3.12 to match the local reproduction.')
    out, cache = args.out.resolve(), args.cache.resolve()
    out.mkdir(parents=True,exist_ok=False)
    print('Output',out,flush=True)
    env = os.environ.copy()
    env.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
    for name in ('PYTHONOPTIMIZE','PYTHONPATH','PYTHONHOME','PYTHONIOENCODING'):
        env.pop(name,None)

    def run(script, *params):
        print(script.name,flush=True)
        subprocess.run([sys.executable,'-B','-X','utf8',str(script),*map(str,params)],check=True,
                       cwd=ROOT,env=env)

    reproduction = ROOT/'reproduction'
    if args.part in ('all','legacy'):
        reproduction = out/'reproduction'
        run(ROOT/'replay.py','--out',reproduction)
        run(ROOT/'isolate.py','--out',reproduction)
    if args.part=='legacy':
        run(HERE/'audit.py','--replay',reproduction,'--out',out/'audit','--original-only')
        return
    run(HERE/'click_pair.py',out/'click_pair_results')
    run(HERE/'short.py','--pair',out/'click_pair_results','--check','--out',out/'evidence.md')
    if args.part=='short':
        return
    if args.fetch:
        run(HERE/'releases.py',cache,'--lock',HERE/'wheels.csv')
    run(HERE/'boundary.py',out/'diagnostics')
    run(HERE/'pilot.py',cache,out/'pilot_results')
    run(HERE/'update_check.py',cache,out/'diagnostics')
    run(HERE/'audit.py','--replay',reproduction,'--diagnostics',out/'diagnostics',
        '--pilot',out/'pilot_results','--pair',out/'click_pair_results','--out',out/'audit')
    sys.path.insert(0,str(HERE))
    from audit import compare
    for name in ['diagnostics','pilot_results','click_pair_results']:
        results = compare(HERE/name,out/name)
        print(name,len(results),'files matched after CRLF normalization')


if __name__ == '__main__':
    main()
