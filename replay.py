"""Replay three maintenance policies using reviewed, frozen model edits. No network."""
import argparse
import csv
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE / 'upstream'
MANIFEST = json.loads((UPSTREAM/'manifest.json').read_text())
POLICIES = ['git', 'on_conflict', 'on_behavior']
# Deliberate scope changes. Report the original upstream failures in every row.
OVERLAP = {'click': 'test_show_default_precedence[None-None-False]',
           'slug': 'test_defaults', 'tqdm': 'test_format_interval'}
SUITES = {
    'click': ['tests/test_options.py', '-k',
              'show_default or default_boolean_flag or test_prefixes or test_multiple_default_help'],
    'slug': ['test.py', '-k', 'TestSlugify or TestUtils or test_valued_arguments or test_defaults'],
    'tqdm': ['tests/tests_tqdm.py', '-k',
             'test_format_num or test_si_format or test_bar_formatspec or test_format_interval']
}
# Literal, human-reviewed selections. No arbitrary model response is evaluated.
EDITS = {
    'click_init': 'self.show_default = True if show_default is None else show_default',
    'slug_init': "CLI_SEPARATOR = '_'",
    'tqdm_init': "'{0:02d}:{1:02d}:{2:02d}'.format(h, m, s)",
    'click_repair': "default_string = str(default_value) if self.show_default is None else ''",
    'tqdm_repair': "f'{h:02d}:{m:02d}:{s:02d}'"
}


def verify_edits():
    for name, code in EDITS.items():
        source = 'generations' if name.startswith('tqdm') else 'multiline'
        raw = json.loads((HERE/f'{source}.json').read_text())['edits'][name]['raw']
        if code != raw.removeprefix('```python\n').removesuffix('\n```'):
            raise ValueError(f'Unexpected model output for {name}')


def replace_once(code, old, new):
    if code.count(old) != 1:
        raise ValueError(f'Expected one occurrence of {old!r}')
    return code.replace(old, new)


def initial(project, text):
    edit = EDITS[project+'_init']
    if project == 'click':
        return replace_once(text, 'self.show_default: t.Optional[bool] = show_default', edit)
    if project == 'slug':
        arg = '    parser.add_argument("--separator"'
        text = replace_once(text, arg, '    '+edit+'\n'+arg)
        text = replace_once(text, 'default=DEFAULT_SEPARATOR,', 'default=CLI_SEPARATOR,')
        return replace_once(text, ' + DEFAULT_SEPARATOR)', ' + CLI_SEPARATOR)')
    begin = text.index('        if h:\n', text.index('    def format_interval('))
    end = text.index('\n\n', begin)
    return text[:begin] + '        return ' + edit + text[end:]


def repair(project, text):
    edit = EDITS[project+'_repair']
    if project == 'click':
        anchor = 'elif self.is_bool_flag and not self.secondary_opts and not default_value:\n                '
        return replace_once(text, anchor+'default_string = ""', anchor+edit)
    if project == 'tqdm':
        return replace_once(text, "f'{h:d}:{m:02d}:{s:02d}' if h else f'{m:02d}:{s:02d}'", edit)
    raise ValueError('No pre-recorded repair here')


def unpack(project, version, folder):
    source_hash = hashlib.sha256()
    with tarfile.open(UPSTREAM / f"{project}-{version['tag']}.tar.xz") as source:
        for item in source:
            if not item.isfile():
                raise ValueError(item.name)
            code = source.extractfile(item).read()
            source_hash.update(item.name.encode()+b'\0'+hashlib.sha256(code).digest())
        if source_hash.hexdigest() != version['source_sha256']:
            raise ValueError('Invalid snapshot')
        source.extractall(folder, filter='data')


def merge(folder, personal, base, new):
    for filename, text in [('personal', personal), ('base', base), ('new', new)]:
        (folder/filename).write_text(text)
    r = sp.run(['git', 'merge-file', '-p', 'personal', 'base', 'new'], cwd=folder,
               text=True, capture_output=True, timeout=10)
    if not 0 <= r.returncode <= 127:
        raise RuntimeError(r.stderr)
    return r.stdout, r.returncode


def evaluate(project, folder, target, source):
    target.write_text(source)
    env = os.environ.copy()
    env.update(PYTHONPATH=str(folder/'src' if project == 'click' else folder),
               PYTHONDONTWRITEBYTECODE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
               PYTEST_ADDOPTS='', LC_ALL='C.UTF-8', COLUMNS='100', TERM='dumb')
    for name in list(env):
        if name.startswith('TQDM_'):
            del env[name]
    def invoke(*args):
        return sp.run([sys.executable, *args], cwd=folder, env=env, text=True,
                      capture_output=True, timeout=40)
    r = invoke(str(HERE/'probe.py'), project)
    if r.returncode:
        raise RuntimeError(r.stderr)
    record = json.loads(r.stdout)
    r = invoke('-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--junitxml=report.xml',
               *SUITES[project])
    if r.returncode not in (0, 1):
        raise RuntimeError(r.stdout + r.stderr)
    tests = ET.parse(folder/'report.xml').findall('.//testcase')
    failed = [t.attrib['name'] for t in tests if t.find('failure') is not None]
    if not tests or any(t.find('error') is not None or t.find('skipped') is not None for t in tests):
        raise RuntimeError(r.stdout)
    record.update(tests=len(tests), failed=failed,
                  unexpected=[f for f in failed if f != OVERLAP[project]])
    return record


def replay(project, output, tmp):
    cases = MANIFEST[project]
    states = {p:None for p in POLICIES}
    rows = []
    cache = {}
    details = {}
    base = None
    for i, version in enumerate(cases['versions']):
        tag = version['tag']
        folder = tmp / tag
        folder.mkdir()
        unpack(project, version, folder)
        target = folder / cases['target']
        new = target.read_text()
        def measure(text):
            key = f"{project}-{tag}-"+hashlib.sha256(text.encode()).hexdigest()[:12]
            if key not in cache:
                cache[key] = evaluate(project, folder, target, text)
                details[key] = cache[key]
            return key, cache[key]
        ref_key, ref = measure(new)
        if ref['failed'] or ref['visible'] or ref['extra']:
            raise ValueError((project, tag, ref))
        for policy in POLICIES:
            row = dict(project=project, step=i, tag=tag, policy=policy,
                       before='', action='', after='', visible='', extra='', controls_ok='',
                       tests='', raw_failures='', unexpected='', reference=ref_key,
                       before_key='', after_key='')
            rows.append(row)
            if i > 0 and states[policy] is None:
                row.update(before='stopped', after='stopped')
                continue
            if i == 0:
                candidate, conflicts = initial(project, new), 0
            else:
                candidate, conflicts = merge(folder, states[policy], base, new)
            if conflicts:
                row['before'] = 'conflict'
                (output/f'{project}-{tag}.conflict.txt').write_text('\n'.join(
                    difflib.unified_diff(new.splitlines(), candidate.splitlines(),
                                         fromfile='upstream', tofile='conflict', lineterm=''))+'\n')
                if policy == 'git':
                    states[policy] = None
                    row.update(after='blocked', action='stop')
                    continue
            else:
                row['before_key'], before = measure(candidate)
                row['before'] = 'init' if i == 0 else ('clean' if before['visible'] else 'silent_loss')
            if conflicts or (policy == 'on_behavior' and row['before'] == 'silent_loss'):
                candidate = repair(project, new if conflicts else candidate)
                row['action'] = 'repair'
            else:
                row['action'] = 'seed' if i == 0 else 'keep'
            key, actual = measure(candidate)
            controls = actual['controls'] == ref['controls'] and ref['tests'] == actual['tests']
            ok = actual['visible'] and actual['extra'] and controls and not actual['unexpected']
            row.update(after='ok' if ok else 'failed', visible=int(actual['visible']),
                       extra=int(actual['extra']), controls_ok=int(controls), tests=actual['tests'],
                       raw_failures='|'.join(actual['failed']), unexpected='|'.join(actual['unexpected']),
                       after_key=key)
            if i == 0 and not ok:
                raise ValueError(f'Invalid initial personalization {row}')
            if i == 0 or row['action'] == 'repair':
                delta = difflib.unified_diff(new.splitlines(True), candidate.splitlines(True),
                                             fromfile='a/'+cases['target'], tofile='b/'+cases['target'])
                (output/f'{project}-{tag}.diff').write_text(''.join(delta))
            # A silent regression is measured, but unobserved by the Git/only-conflict policies.
            states[policy] = candidate
        base = new
    return rows, details


def main(out):
    verify_edits()
    out.mkdir(exist_ok=True, parents=True)
    rows, details = [], {}
    for project in MANIFEST:
        with tempfile.TemporaryDirectory() as temp:
            data, records = replay(project, out, Path(temp))
        rows.extend(data)
        details.update(records)
        for policy in POLICIES:
            seq = [r for r in data if r['policy']==policy and r['step'] > 0]
            print(project, policy, [r['after'] for r in seq], flush=True)
    with (out/'trace.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out/'observations.json').write_text(json.dumps(details, indent=2, ensure_ascii=False)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE/'reproduction')
    main(parser.parse_args().out)
