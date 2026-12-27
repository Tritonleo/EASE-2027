"""Check legacy reproduction, trace links, masks, and the integrity of both pilots."""
import argparse
import ast
import csv
import json
from pathlib import Path
from collections import Counter
import itertools
import sys
import tempfile
from sources import HERE, ROOT, digest, write_csv

sys.path.insert(0,str(ROOT))
import replay


def check(value, msg):
    if not value:
        raise ValueError(msg)


def read_csv(path):
    with path.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def compare(original, local):
    rows = []
    dirs = [{p.name:p for p in d.iterdir() if p.is_file()} for d in (original,local)]
    check(dirs[0].keys()==dirs[1].keys(), 'Different file sets')
    for name in sorted(dirs[0]):
        a,b = [d[name].read_bytes() for d in dirs]
        check(a.replace(b'\r\n',b'\n')==b.replace(b'\r\n',b'\n'),name)
        rows.append(dict(name=name, identical_bytes=int(a==b),same_after_crlf_to_lf=1,
                         original_sha256=digest(a),local_sha256=digest(b)))
    return rows


def original_data(reproduced,out):
    replay.verify_edits()
    write_csv(out/'comparison.csv',compare(ROOT/'results', reproduced))
    trace = read_csv(reproduced/'trace.csv')
    obs = json.loads((reproduced/'observations.json').read_bytes())
    index = {(r['project'],r['policy'],int(r['step'])):r for r in trace}
    check(len(index)==len(trace)==63 and len(obs)==46,'Unexpected legacy design')
    links = {r[k] for r in trace for k in ['reference','before_key','after_key'] if r[k]}
    check(links==obs.keys(),'Dangling observations')
    provenance = {(r['project'],r['tag']):r for r in read_csv(HERE/'provenance.csv')}
    summary, transitions = [], []
    unique = set()
    all_files = 0
    for p,c in replay.MANIFEST.items():
        prev = None
        for i,v in enumerate(c['versions']):
            tag = v['tag']
            origin = provenance[p,tag]
            check(origin['sha']==v['sha'] and origin['tag_ok']==origin['subset_ok']=='True'
                  and origin['ancestry']==('verified' if i else 'start'),origin)
            check(origin['previous']==('' if not i else c['versions'][i-1]['sha']),origin)
            with tempfile.TemporaryDirectory() as d:
                folder=Path(d)
                replay.unpack(p,v,folder)
                members=[f for f in folder.rglob('*') if f.is_file()]
                all_files += len(members)
                check(len(members)==int(origin['files']),tag)
                for member in members:
                    if member.suffix=='.py':
                        content = member.read_bytes()
                        if content not in unique:
                            ast.parse(content)
                            unique.add(content)
                target = (folder/c['target']).read_text(encoding='utf8')
            rows = [index[p,pol,i] for pol in replay.POLICIES]
            key = f'{p}-{tag}-'+digest(target.encode())[:12]
            ref = obs[key]
            check(not ref['failed'],key)
            if i == 0:
                check(len({r['after_key'] for r in rows})==1 and all(r['after']=='ok' for r in rows),key)
            for r in rows:
                check(r['reference']==key and r['tag']==tag,r)
                if not r['after_key']:
                    check(r['after'] in ('blocked','stopped') and not r['tests'],r)
                    continue
                a=obs[r['after_key']]
                controls = ref['controls']==a['controls'] and ref['tests']==a['tests']
                unexpected=[n for n in a['failed'] if n!=replay.OVERLAP[p]]
                ok = controls and a['visible'] and a['extra'] and not unexpected
                check(r['after']==('ok' if ok else 'failed') and a['unexpected']==unexpected,r)
                check([r[x] for x in ('visible','extra','controls_ok','tests')]==
                      [str(int(x)) for x in (a['visible'],a['extra'],controls,a['tests'])],r)
                check(r['raw_failures']=='|'.join(a['failed']) and r['unexpected']=='|'.join(unexpected),r)
                if r['before_key'] and i:
                    check(r['before']==('clean' if obs[r['before_key']]['visible'] else 'silent_loss'),r)
                if r['action']=='keep':
                    check(r['before_key']==r['after_key'],r)
            if prev:
                delta=[k for k in ref['controls'] if prev['controls'].get(k)!=ref['controls'][k]]
                transitions.append(dict(project=p,from_tag=c['versions'][i-1]['tag'],to_tag=tag,
                    changed_target=int(prev_target!=target),different_controls='|'.join(delta),
                    original_observations=int(bool(delta))))
            prev,prev_target=ref,target
        for policy in replay.POLICIES:
            seq=[index[p,policy,i] for i in range(1,len(c['versions']))]
            prefix=len(list(itertools.takewhile(lambda r:r['after']=='ok',seq)))
            count=Counter(r['after'] for r in seq)
            summary.append(dict(project=p,policy=policy,prefix=prefix,planned=len(seq),
                qualified=count['ok'],failed=count['failed'],blocked=count['blocked'],
                stopped=count['stopped'],repairs=sum(r['action']=='repair' for r in seq),
                first_event=seq[prefix]['tag'] if prefix<len(seq) else '',
                right_censored=int(prefix==len(seq))))
    write_csv(out/'chains.csv',summary)
    write_csv(out/'transitions.csv',transitions)
    logs = [json.loads((ROOT/(f+'.json')).read_bytes()) for f in ('generations','retry','multiline')]
    check([len(x['edits']) for x in logs]==[5,3,3], 'Model attempts')
    check(len({(x['model'],x['sha256'],x['seed'],x['temperature']) for x in logs})==1,'Model identity')
    attempts = []
    for name,log in zip(('generations','retry','multiline'),logs):
        for task,record in log['edits'].items():
            counts = record['usage']
            check(counts['total_tokens']==counts['prompt_tokens']+counts['completion_tokens'],task)
            selected = ('generations' if task.startswith('tqdm') else 'multiline')==name
            attempts.append(dict(round=name,task=task,selected=int(selected),**counts))
    write_csv(out/'attempts.csv',attempts)
    print('Legacy:',len(trace),'rows,',len(obs),'observations,',len(transitions),'transitions,',
          sum(1-r['changed_target'] for r in transitions),'unchanged targets,',
          all_files,'files,',len(unique),'distinct Python contents')
    return trace


def check_pair(pair):
    rows=read_csv(pair/'trace.csv')
    records=json.loads((pair/'observations.json').read_bytes())
    check(len(rows)==42 and len(records)==21, 'Click paired coverage')
    check(all(r['visible']==r['numeric']=='0' for r in read_csv(pair/'rejected_seeds.csv')),
          'Unexpected result of omitted parameter check')
    starts=[records[r['result']] for r in rows if r['step']=='0']
    check(len({s['sha256'] for s in starts})==2, 'Need two distinct source files')
    check(all(s[k]==starts[0][k] for s in starts for k in ('legacy','matrix','extended')),
          'Unequal starts')
    for r in rows:
        check(records[r['reference']]['tag']==r['tag'],r)
        if not r['result']:
            check(r['after'] in ('stopped','blocked'),r)
            continue
        actual = records[r['result']]
        check(actual['tag']==r['tag'] and str(int(actual['legacy']['visible']))==r['visible'],r)
        if r['after']=='ok':
            check(not (r['matrix_failures'] or r['extra_failures'] or actual['legacy']['unexpected'])
                  and r['visible']==r['controls_equal']=='1' and actual['legacy']['extra'],r)
    summary=read_csv(pair/'summary.csv')
    check(len(summary)==6,'Missing arms')
    for s in summary:
        chain=[r for r in rows if r['arm']==s['arm'] and r['policy']==s['policy']]
        check([int(r['step']) for r in chain]==list(range(7)) and chain[0]['after']=='ok',s)
        prefix=len(list(itertools.takewhile(lambda r:r['after']=='ok',chain[1:])))
        check(prefix==int(s['prefix']) and
              sum(r['action']=='repair' for r in chain)==int(s['repairs']),s)
    print('Click pair: 2 distinct, behavior-matched starts, 6 paths, 42 rows')


def additional(trace, diagnostics, pilot):
    frame = read_csv(HERE/'frame.csv')
    plan = digest((HERE/'screening_plan.json').read_bytes().replace(b'\r\n',b'\n'))
    check(all(x['plan_sha256']==plan for x in frame),'Plan hash')
    screened=read_csv(HERE/'screening.csv')
    check([(r['repo'],r['number']) for r in screened]==
          [(r['repo'],r['number']) for r in frame if r['screen']=='review'],'Issue order')
    print('Screen:',len(frame),Counter(r['decision'] for r in screened))
    click=read_csv(diagnostics/'click_boundary.csv')
    slug=read_csv(diagnostics/'slug_boundary.csv')
    hashes={r['after_key'] for r in trace}
    check(len(click)==198 and len(slug)==14,'Diagnostic coverage')
    for r in click:
        check('click-'+r['tag']+'-'+r['source_sha256'][:12] in hashes, r)
    check(all(r['legacy_ok']=='1' and (r['new_ok']=='1')==(r['arm']=='original_patch')
              for r in slug), 'Slug reproduction failed')
    print('Click:',Counter((r['arm'],r['context_on_ok'],r['option_protected_ok']) for r in click))
    lineage=read_csv(HERE/'lineage.csv')
    wheels=read_csv(HERE/'wheels.csv')
    check(len(lineage)==len(wheels)==14,'Missing release')
    for a,b in zip(lineage,wheels,strict=True):
        check(all(a[k]==b[k] for k in b) and a['source_match']=='True',a)
    print('Tags:',Counter(r['ancestry'] for r in lineage))
    rich=read_csv(pilot/'rich.csv')
    tests=read_csv(pilot/'pytest.csv')
    merges=read_csv(pilot/'merges.csv')
    check(len(rich)==21 and all(r['native_ok']=='1' for r in rich),'Rich')
    check(len(tests)==350 and len(merges)==7,'pytest coverage')
    keys={(r['version'],r['arm'],r['case'],r['enabled']):r for r in tests}
    check(len(keys)==len(tests),'Duplicate pytest result')
    for r in tests:
        case,version,arm,on=r['case'],r['version'],r['arm'],r['enabled']
        ref=keys[version,'upstream',case,'0']['exit_code']
        check(ref==r['reference'],r)
        if on=='0':
            check(ref==r['exit_code'],r)
        elif arm=='upstream':
            check(r['flag_rejected']=='1', r)
        else:
            check(r['narrow_ok']==str(int(case!='filtered' or arm!='wide_plugin')),r)
            check(r['wide_ok']==str(int(case!='filtered' or arm=='wide_plugin')),r)
            if arm=='narrow_source':
                check(r['exit_code']==keys[version,'narrow_plugin',case,on]['exit_code'],r)
    update=read_csv(diagnostics/'update.csv')
    check(len(update)==28 and all(r['matches']=='1' for r in update),'Update check')
    print('Pilot:',len(rich),'Rich checks,',len(tests),'pytest calls,',len(update),
          'CLI checks, witness versions:', sorted({r['version'] for r in update if r['distinguishes']=='1'}))


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--replay',type=Path,default=ROOT/'reproduction')
    ap.add_argument('--diagnostics',type=Path,default=HERE/'diagnostics')
    ap.add_argument('--pilot',type=Path,default=HERE/'pilot_results')
    ap.add_argument('--pair',type=Path,default=HERE/'click_pair_results')
    ap.add_argument('--out',type=Path,default=HERE/'audit')
    ap.add_argument('--original-only',action='store_true')
    args=ap.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    trace=original_data(args.replay,args.out)
    if not args.original_only:
        additional(trace,args.diagnostics,args.pilot)
        check_pair(args.pair)
