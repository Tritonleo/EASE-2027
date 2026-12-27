"""Offline consistency check. Optionally compare a fresh replay byte for byte."""
import argparse
from collections import Counter
from itertools import takewhile
import json
from pathlib import Path
import tempfile

from run import TASKS, load_csv
from releases_v1 import HERE, digest, write_csv
from seeds import FILES
from scoring import grade


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(p):
    return json.loads(p.read_bytes())


def screen():
    plan=digest((HERE/'plan.md').read_bytes().replace(b'\r\n',b'\n'))
    frame=load_csv(HERE/'frame.csv')
    judgments=load_csv(HERE/'screened.csv')
    order=[]
    for c in load_csv(HERE/'counts.csv'):
        repo=c['repo']
        rows=[r for r in frame if r['repo']==repo]
        require(c['plan_sha256']==plan and len(rows)==int(c['frame']),repo)
        selected=[r for r in rows if r['matched']=='1']
        require(len(selected)==int(c['hit']) and int(c['screened'])==len(selected[:15]),repo)
        require([r for r in rows if r['read']=='1']==selected[:15],repo)
        for r in rows:
            require(r['updated']<'2023-01-01' and r['created']<'2023-01-01',repo)
            require(r['rank_sha256']==digest(f"ease-v1|{repo}|{r['number']}".encode()),repo)
        require(sorted(rows,key=lambda r:r['rank_sha256'])==rows,repo)
        order.extend((repo,r['number']) for r in selected[:15])
    require(order==[(j['repo'],j['number']) for j in judgments], 'screening order')
    require(Counter(j['decision'] for j in judgments)==Counter(TASKS+['exclude']*17+['reserve']*37),'screen')
    require(len(frame)==378 and sum(int(r['matched']) for r in frame)==123,'denominators')


def versions():
    rows=load_csv(HERE/'window.csv')
    require([r for r in rows if not int(r['step'])]==load_csv(HERE/'baseline.csv'),'releases')
    chain=load_csv(HERE/'lineage.csv')
    lookup={}
    for p in 'MTP':
        part=[r for r in rows if r['project']==p]
        require([int(r['step']) for r in part]==list(range(7)) and
                part==sorted(part,key=lambda r:r['released']),'order')
        prev=''
        for r,t in zip(part,[t for t in chain if t['project']==p],strict=True):
            require(t['version']==r['version'] and t['previous']==prev and
                    t['relation']==('ancestor' if prev else 'start') and
                    set(t['matching_wheel_files'].split('|'))=={f for k,f in FILES.items() if k[0]==p},t)
            prev=t['sha']
            lookup[p,int(r['step'])]=r['version']
    return lookup


def check(out, extra):
    screen()
    tags=versions()
    base=HERE/'baseline'
    obs=read(out/'observations.json')
    tests=read(out/'suites.json')
    trace=load_csv(out/'trace.csv')
    require([r for r in trace if r['step']=='0']==load_csv(base/'trace.csv'),'baseline trace')
    for name,dat in [('observations',obs),('suites',tests)]:
        for key,value in read(base/(name+'.json')).items():
            require(dat[key]==value,key)
    for f in base.glob('*.diff'):
        require((out/f.name).read_bytes()==f.read_bytes(),f.name)
    by={(r['task'],int(r['step']),r['arm']):r for r in trace}
    require(len(by)==len(trace)==len(obs)==98,'row count')
    missing=set()
    for (task,i,arm),r in by.items():
        key=f'{task}-{i}-{arm}'
        x=obs[key]
        meta=x['meta']
        require((meta['task'],meta['step'],meta['arm'])==(task,i,arm) and
                tags[task[0],i]==meta['version']==r['version'],key)
        require(str(meta.get('changed',''))==r['changed'] and meta.get('stage','')==r['stage'],key)
        if 'actual' not in x:
            require(arm=='source' and task=='M2' and i>=3 and
                    r['state']==r['stage']==('conflict' if i==3 else 'stopped') and
                    all(not r[k] for k in ['visible','held','boundary','eligible','withdrawn','suite']),key)
            continue
        ref=obs[f'{task}-{i}-official']['actual']
        marks=grade(task,x['actual'],ref)
        require(all(str(v)==r[k] for k,v in marks.items()),key)
        require(r['state']==('ok' if marks['eligible'] else 'unmet'),key)
        require(bool(marks['eligible'])==(arm!='official' or task not in FILES),key)
        if arm!='official':
            require(x['withdrawn']==ref and r['withdrawn']=='1',key)
            if arm=='source':
                require(x['actual']==obs[f'{task}-{i}-adapter']['actual'],key)
                if i:
                    prev=obs[f'{task}-{i-1}-source']['meta']
                    require(int(r['changed'])==int(prev['upstream']!=meta['upstream']),key)
        upstream=f'{task[0]}-{i}'
        label=key if arm=='source' else upstream
        require(label==r['suite'],key)
        a,b=tests[upstream],tests[label]
        if task[0]=='P' and i:
            require(a==b==dict(status='missing_test',missing=['tests/test_data.py']) and
                    not r['tests'] and not r['added_failures'],key)
            missing.add(label)
        else:
            require(a['status']==b['status']=='ok' and a['ids']==b['ids'] and
                    not a['failures'] and a['skipped']==b['skipped'] and
                    len(a['skipped'])==(2 if task[0]=='M' else 0),key)
            require(a['count']==b['count']==int(r['tests'])==dict(M=116,T=41,P=142)[task[0]],key)
            require(len(b['failures'])==int(r['added_failures'])==(8 if key=='P1-0-source' else 0),key)
    require(len(missing)==12 and len(tests)==45,'suite coverage')
    drift=[(task,i) for task in TASKS for i in range(1,7)
           if obs[f'{task}-{i}-official']['actual']!=obs[f'{task}-{i-1}-official']['actual']]
    require(drift==[('T2',4)],'upstream output changes')
    for task in FILES:
        for i in range(1,7):
            meta=obs[f'{task}-{i}-source']['meta']
            if meta['stage']=='conflict':
                require(meta['conflicts']==1 and meta['changed']==1 and
                        meta['upstream']!=obs[f'{task}-{i-1}-source']['meta']['upstream'],'conflict')
    sums=[]
    for task in TASKS:
        for arm in (['source','adapter'] if task in FILES else ['official']):
            rows=[by[task,i,arm] for i in range(1,7)]
            prefix=len(list(takewhile(lambda r:r['eligible']=='1',rows)))
            step=rows[prefix] if prefix<6 else {}
            sums.append(dict(task=task,arm=arm,prefix=prefix,first=step.get('state',''),
                             version=step.get('version',''),attempted=sum(r['state']!='stopped' for r in rows),
                             scored=sum(bool(r['eligible']) for r in rows),
                             target_changed=sum(r['changed']=='1' for r in rows) if arm=='source' else '',
                             trigger_disagreement=sum(int(r['visible'])!=(int(r['held']) and int(r['boundary']))
                                                      for r in rows if r['eligible'])))
    supplement=read(extra)
    m=supplement['M2']
    res=m['after_restoration']
    require((m['original'],m['local_doc_reverted'])==(1,0) and
            res['actual']==obs['M2-3-adapter']['actual'] and res['withdrawn']==obs['M2-3-official']['actual']
            and res['suite']==tests['M-3'],'M2 control')
    for i in range(7):
        a,b=[supplement[f'P1-{i}-{arm}'] for arm in ['official','source']]
        require(a['jsonld']!=b['jsonld'] and
                b['jsonld']==[['Token.Text' if t=='Token.Text.Whitespace' else t,s] for t,s in a['jsonld']],'JSON-LD')
        if i:
            require(a['cases']==b['cases'] and len(a['cases'])==13 and not a['failures'] and
                    len(b['failures'])==12 and set(b['failures'])<=set(b['cases']),'JSON tests')
    return sums


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--run',type=Path,default=HERE/'results')
    ap.add_argument('--extra',type=Path,default=HERE/'followup.json')
    ap.add_argument('--write-summary',type=Path)
    args=ap.parse_args()
    table=check(args.run,args.extra)
    if args.write_summary:
        write_csv(args.write_summary,table)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'summary.csv'
            write_csv(p,table)
            require(p.read_bytes()==(HERE/'summary.csv').read_bytes(),'summary')
        frozen=HERE/'results'
        require({p.name for p in frozen.iterdir()}=={p.name for p in args.run.iterdir()},'file set')
        for f in frozen.iterdir():
            require(f.read_bytes()==(args.run/f.name).read_bytes(),f.name)
        require(args.extra.read_bytes()==(HERE/'followup.json').read_bytes(),'followup')
    print('V1 OK: 98 rows, 21 releases, 18 ancestry links, 4 pairs, 2 native, 1 conflict, 3 stopped.')
