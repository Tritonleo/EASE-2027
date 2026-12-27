"""Re-score known observations under published logical conditions and two policies.

The equality checks are finite adaptations, not runs of SafeMerge, TOM or SAM.
The local Click fallback candidate is a constructed counterfactual.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import difflib
import json
from pathlib import Path
import re
import sys
import tempfile

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parent
sys.path.insert(0, str(STUDY))
import click_pair as pair
from boundary import invoke
from sources import digest, write_csv
import replay

PAIR = STUDY/'click_pair_results'
WITNESS = ROOT/'validation'/'release_check.json'
FROZEN = HERE/'observations'
STATES = ['official_802', 'personal_802', 'official_803', 'personal_803',
          'official_804', 'personal_804', 'official_810', 'merged', 'wide', 'narrow']
CANDIDATES = STATES[-3:]

CLI = r"""
from pathlib import Path
import click, json
from click.testing import CliRunner
assert Path(click.__file__).resolve().is_relative_to(Path.cwd())
def help_line(context,option):
    settings={} if context is None else dict(show_default=context)
    kw={} if option is None else dict(show_default=option)
    @click.command(context_settings=settings)
    @click.option('--preview',is_flag=True,default=False,help='Inspect.',**kw)
    def demo(preview):
        click.echo(str(preview))
    r=CliRunner().invoke(demo,['--help'])
    assert not r.exit_code, r.exception
    line,=[s.strip() for s in r.output.splitlines() if '--preview' in s]
    return [str(context),str(option),line]
print(json.dumps([help_line(ctx,opt) for ctx,opt in [(None,None),(True,None),
    (False,None),(True,True),(True,False)]]))
"""


def require(value, context):
    if not value:
        raise ValueError(context)


def read_csv(path):
    with path.open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)+'\n').encode())


def conditions(o, p, u, c):
    # Sousa et al., Def. 4.4, evaluated on one observation, with equality.
    scf = ((o == p or c == p) and (o == u or c == u)
           and (not (o == p == u) or c == o))
    # Ji et al., Def. 3.1, exact assertions derived from P, U and C.
    lost_p = o != p and c != p
    lost_u = o != u and c != u
    unexpected = c != p and c != u
    # Da Silva et al., Sect. 3.1.5. A possible test here is x == anchor.
    def sam_alarm(anchor):
        b,l,r,m = (value == anchor for value in (o,p,u,c))
        return (not b and (l or r) and not m) or (b and l and r and not m)
    sam = any(sam_alarm(value) for value in (o,p,u))
    return dict(scf_alarm=int(not scf), tom_lost_personal=int(lost_p),
                tom_lost_upstream=int(lost_u), tom_novel=int(unexpected),
                tom_alarm=int(lost_p or lost_u or unexpected), sam_alarm=int(sam))


def scoped(ctx, opt, policy):
    require(policy in ('wide','narrow'), policy)
    return opt == 'None' and (ctx == 'None' or (policy == 'wide' and ctx == 'True'))


def expected(group, official, policy):
    kind,ctx,opt,label = group
    if not scoped(ctx, opt, policy):
        return official
    value = '3' if kind == 'numeric' else 'False'
    return label+'  [default: '+value+']'


def source_jobs(out):
    # Rebuild the actual B chain. Check the hashes and tests against the record
    # instead of trusting an unverified label such as "fixed".
    trace = read_csv(PAIR/'trace.csv')
    previous = base = None
    jobs = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for step,v in enumerate(replay.MANIFEST['click']['versions'][:4]):
            folder = root/v['tag']
            folder.mkdir()
            replay.unpack('click',v,folder)
            up = (folder/replay.MANIFEST['click']['target']).read_text(encoding='utf8')
            def lookup(policy):
                row, = [r for r in trace if r['step']==str(step) and r['arm']=='local_context'
                        and r['policy']==policy]
                return row
            record=lookup('git')
            if step == 0:
                private=pair.start('local_context',up)
            else:
                private,n=replay.merge(folder,previous,base,up)
                require(n==0, 'B must merge cleanly')
            base,previous=up,private
            jobs[STATES[step*2]]=(v,up,record['reference'])
            jobs[STATES[step*2+1]]=(v,private,record['result'])
        wide=replay.repair('click',pair.start('local_context',up))
        jobs['wide']=(v,wide,lookup('on_behavior')['result'])
        guard='        if self.show_default is None and ctx.show_default is None:\n'
        narrow=replay.replace_once(wide,guard,
            '        personal_fallback = self.show_default is None and ctx.show_default is None\n'
            '        if personal_fallback:\n')
        narrow=replay.replace_once(narrow,replay.EDITS['click_repair'],
                                    "default_string = str(default_value) if personal_fallback else ''")
        jobs['narrow']=(v,narrow,None)
        patch=difflib.unified_diff(wide.splitlines(True),narrow.splitlines(True),
                                  fromfile='wide/src/click/core.py', tofile='narrow/src/click/core.py')
        (out/'narrow-vs-wide.diff').write_bytes(''.join(patch).encode())
    return jobs


def observe(job):
    v,src,record=job
    legacy,matrix,extended=pair.evaluate((v,src))
    result=dict(tag=v['tag'],sha256=digest(src.encode()),legacy=legacy,matrix=matrix,extended=extended)
    if record is not None:
        require(result==read(PAIR/'observations.json')[record], ('reference changed',record))
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        replay.unpack('click',v,folder)
        cli=invoke(folder,src,CLI,folder/replay.MANIFEST['click']['target'])
    return dict(result,record=record,cli=cli)


def click_views(data):
    matrix=data['matrix']
    require(len(matrix)==18 and len(data['cli'])==5, 'test count')
    result={}
    for kind,ctx,opt,txt in matrix:
        result['matrix',kind,ctx,opt]=('Value.',txt)
    for ctx,opt,txt in data['cli']:
        require(txt.startswith('--preview') and 'Inspect.' in txt,txt)
        result['cli','flag',ctx,opt]=('Inspect.',txt[txt.index('Inspect.'):])
    require(len(result)==23, 'duplicate key')
    return result


def row(task,candidate,granularity,case,values):
    o,p,u,c=values
    return dict(task=task,candidate=candidate,granularity=granularity,case=case,
                **dict(zip(['O','P','U','C'],[json.dumps(v,ensure_ascii=False) for v in values])),
                **conditions(o,p,u,c))


def tables(raw):
    rows,summary,early=[],[],[]
    originals=read(PAIR/'observations.json')
    require(set(raw)==set(STATES), 'snapshot coverage')
    for key in STATES[:-1]:
        obj=raw[key]
        require({k:v for k,v in obj.items() if k not in ('record','cli')}==originals[obj['record']],key)
    views={key:click_views(obj) for key,obj in raw.items()}
    keys=views['official_804'].keys()
    for state in STATES:
        require(views[state].keys()==keys, 'different input inventories')
    for tag in ['802','803','804']:
        for key in keys:
            group,kind,ctx,opt=key
            base,official=views['official_'+tag][key]
            actual=views['personal_'+tag][key][1]
            y=[expected((kind,ctx,opt,base),official,s) for s in ('wide','narrow')]
            early.append(dict(tag=raw['official_'+tag]['tag'],entry=group,case='/'.join(key[1:]),
                              actual=actual,wide=y[0],narrow=y[1],
                              policies_differ=int(y[0]!=y[1]),agrees_both=int(actual==y[0]==y[1])))
    for candidate in CANDIDATES:
        start=len(rows)
        for key in keys:
            group,kind,ctx,opt=key
            vals=[views[v][key][1] for v in ('official_804','personal_804','official_810',candidate)]
            r=row('Click',candidate,group,'/'.join(key[1:]),vals)
            for policy in ('wide','narrow'):
                goal=expected((kind,ctx,opt,views[candidate][key][0]),vals[2],policy)
                r[policy+'_mismatch']=int(vals[3]!=goal)
            rows.append(r)
        orig=raw[candidate]['legacy']
        for level in ('matrix','cli'):
            subset=[r for r in rows[start:] if r['granularity']==level]
            def report(col):
                return '|'.join(r['case'] for r in subset if r[col])
            summary.append(dict(candidate=candidate,entry=level,observations=len(subset),
                                visible=int(orig['visible']),numeric=int(orig['extra']),
                                upstream_tests=orig['tests'],upstream_failures='|'.join(orig['failed']),
                                **{k:report(k) for k in ('scf_alarm','tom_alarm','sam_alarm',
                                                         'wide_mismatch','narrow_mismatch')}))
    return rows,summary,early


def markdown():
    data=read(WITNESS)
    obs=data['outputs']
    rows=[]
    def split(text):
        pattern=r'<img src="([^"]*)">'
        src,=re.findall(pattern,text)
        return dict(html=text,src=src,surroundings=re.sub(pattern,'<img>',text))
    for task in ('M1','M2'):
        for arm in ('source','adapter'):
            for pos,name in enumerate(('image','combined')):
                vals=[split(obs[f'{task}-{step}-{branch}'][pos]) for step,branch in
                      [(1,'official'),(1,arm),(2,'official'),(2,arm)]]
                for field in vals[0]:
                    r=row(task,arm,field,name,[v[field] for v in vals])
                    r['expected_match']=int(vals[3][field]==split(data['expectations'][task][pos])[field])
                    rows.append(r)
    return rows


def build(out,rerun):
    if rerun:
        jobs=source_jobs(out)
        with ThreadPoolExecutor(max_workers=3) as pool:
            raw=dict(zip(jobs,pool.map(observe,jobs.values()),strict=True))
        write(out/'click.json',raw)
    else:
        raw=read(FROZEN/'click.json')
    rows,summary,early=tables(raw)
    write_csv(out/'click-cells.csv',rows)
    write_csv(out/'click-summary.csv',summary)
    write_csv(out/'history.csv',early)
    write_csv(out/'markdown.csv',markdown())
    print('Old releases:',len(early),'observations,',sum(r['policies_differ'] for r in early),
          'policy differences,',sum(r['agrees_both'] for r in early),'agree with both')
    for s in summary:
        print(s['candidate'],s['entry'],[s[k] for k in
              ('upstream_failures','scf_alarm','wide_mismatch','narrow_mismatch')])


def verify(out):
    for path in out.iterdir():
        require(path.read_bytes()==(FROZEN/path.name).read_bytes(),path.name)
    print('Compared with stored results:',len(list(out.iterdir())),'files')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run',type=Path,help='Rebuild all candidates in a new directory.')
    ap.add_argument('--check',action='store_true',help='Compare a new run against frozen outputs.')
    args=ap.parse_args()
    if args.run:
        args.run.mkdir(exist_ok=False,parents=True)
        build(args.run,True)
        if args.check:
            verify(args.run)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp),False)
            verify(Path(tmp))
