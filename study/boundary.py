"""Post hoc boundary probes on the original cases. Originals stay unchanged."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from sources import ROOT, HERE, write_csv

# These run only against the unpacked, digest-checked package in a child process.
CLICK = '''
import click, json
from pathlib import Path
assert Path(click.__file__).resolve().is_relative_to(Path.cwd())
rows=[]
for kind in ['flag', 'numeric']:
    for context in [None,False,True]:
        for policy in [None,False,True]:
            ctx = click.Context(click.Command('demo'), show_default=context)
            kw = {'default':False, 'is_flag':True} if kind == 'flag' else {'default':3}
            opt = click.Option(['--sample'], show_default=policy, help='Value.', **kw)
            rows.append((kind, str(context), str(policy), opt.get_help_record(ctx)[1]))
print(json.dumps(rows))
'''
SLUG = '''
import json, contextlib, io
from pathlib import Path
from slugify import __main__ as cli
assert Path(cli.__file__).resolve().is_relative_to(Path.cwd())
def defaults(args):
    return cli.slugify_params(cli.parse_args(['slugify']+args))
def output(args):
    with contextlib.redirect_stdout(io.StringIO()) as stream:
        cli.main(['slugify', 'a'*300] + args)
    return len(stream.getvalue().strip())
print(json.dumps(dict(defaults=defaults([]), limited=defaults(['--max-length','25']),
                      length=output([]), explicit=output(['--max-length','25']))))
'''


def invoke(root, source, script, path):
    path.write_bytes(source.encode())
    env = os.environ.copy()
    env.update(PYTHONPATH=str(root/'src' if (root/'src').exists() else root),
               PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    proc = subprocess.run([sys.executable,'-c',script],cwd=root,env=env,encoding='utf8',
                          timeout=60,capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    return json.loads(proc.stdout)


def check(job):
    import replay
    project, version = job
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        replay.unpack(project, version, root)
        target = root/replay.MANIFEST[project]['target']
        official = target.read_text(encoding='utf8')
        personal = replay.initial(project, official)
        tag = version['tag']
        rows = []
        if project == 'click':
            after = tag.startswith('8.1.')
            ref = invoke(root, official, CLICK, target)
            # Exact replay state checked against before/after hashes by audit.py.
            variants = [('seed_only',personal)]
            if after:
                variants += [('scoped_repair',replay.repair('click',personal))]
            for arm, source in variants:
                got = invoke(root,source,CLICK,target)
                for (kind,c,p,up), obs in zip(ref,got,strict=True):
                    if [kind,c,p]!=obs[:3]:
                        raise RuntimeError(obs)
                    # Alternative contracts: default-on context vs noninterference for explicit options.
                    label = 'False' if kind=='flag' else '3'
                    shown = f'Value.  [default: {label}]'
                    def effective():
                        if p=='None' and c!='False':
                            return shown
                        if c=='None' and p=='False' and not after:
                            return shown
                        return up
                    strict = up if p!='None' else effective()
                    rows.append(dict(tag=tag,arm=arm,source_sha256=replay.hashlib.sha256(source.encode()).hexdigest(),
                        kind=kind,context=c,option=p,official=up,personal=obs[-1],
                        context_on_expected=effective(), option_protected_expected=strict,
                        context_on_ok=int(obs[-1]==effective()), option_protected_ok=int(obs[-1]==strict)))
        else:
            ref = invoke(root,official,SLUG,target)
            mutant = replay.replace_once(personal,'"--max-length", type=int, default=0,',
                                         '"--max-length", type=int, default=256,')
            for arm, source in [('original_patch',personal),('injected_limit',mutant)]:
                r = replay.evaluate(project,root,target,source)
                actual = invoke(root,source,SLUG,target)
                expected = {k:{**v,'separator':'_'} if isinstance(v,dict) else v for k,v in ref.items()}
                guards_ok = actual == expected
                rows.append(dict(tag=tag,arm=arm,tests=r['tests'],failed='|'.join(r['failed']),
                     visible=int(r['visible']),extra=int(r['extra']),controls=r['controls'],
                     unexpected='|'.join(r['unexpected']),official_length=ref['length'],
                     personal_length=actual['length'],explicit_length=actual['explicit'],
                     expected=expected,actual=actual,guard_ok=int(guards_ok)))
            # Compare to a fresh reference, in the same environment.
            baseline = replay.evaluate(project,root,target,official)
            if baseline['failed']:
                raise RuntimeError(baseline)
            for r in rows:
                r['legacy_ok']=int(bool(r['visible'] and r['extra'] and not r['unexpected'] and
                                      r['controls']==baseline['controls'] and r['tests']==baseline['tests']))
                r['new_ok']=int(r['legacy_ok'] and r['guard_ok'])
                for key in ['expected','actual','controls']:
                    r[key] = json.dumps(r[key], ensure_ascii=False,sort_keys=True)
        return project, rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    sys.path.insert(0,str(ROOT))
    import replay
    replay.verify_edits()
    jobs = [(p,v) for p in ['slug','click'] for v in replay.MANIFEST[p]['versions']]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, jobs))
    for p in ('slug','click'):
        rows = [r for project, batch in results if project==p for r in batch]
        write_csv(args.out/f'{p}_boundary.csv',rows)
        print(p,len(rows))
