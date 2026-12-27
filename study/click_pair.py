"""Post hoc comparison of two behavior-matched starting patches under an explicit-option contract."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import difflib
from pathlib import Path
import sys
import tempfile

from boundary import CLICK, invoke
from sources import ROOT, HERE, write_csv, digest
sys.path.insert(0, str(ROOT))
import replay

DIRECT = '(self.show_default or ctx.show_default)'
OLD_OPTION = 'show_default: t.Union[bool, str] = False,'
DISTINCT_OPTION = 'show_default: t.Union[bool, str, None] = None,'
PROBE = "import sys\nsys.argv=['','click']\n" + (ROOT/'probe.py').read_text(encoding='utf8')
STRICT = '''(
                self.show_default or ctx.show_default
                or (self.show_default is None and ctx.show_default is None)
            )'''
ANCHOR = '        if self.hidden:\n            return None\n\n        any_prefix_is_slash = False'
LOCAL = '''        if self.hidden:
            return None

        if self.show_default is None and ctx.show_default is None:
            from copy import copy
            ctx = copy(ctx)
            ctx.show_default = True

        any_prefix_is_slash = False'''
# Extra probes do not influence the repair trigger. Include the precise disputed assertion,
# a help string, explicit true/false policy, a shared context and inheritance.
MORE = r'''
import click,json
from pathlib import Path
assert Path(click.__file__).resolve().is_relative_to(Path.cwd())
cmd=click.Command("review")
def display(ctx, policy=None, n=1):
    return click.Option(["-a"],default=n,help="value",show_default=policy).get_help_record(ctx)[1]
ctx=click.Context(cmd)
parent_off=click.Context(cmd,show_default=False)
child_off=click.Context(cmd,parent=parent_off)
parent_on=click.Context(cmd,show_default=True)
child_on=click.Context(cmd,parent=parent_on)
print(json.dumps(dict(implicit=display(ctx), explicit_off=display(ctx,False),
    explicit_true=display(ctx,True), text=display(ctx,'system default'),
    context_after=ctx.show_default, inherited_off=display(child_off),
    inherited_on_explicit_off=display(child_on,False))))
'''


def start(arm, new, distinguish=True):
    if distinguish and OLD_OPTION in new:
        new = replay.replace_once(new, OLD_OPTION, DISTINCT_OPTION)
    if arm=='expression':
        return replay.replace_once(new, DIRECT, STRICT)
    return replay.replace_once(new, ANCHOR, LOCAL)


def prepare(tmp, out):
    jobs, timeline, seen = [], [], {}
    versions = replay.MANIFEST['click']['versions']
    for i,v in enumerate(versions):
        folder = tmp/v['tag']
        folder.mkdir()
        replay.unpack('click',v,folder)
        new = (folder/replay.MANIFEST['click']['target']).read_text(encoding='utf8')
        def register(source):
            key = (v['tag'],digest(source.encode()))
            if key not in seen:
                seen[key] = len(jobs)
                jobs.append((v,source))
            return seen[key]
        ref = register(new)
        triggers = {}
        def trigger(source):
            if source not in triggers:
                triggers[source] = invoke(folder,source,PROBE,folder/replay.MANIFEST['click']['target'])
            return triggers[source]
        if i==0:
            rejected=[]
            for arm in ('expression','local_context'):
                code=start(arm,new,distinguish=False)
                matrix=invoke(folder,code,CLICK,folder/replay.MANIFEST['click']['target'])
                actual=trigger(code)
                rejected.append(dict(arm=arm,tag=v['tag'],explicit_none=matrix[0][-1],
                                     cli_omitted=actual['sample'][0],visible=int(actual['visible']),
                                     numeric=int(actual['extra'])))
            write_csv(out/'rejected_seeds.csv',rejected)
            states = {(arm,policy):None for arm in ('expression','local_context') for policy in replay.POLICIES}
        for (arm,policy),previous in states.items():
            row = dict(arm=arm,policy=policy,step=i,tag=v['tag'],reference=ref,before='',action='',result=None)
            timeline.append(row)
            if i and previous is None:
                row.update(before='stopped',action='none')
                continue
            candidate, n = ((start(arm,new),0) if i==0 else replay.merge(folder,previous,base,new))
            if n:
                row['before']='conflict'
                text = difflib.unified_diff(new.splitlines(True),candidate.splitlines(True),
                                            fromfile='upstream',tofile='conflict')
                (out/f'{arm}-{v["tag"]}.conflict.txt').write_bytes(''.join(text).encode())
                if policy=='git':
                    states[arm,policy]=None
                    row['action']='stop'
                    continue
            else:
                # Only the previous experiment's visible output is used for the trigger.
                visible = trigger(candidate)['visible']
                row['before']='init' if i==0 else ('clean' if visible else 'silent_loss')
            if n or (policy=='on_behavior' and row['before']=='silent_loss'):
                # Same frozen resolver in every arm. Rebuild on the target pristine source.
                candidate = replay.repair('click',start('local_context',new))
                row['action']='repair'
            else:
                row['action']='keep' if i else 'seed'
            if row['action'] in ('repair','seed'):
                delta = difflib.unified_diff(new.splitlines(True),candidate.splitlines(True),
                                             fromfile='a/src/click/core.py',tofile='b/src/click/core.py')
                (out/f'{arm}-{v["tag"]}.diff').write_bytes(''.join(delta).encode())
            states[arm,policy]=candidate
            row['result']=register(candidate)
        base = new
    return jobs, timeline


def evaluate(job):
    version,source = job
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        replay.unpack('click',version,folder)
        target = folder/replay.MANIFEST['click']['target']
        observed = replay.evaluate('click',folder,target,source)
        matrix = invoke(folder,source,CLICK,target)
        extra = invoke(folder,source,MORE,target)
        probe_match = ('[default: False]' in matrix[0][-1])==observed['visible']
        if not probe_match:
            raise ValueError((version['tag'],observed, matrix[0]))
        return observed,matrix,extra


def score(ref, actual):
    base,up,more_ref=ref
    observation,matrix,more=actual
    if base['failed'] or base['visible'] or base['extra']:
        raise ValueError(base)
    problems=[]
    for line, official in zip(matrix,up,strict=True):
        kind,ctx,option,text=line
        if line[:3]!=official[:3]:
            raise ValueError(line)
        expected=official[3]
        if ctx!='False' and option=='None':
            expected='Value.  [default: '+('False' if kind=='flag' else '3')+']'
        if text!=expected:
            problems.append('/'.join(line[:3]))
    expected_more = dict(more_ref,implicit='value  [default: 1]')
    extra_problems = [k for k in expected_more if more[k]!=expected_more[k]]
    ok = (observation['visible'] and observation['extra'] and observation['controls']==base['controls']
          and observation['tests']==base['tests'] and not observation['unexpected']
          and not problems and not extra_problems)
    return dict(after='ok' if ok else 'failed',tests=observation['tests'],
                raw_failures='|'.join(observation['failed']),visible=int(observation['visible']),
                matrix_failures='|'.join(problems),extra_failures='|'.join(extra_problems),
                controls_equal=int(observation['controls']==base['controls']))


def run(out):
    import json
    import itertools
    replay.verify_edits()
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        jobs, rows = prepare(Path(tmp),out)
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(evaluate,jobs))
    observations = {str(i):dict(tag=v['tag'],sha256=digest(source.encode()),legacy=record[0],
                                matrix=record[1],extended=record[2])
                    for i,((v,source),record) in enumerate(zip(jobs,records,strict=True))}
    (out/'observations.json').write_bytes((json.dumps(observations,indent=2,ensure_ascii=False)+'\n').encode())
    summary=[]
    for row in rows:
        if row['result'] is None:
            row.update(after='blocked' if row['action']=='stop' else 'stopped')
        else:
            row.update(score(records[row['reference']],records[row['result']]))
    for arm in ('expression','local_context'):
        for policy in replay.POLICIES:
            path=[r for r in rows if r['arm']==arm and r['policy']==policy]
            passed = path[0]['after']=='ok'
            prefix = len(list(itertools.takewhile(lambda r:r['after']=='ok',path[1:]))) if passed else ''
            summary.append(dict(arm=arm,policy=policy,seed_ok=int(passed),prefix=prefix,
                repairs=sum(r['action']=='repair' for r in path),
                first_event=next((r['tag'] for r in path if r['after']!='ok'),'')))
    write_csv(out/'trace.csv',rows)
    write_csv(out/'summary.csv',summary)
    print(summary)
    first,second = (records[rows[i]['result']] for i in [0,3])
    if first!=second or not all(r['seed_ok'] for r in summary):
        raise ValueError('Starting versions are not eligible for a paired comparison.')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    args=ap.parse_args()
    run(args.out)
